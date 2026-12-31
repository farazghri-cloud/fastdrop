"""Comprehensive test suite for FastDrop."""

import hashlib
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

from app.config import Config
from app.multipart import parse_multipart_stream
from app.server import create_server
from app.youtube import (
    _extract_qualities,
    _extract_subtitles,
    validate_youtube_url,
)

_DIRECT_OPENER = build_opener(ProxyHandler({}))


class TestMultipartParser(unittest.TestCase):
    def test_boundary_split_across_chunks(self):
        boundary = "----FastDropTestBoundary12345"
        # Make payload larger than 65536 bytes so boundary crosses chunk edges
        payload = bytes(range(256)) * 300 + b"\r\n--fake-boundary\r\n" + os.urandom(70000)
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="expires"\r\n\r\n'
            f"24h\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="فایل_تست.bin"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8") + payload + f"\r\n--{boundary}--\r\n".encode("utf-8")

        tmp_dir = tempfile.mkdtemp(prefix="fd_mp_")
        try:
            fields, files = parse_multipart_stream(
                io.BytesIO(body),
                f"multipart/form-data; boundary={boundary}",
                len(body),
                files_dir=type(Config().files_dir)(tmp_dir),
                max_file_bytes=0,
            )
            self.assertEqual(fields.get("expires"), "24h")
            self.assertEqual(len(files), 1)
            up = files[0]
            self.assertEqual(up.filename, "فایل_تست.bin")
            self.assertEqual(up.size, len(payload))
            self.assertEqual(up.sha256, hashlib.sha256(payload).hexdigest())
            self.assertEqual(up.path.read_bytes(), payload)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class TestFastDropServer(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="fd_srv_")
        self.cfg = Config(
            host="127.0.0.1",
            port=0,
            data_dir=self.tmp_dir,
            site_title="FastDrop Test",
            max_upload_mb=50,
            allow_permanent=True,
        )
        self.httpd, self.storage, self.redir, self.stop_ev = create_server(self.cfg)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.stop_ev.set()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self.storage.close_thread_conn()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _req(self, path, method="GET", data=None, headers=None):
        req = Request(self.base + path, data=data, method=method, headers=headers or {})
        with _DIRECT_OPENER.open(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read()

    def test_health_and_homepage_offline_assets(self):
        status, _, body = self._req("/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

        status, _, html = self._req("/")
        self.assertEqual(status, 200)
        text = html.decode("utf-8")
        # Ensure zero external CDN dependencies
        self.assertNotIn("https://cdn", text)
        self.assertNotIn("fonts.googleapis.com", text)
        self.assertIn("/static/style.css", text)
        self.assertIn("/static/qr.js", text)

        for asset in ("style.css", "app.js", "view.js", "qr.js", "favicon.svg"):
            st, _, content = self._req(f"/static/{asset}")
            self.assertEqual(st, 200)
            self.assertTrue(len(content) > 20)

    def test_upload_any_format_and_range_download(self):
        # Test arbitrary custom/exotic binary format with Persian filename
        payload = os.urandom(200_000)
        fname = "گزارش-نهایی.custom_ext99"
        status, _, body = self._req(
            "/api/upload-raw",
            method="POST",
            data=payload,
            headers={
                "Content-Type": "application/octet-stream",
                "X-File-Name": quote(fname),
                "X-Expires": "24h",
            },
        )
        self.assertEqual(status, 201)
        res = json.loads(body)
        self.assertTrue(res["ok"])
        self.assertEqual(res["filename"], fname)
        self.assertEqual(res["size"], len(payload))
        item_id = res["id"]
        self.assertTrue(len(item_id) <= 8)

        # Short link HTML page renders cleanly
        st_page, _, page_html = self._req(f"/{item_id}", headers={"Accept": "text/html"})
        self.assertEqual(st_page, 200)
        self.assertIn(fname, page_html.decode("utf-8"))

        # Range request (206 Partial Content) for download managers
        st_rng, hdr_rng, chunk = self._req(f"/d/{item_id}", headers={"Range": "bytes=100-199"})
        self.assertEqual(st_rng, 206)
        self.assertEqual(chunk, payload[100:200])
        self.assertIn(f"bytes 100-199/{len(payload)}", hdr_rng.get("Content-Range", ""))

        # Full direct download
        st_dl, hdr_dl, full = self._req(f"/d/{item_id}")
        self.assertEqual(st_dl, 200)
        self.assertEqual(full, payload)
        self.assertIn("attachment;", hdr_dl.get("Content-Disposition", ""))

        # Delete with delete token
        st_del, _, _ = self._req(
            f"/api/item/{item_id}",
            method="DELETE",
            headers={"X-Delete-Token": res["delete_token"]},
        )
        self.assertEqual(st_del, 200)

        with self.assertRaises(HTTPError) as ctx:
            self._req(f"/d/{item_id}")
        self.assertEqual(ctx.exception.code, 404)

    def test_text_transfer_password_and_burn_after_read(self):
        secret_text = "سلام دنیا!\nLine 2: vless://example-config-123"
        payload = json.dumps({
            "title": "کانفیگ تست",
            "text": secret_text,
            "password": "my-secret-pw",
            "max_downloads": 1,
            "custom_slug": "my-note-1",
        }).encode("utf-8")

        st, _, body = self._req(
            "/api/text",
            method="POST",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st, 201)
        res = json.loads(body)
        self.assertEqual(res["id"], "my-note-1")
        self.assertTrue(res["has_password"])

        # Raw endpoint rejects without password
        with self.assertRaises(HTTPError) as ctx:
            self._req("/r/my-note-1")
        self.assertEqual(ctx.exception.code, 403)

        # Wrong password rejected
        with self.assertRaises(HTTPError) as ctx2:
            self._req(
                "/api/item/my-note-1/unlock",
                method="POST",
                data=json.dumps({"password": "wrong"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(ctx2.exception.code, 403)

        # Correct password unlocks and burns (max_downloads=1)
        st_u, _, ubody = self._req(
            "/api/item/my-note-1/unlock",
            method="POST",
            data=json.dumps({"password": "my-secret-pw"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st_u, 200)
        ures = json.loads(ubody)
        self.assertEqual(ures["text_content"], secret_text)
        self.assertTrue(ures.get("burned"))

        # Subsequent access returns 404
        with self.assertRaises(HTTPError) as ctx3:
            self._req("/api/item/my-note-1")
        self.assertEqual(ctx3.exception.code, 404)

    def test_cli_put_upload_and_direct_fetch(self):
        data = b"hello from curl PUT upload"
        st, _, body = self._req("/hello.txt", method="PUT", data=data)
        self.assertEqual(st, 201)
        short_url = body.decode("utf-8").splitlines()[0].strip()
        item_id = short_url.rsplit("/", 1)[-1]

        # curl User-Agent on /<id> gets direct file bytes
        st2, _, dl = self._req(f"/{item_id}", headers={"User-Agent": "curl/8.5.0"})
        self.assertEqual(st2, 200)
        self.assertEqual(dl, data)

    def test_xss_html_upload_forced_as_attachment(self):
        evil_html = b"<script>alert(1)</script>"
        st, _, body = self._req(
            "/api/upload-raw",
            method="POST",
            data=evil_html,
            headers={"X-File-Name": "evil.html", "X-File-Type": "text/html"},
        )
        self.assertEqual(st, 201)
        item_id = json.loads(body)["id"]

        # Even /p/<id> refuses inline preview for HTML and forces attachment
        st_p, hdr_p, _ = self._req(f"/p/{item_id}")
        self.assertEqual(st_p, 200)
        self.assertIn("attachment;", hdr_p.get("Content-Disposition", ""))
        self.assertEqual(hdr_p.get("X-Content-Type-Options"), "nosniff")

    def test_multipart_upload_endpoint_and_pin(self):
        boundary = "----FDMultipartEndToEnd"
        file_bytes = b"\x00\x01\x02BINARY-DATA\xff\xfe" * 2048
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="archive.7z"\r\n'
            f"Content-Type: application/x-7z-compressed\r\n\r\n"
        ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        st, _, resp = self._req(
            "/api/upload",
            method="POST",
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Accept": "application/json",
            },
        )
        self.assertEqual(st, 201)
        data = json.loads(resp)
        self.assertEqual(data["filename"], "archive.7z")
        self.assertEqual(data["size"], len(file_bytes))

        # Verify download matches byte-for-byte
        st_dl, _, dl_bytes = self._req(f"/d/{data['id']}")
        self.assertEqual(st_dl, 200)
        self.assertEqual(dl_bytes, file_bytes)

        # Enable upload PIN dynamically and verify enforcement
        self.cfg.upload_pin = "9876"
        with self.assertRaises(HTTPError) as ctx:
            self._req(
                "/api/text",
                method="POST",
                data=json.dumps({"text": "blocked"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(ctx.exception.code, 401)

        st_ok, _, ok_body = self._req(
            "/api/text",
            method="POST",
            data=json.dumps({"text": "allowed with pin"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Upload-Pin": "9876"},
        )
        self.assertEqual(st_ok, 201)
        self.assertTrue(json.loads(ok_body)["ok"])

    def test_youtube_url_validation_and_helpers(self):
        self.assertTrue(validate_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")[0])
        self.assertTrue(validate_youtube_url("https://youtu.be/dQw4w9WgXcQ")[0])
        self.assertTrue(validate_youtube_url("https://m.youtube.com/shorts/abc123")[0])
        # Reject SSRF / non-YouTube / flag injection
        self.assertFalse(validate_youtube_url("http://127.0.0.1:8080/secret")[0])
        self.assertFalse(validate_youtube_url("file:///etc/passwd")[0])
        self.assertFalse(validate_youtube_url("--exec=id")[0])
        self.assertFalse(validate_youtube_url("https://example.com/watch?v=123")[0])

        sample_info = {
            "formats": [
                {"vcodec": "avc1", "acodec": "none", "height": 1080, "fps": 60, "filesize": 50_000_000},
                {"vcodec": "avc1", "acodec": "mp4a", "height": 720, "fps": 30, "filesize": 20_000_000},
                {"vcodec": "none", "acodec": "mp4a", "filesize": 5_000_000},
            ],
            "subtitles": {
                "de": [{"name": "German"}],
                "en": [{"name": "English"}],
            },
            "automatic_captions": {
                "fa": [{"name": "Persian"}],
                "ar": [{"name": "Arabic"}],
            },
        }
        quals = _extract_qualities(sample_info, has_ffmpeg=True)
        q_ids = [q["id"] for q in quals]
        self.assertIn("best", q_ids)
        self.assertIn("1080", q_ids)
        self.assertIn("720", q_ids)
        self.assertIn("audio_mp3", q_ids)

        subs = _extract_subtitles(sample_info)
        # Persian & English should appear at the very top
        self.assertEqual(subs[0]["lang"], "fa")
        self.assertTrue(subs[0]["auto"])
        self.assertEqual(subs[1]["lang"], "en")
        self.assertFalse(subs[1]["auto"])

        # API info exposes youtube_enabled boolean
        st, _, info_body = self._req("/api/info")
        self.assertEqual(st, 200)
        info_data = json.loads(info_body)
        self.assertIn("youtube_enabled", info_data)

        # Invalid URL rejected by /api/youtube/info (400 or 503 if yt-dlp absent locally)
        with self.assertRaises(HTTPError) as ctx:
            self._req(
                "/api/youtube/info",
                method="POST",
                data=json.dumps({"url": "http://127.0.0.1/evil"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        self.assertIn(ctx.exception.code, (400, 503))

    def test_youtube_web_cookies_management_and_admin_lock(self):
        # Reject invalid cookie format
        with self.assertRaises(HTTPError) as ctx:
            self._req(
                "/api/youtube/cookies",
                method="POST",
                data=json.dumps({"cookies_text": "not a cookie file", "admin_password": "pass1234"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(ctx.exception.code, 400)

        # Save valid Netscape cookies (initializes admin password)
        sample_cookie = (
            "# Netscape HTTP Cookie File\n"
            ".youtube.com\tTRUE\t/\tTRUE\t2147483647\tVISITOR_INFO1_LIVE\tabc123\n"
        )
        st, _, body = self._req(
            "/api/youtube/cookies",
            method="POST",
            data=json.dumps({"cookies_text": sample_cookie, "admin_password": "pass1234"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st, 200)
        res = json.loads(body)
        self.assertTrue(res["youtube_has_cookies"])
        self.assertTrue(res["youtube_admin_configured"])

        # Subsequent update with wrong admin password must return 403
        with self.assertRaises(HTTPError) as ctx2:
            self._req(
                "/api/youtube/cookies",
                method="POST",
                data=json.dumps({"cookies_text": sample_cookie, "admin_password": "wrong"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(ctx2.exception.code, 403)

        # Delete with correct admin password succeeds
        st_del, _, del_body = self._req(
            "/api/youtube/cookies",
            method="DELETE",
            headers={"X-Admin-Password": "pass1234"},
        )
        self.assertEqual(st_del, 200)
        self.assertFalse(json.loads(del_body)["youtube_has_cookies"])


if __name__ == "__main__":
    unittest.main()
