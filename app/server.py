"""FastDrop HTTP/HTTPS server (Python 3.6+ zero-dependency)."""

import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import secrets
import signal
import socketserver
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, quote, unquote, urlparse

from app import __version__
from app.config import Config
from app.db import Storage, hash_password, validate_custom_slug, verify_password
from app.multipart import CHUNK_SIZE, MultipartError, parse_multipart_stream, sanitize_filename
from app.templates import (
    SAFE_PREVIEW_AUDIO,
    SAFE_PREVIEW_IMAGE,
    SAFE_PREVIEW_VIDEO,
    render_item_page,
    render_not_found,
)
from app.youtube import (
    YouTubeManager,
    fetch_video_info,
    find_ffmpeg,
    find_ytdlp,
    has_cookies,
    validate_cookies_text,
)

LOG = logging.getLogger("fastdrop")
STATIC_DIR = Path(__file__).resolve().parent / "static"
SAFE_PREVIEW_MIMES = SAFE_PREVIEW_IMAGE | SAFE_PREVIEW_VIDEO | SAFE_PREVIEW_AUDIO

CLI_USER_AGENTS = ("curl/", "wget/", "httpie/", "aria2/", "fetch/", "libfetch/", "powershell")

EXPIRE_PRESETS_HOURS = {
    "1h": 1,
    "6h": 6,
    "24h": 24,
    "1d": 24,
    "3d": 72,
    "7d": 168,
    "30d": 720,
    "never": 0,
    "0": 0,
}

STATIC_MIME_MAP = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".json": "application/json; charset=utf-8",
}


class FastDropHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128

    def __init__(
        self,
        server_address,
        RequestHandlerClass,
        config: Config,
        storage: Storage,
        secret_key: str,
        yt_manager: YouTubeManager,
    ):
        self.config = config
        self.storage = storage
        self.secret_key = secret_key
        self.yt_manager = yt_manager
        super().__init__(server_address, RequestHandlerClass)


def _load_or_create_secret(cfg: Config) -> str:
    if cfg.secret_key:
        return cfg.secret_key
    secret_path = Path(cfg.data_dir) / ".secret"
    try:
        if secret_path.is_file():
            val = secret_path.read_text(encoding="utf-8").strip()
            if len(val) >= 32:
                return val
    except Exception:
        pass
    val = secrets.token_hex(32)
    try:
        secret_path.write_text(val, encoding="utf-8")
        try:
            os.chmod(str(secret_path), 0o600)
        except Exception:
            pass
    except Exception:
        pass
    return val


def _sign_access_token(secret: str, item_id: str, ttl: int = 3600) -> str:
    exp = int(time.time()) + ttl
    msg = f"{item_id}:{exp}".encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:32]
    return f"{exp}.{sig}"


def _verify_access_token(secret: str, item_id: str, token: str) -> bool:
    if not token or "." not in token:
        return False
    exp_str, sig = token.split(".", 1)
    try:
        exp = int(exp_str)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    msg = f"{item_id}:{exp}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:32]
    return hmac.compare_digest(sig, expected)


def _parse_expire_timestamp(raw_val: Optional[str], cfg: Config) -> Optional[int]:
    if raw_val is None or str(raw_val).strip() == "":
        hours = cfg.default_expire_hours
    else:
        key = str(raw_val).strip().lower()
        if key in EXPIRE_PRESETS_HOURS:
            hours = EXPIRE_PRESETS_HOURS[key]
        else:
            try:
                hours = int(key)
            except ValueError:
                hours = cfg.default_expire_hours

    if hours <= 0:
        if cfg.allow_permanent:
            return None
        hours = max(1, cfg.default_expire_hours or 168)

    hours = min(hours, 24 * 365 * 5)  # cap at 5 years
    return int(time.time()) + hours * 3600


def _parse_max_downloads(raw_val: Optional[str]) -> int:
    if raw_val is None or str(raw_val).strip() == "":
        return 0
    try:
        val = int(str(raw_val).strip())
        return max(0, min(val, 1000000))
    except ValueError:
        return 0


def _guess_mime(filename: str, fallback: str = "application/octet-stream") -> str:
    guessed, _ = mimetypes.guess_type(filename)
    if guessed:
        return guessed
    return fallback or "application/octet-stream"


def _content_disposition(filename: str, inline: bool = False) -> str:
    disp = "inline" if inline else "attachment"
    ascii_fallback = "".join(c if 32 <= ord(c) < 127 and c not in ('"', "\\", ";") else "_" for c in filename)
    ascii_fallback = ascii_fallback.strip() or "download"
    utf8_encoded = quote(filename, safe="")
    return f'{disp}; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}'


def _parse_range_header(range_header: str, file_size: int) -> Optional[Tuple[int, int]]:
    if not range_header or not range_header.startswith("bytes=") or file_size <= 0:
        return None
    spec = range_header[6:].split(",", 1)[0].strip()
    if "-" not in spec:
        return None
    start_s, end_s = spec.split("-", 1)
    try:
        if start_s == "":
            suffix = int(end_s)
            if suffix <= 0:
                return None
            start = max(0, file_size - suffix)
            end = file_size - 1
        else:
            start = int(start_s)
            end = int(end_s) if end_s else file_size - 1
    except ValueError:
        return None

    if start < 0 or start >= file_size or end < start:
        return None
    end = min(end, file_size - 1)
    return start, end


class FastDropHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = f"FastDrop/{__version__}"
    sys_version = ""

    def log_message(self, format: str, *args) -> None:
        LOG.info("%s - %s", self.address_string(), format % args)

    @property
    def cfg(self) -> Config:
        return self.server.config  # type: ignore

    @property
    def store(self) -> Storage:
        return self.server.storage  # type: ignore

    @property
    def secret_key(self) -> str:
        return self.server.secret_key  # type: ignore

    @property
    def yt_manager(self) -> YouTubeManager:
        return self.server.yt_manager  # type: ignore

    def _is_cli_client(self) -> bool:
        ua = (self.headers.get("User-Agent") or "").lower()
        accept = (self.headers.get("Accept") or "").lower()
        if "text/html" in accept:
            return False
        return any(ua.startswith(prefix) for prefix in CLI_USER_AGENTS)

    def _base_url(self) -> str:
        if self.cfg.base_url:
            return self.cfg.base_url
        proto = self.headers.get("X-Forwarded-Proto")
        if not proto:
            proto = "https" if self.cfg.ssl_enabled else "http"
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host")
        if not host:
            host = f"127.0.0.1:{self.cfg.port}"
        return f"{proto}://{host}".rstrip("/")

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "SAMEORIGIN")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra_headers: Optional[Dict[str, str]] = None,
        head_only: bool = False,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._send_security_headers()
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        if not head_only and body:
            self.wfile.write(body)

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _send_error_json(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"ok": False, "error": code, "message": message})

    def _check_upload_pin(self, provided_pin: str = "") -> bool:
        required = self.cfg.upload_pin
        if not required:
            return True
        pin = provided_pin or self.headers.get("X-Upload-Pin") or ""
        return hmac.compare_digest(pin, required)

    def _format_item_response(self, item: Dict[str, Any], include_delete_token: bool = False) -> Dict[str, Any]:
        base = self._base_url()
        item_id = item["id"]
        kind = item["kind"]
        resp = {
            "ok": True,
            "id": item_id,
            "kind": kind,
            "title": item.get("title", ""),
            "filename": item.get("filename", ""),
            "mime_type": item.get("mime_type", "application/octet-stream"),
            "size": item.get("size", 0),
            "sha256": item.get("sha256", ""),
            "downloads": item.get("downloads", 0),
            "max_downloads": item.get("max_downloads", 0),
            "created_at": item.get("created_at", 0),
            "expires_at": item.get("expires_at"),
            "has_password": bool(item.get("has_password")),
            "short_url": f"{base}/{item_id}",
            "direct_url": f"{base}/d/{item_id}" if kind == "file" else f"{base}/r/{item_id}",
            "raw_url": f"{base}/r/{item_id}" if kind == "text" else f"{base}/d/{item_id}",
        }
        if include_delete_token and "delete_token" in item:
            resp["delete_token"] = item["delete_token"]
        return resp

    def _verify_item_access(self, item: Dict[str, Any], query: Dict[str, list]) -> bool:
        if not item.get("has_password"):
            return True
        token = (query.get("token") or [""])[0] or self.headers.get("X-Access-Token") or ""
        if token and _verify_access_token(self.secret_key, item["id"], token):
            return True
        pw = self.headers.get("X-Item-Password") or (query.get("password") or [""])[0] or ""
        if pw and self.store.check_password(item["id"], pw):
            return True
        return False

    # -------------------- Routing --------------------

    def do_HEAD(self) -> None:
        self._handle_get(head_only=True)

    def do_GET(self) -> None:
        self._handle_get(head_only=False)

    def _handle_get(self, head_only: bool = False) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            self._serve_static_file("index.html", head_only=head_only)
            return

        if path == "/favicon.ico":
            self._serve_static_file("favicon.svg", head_only=head_only)
            return

        if path == "/robots.txt":
            self._send_bytes(200, b"User-agent: *\nDisallow: /\n", "text/plain; charset=utf-8", head_only=head_only)
            return

        if path == "/health":
            self._send_json(200, {"status": "ok", "version": __version__})
            return

        if path == "/api/info":
            self._send_json(
                200,
                {
                    "site_title": self.cfg.site_title,
                    "version": __version__,
                    "max_upload_mb": self.cfg.max_upload_mb,
                    "max_text_kb": self.cfg.max_text_kb,
                    "default_expire_hours": self.cfg.default_expire_hours,
                    "allow_permanent": self.cfg.allow_permanent,
                    "require_pin": bool(self.cfg.upload_pin),
                    "default_lang": self.cfg.default_lang,
                    "ssl_enabled": self.cfg.ssl_enabled,
                    "youtube_enabled": bool(find_ytdlp()),
                    "ffmpeg_available": bool(find_ffmpeg()),
                    "youtube_has_cookies": has_cookies(self.cfg),
                    "youtube_admin_configured": (Path(self.cfg.data_dir) / ".admin_hash").is_file(),
                    "base_url": self._base_url(),
                    "stats": self.store.stats(),
                },
            )
            return

        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            self._serve_static_file(rel, head_only=head_only)
            return

        if path.startswith("/.well-known/acme-challenge/") and self.cfg.acme_webroot:
            self._serve_acme_challenge(path[len("/.well-known/acme-challenge/"):], head_only=head_only)
            return

        if path.startswith("/api/item/"):
            item_id = unquote(path[len("/api/item/"):]).strip("/")
            self._handle_get_item_meta(item_id, query)
            return

        if path.startswith("/api/youtube/job/"):
            job_id = unquote(path[len("/api/youtube/job/"):]).strip("/")
            job = self.yt_manager.get_job(job_id)
            if not job:
                self._send_error_json(404, "job_not_found", "Download job not found")
                return
            self._send_json(200, {"ok": True, **job})
            return

        if path.startswith("/d/"):
            item_id = unquote(path[3:]).split("/", 1)[0]
            self._handle_download(item_id, query, head_only=head_only, inline=False)
            return

        if path.startswith("/p/"):
            item_id = unquote(path[3:]).split("/", 1)[0]
            self._handle_download(item_id, query, head_only=head_only, inline=True)
            return

        if path.startswith("/r/"):
            item_id = unquote(path[3:]).split("/", 1)[0]
            self._handle_raw_text(item_id, query, head_only=head_only)
            return

        # Short link: /<id>
        item_id = unquote(path.lstrip("/")).split("/", 1)[0]
        if item_id:
            item = self.store.get_item(item_id)
            if item is not None:
                # CLI clients get direct file or raw text immediately when unlocked
                if self._is_cli_client() and not item.get("has_password"):
                    if item["kind"] == "file":
                        self._handle_download(item_id, query, head_only=head_only, inline=False)
                    else:
                        self._handle_raw_text(item_id, query, head_only=head_only)
                    return

                burned = False
                if item["kind"] == "text" and not item.get("has_password"):
                    new_count, exhausted = self.store.record_access(item_id)
                    item["downloads"] = new_count
                    if exhausted:
                        self.store.delete_item(item_id)
                        burned = True
                item["burned"] = burned
                page = render_item_page(item, self.cfg.site_title, self._base_url(), self.cfg.default_lang)
                self._send_bytes(
                    200,
                    page.encode("utf-8"),
                    "text/html; charset=utf-8",
                    {"Cache-Control": "no-store"},
                    head_only=head_only,
                )
                return

        page_404 = render_not_found(self.cfg.site_title, self.cfg.default_lang)
        self._send_bytes(404, page_404.encode("utf-8"), "text/html; charset=utf-8", head_only=head_only)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/upload-raw":
            self._handle_upload_raw()
            return

        if path == "/api/upload":
            self._handle_upload_multipart()
            return

        if path == "/api/text":
            self._handle_create_text()
            return

        if path == "/api/youtube/info":
            self._handle_youtube_info()
            return

        if path == "/api/youtube/download":
            self._handle_youtube_download()
            return

        if path == "/api/youtube/cookies":
            self._handle_set_youtube_cookies()
            return

        if path.startswith("/api/item/") and path.endswith("/unlock"):
            item_id = unquote(path[len("/api/item/") : -len("/unlock")]).strip("/")
            self._handle_unlock_item(item_id)
            return

        self._send_error_json(404, "not_found", "Endpoint not found")

    def do_PUT(self) -> None:
        """Support `curl -T file.bin http://server/` direct uploads."""
        parsed = urlparse(self.path)
        raw_name = unquote(parsed.path.lstrip("/")) or "file"
        self._handle_upload_raw(override_filename=raw_name, plain_response=True)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        if path.startswith("/api/item/"):
            item_id = unquote(path[len("/api/item/"):]).strip("/")
            token = self.headers.get("X-Delete-Token") or (query.get("token") or [""])[0]
            if not token:
                self._send_error_json(403, "missing_token", "Delete token required")
                return
            deleted = self.store.delete_item(item_id, delete_token=token)
            if not deleted:
                self._send_error_json(404, "not_found_or_forbidden", "Item not found or invalid delete token")
                return
            self._send_json(200, {"ok": True, "deleted": item_id})
            return
        if path == "/api/youtube/cookies":
            self._handle_delete_youtube_cookies()
            return
        if path.startswith("/api/youtube/job/"):
            job_id = unquote(path[len("/api/youtube/job/"):]).strip("/")
            canceled = self.yt_manager.cancel_job(job_id)
            if not canceled:
                self._send_error_json(404, "job_not_found", "Download job not found")
                return
            self._send_json(200, {"ok": True, "canceled": job_id})
            return
        self._send_error_json(404, "not_found", "Endpoint not found")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Allow", "GET, HEAD, POST, PUT, DELETE, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # -------------------- Static & ACME --------------------

    def _serve_static_file(self, rel_path: str, head_only: bool = False) -> None:
        clean = os.path.normpath(rel_path).replace("\\", "/")
        if clean.startswith("..") or clean.startswith("/") or "/" in clean:
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return
        target = (STATIC_DIR / clean).resolve()
        if target.parent != STATIC_DIR.resolve() or not target.is_file():
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return
        ext = target.suffix.lower()
        ct = STATIC_MIME_MAP.get(ext, "application/octet-stream")
        data = target.read_bytes()
        cache = "no-cache" if ext == ".html" else "public, max-age=3600"
        self._send_bytes(200, data, ct, {"Cache-Control": cache}, head_only=head_only)

    def _serve_acme_challenge(self, token: str, head_only: bool = False) -> None:
        if not re.match(r"^[a-zA-Z0-9_-]{10,128}$", token):
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return
        root = Path(self.cfg.acme_webroot).resolve()
        target = (root / ".well-known" / "acme-challenge" / token).resolve()
        if not target.is_file() or not str(target).startswith(str(root)):
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return
        self._send_bytes(200, target.read_bytes(), "application/octet-stream", head_only=head_only)

    # -------------------- Uploads --------------------

    def _read_body_bytes(self, max_bytes: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length < 0:
            raise ValueError("invalid_length")
        if length > max_bytes:
            raise OverflowError("too_large")
        if length == 0:
            return b""
        data = bytearray()
        remaining = length
        while remaining > 0:
            chunk = self.rfile.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            data.extend(chunk)
            remaining -= len(chunk)
        return bytes(data)

    def _handle_upload_raw(self, override_filename: Optional[str] = None, plain_response: bool = False) -> None:
        if not self._check_upload_pin():
            self._send_error_json(401, "invalid_pin", "Upload PIN is required or invalid")
            return

        try:
            content_length = int(self.headers.get("Content-Length") or "-1")
        except ValueError:
            content_length = -1

        if content_length < 0:
            self._send_error_json(411, "length_required", "Content-Length header is required")
            return

        max_bytes = self.cfg.max_upload_bytes
        if max_bytes > 0 and content_length > max_bytes:
            self._send_error_json(413, "file_too_large", f"Maximum file size is {self.cfg.max_upload_mb} MB")
            return

        raw_name = override_filename or unquote(self.headers.get("X-File-Name") or "file")
        filename = sanitize_filename(raw_name)
        custom_slug = unquote(self.headers.get("X-Custom-Slug") or "").strip()
        ok_slug, slug_or_err = validate_custom_slug(custom_slug)
        if not ok_slug:
            self._send_error_json(400, slug_or_err, "Custom link must be 3-32 letters, numbers, - or _")
            return

        expires_at = _parse_expire_timestamp(self.headers.get("X-Expires"), self.cfg)
        max_downloads = _parse_max_downloads(self.headers.get("X-Max-Downloads"))
        password = unquote(self.headers.get("X-Password") or "")
        mime_type = self.headers.get("X-File-Type") or self.headers.get("Content-Type") or ""
        if not mime_type or mime_type == "application/octet-stream":
            mime_type = _guess_mime(filename)

        stored_name = secrets.token_hex(16)
        part_path = self.cfg.files_dir / f"{stored_name}.part"
        final_path = self.cfg.files_dir / stored_name
        hasher = hashlib.sha256()
        written = 0

        try:
            with open(part_path, "wb") as out:
                remaining = content_length
                while remaining > 0:
                    chunk = self.rfile.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        raise IOError("client_disconnected")
                    written += len(chunk)
                    if max_bytes > 0 and written > max_bytes:
                        raise OverflowError("file_too_large")
                    out.write(chunk)
                    hasher.update(chunk)
                    remaining -= len(chunk)
            os.replace(part_path, final_path)
        except OverflowError:
            if part_path.exists():
                part_path.unlink()
            self._send_error_json(413, "file_too_large", f"Maximum file size is {self.cfg.max_upload_mb} MB")
            return
        except Exception as exc:
            if part_path.exists():
                try:
                    part_path.unlink()
                except Exception:
                    pass
            LOG.warning("Upload aborted: %s", exc)
            self._send_error_json(400, "upload_aborted", "Upload interrupted before completion")
            return

        try:
            item = self.store.create_file_item(
                filename=filename,
                stored_name=stored_name,
                mime_type=mime_type,
                size=written,
                sha256=hasher.hexdigest(),
                expires_at=expires_at,
                password=password,
                max_downloads=max_downloads,
                custom_slug=slug_or_err,
            )
        except ValueError as exc:
            if final_path.exists():
                final_path.unlink()
            self._send_error_json(409, str(exc), "This custom short link is already in use")
            return

        resp = self._format_item_response(item, include_delete_token=True)
        if plain_response or (self._is_cli_client() and "application/json" not in (self.headers.get("Accept") or "")):
            text = f"{resp['short_url']}\nDirect: {resp['direct_url']}\n"
            self._send_bytes(201, text.encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._send_json(201, resp)

    def _handle_upload_multipart(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length") or "-1")
        except ValueError:
            content_length = -1

        if content_length <= 0:
            self._send_error_json(411, "length_required", "Content-Length header is required")
            return

        max_bytes = self.cfg.max_upload_bytes
        if max_bytes > 0 and content_length > max_bytes + 4 * 1024 * 1024:
            self._send_error_json(413, "file_too_large", f"Maximum file size is {self.cfg.max_upload_mb} MB")
            return

        ct = self.headers.get("Content-Type") or ""
        try:
            fields, uploaded = parse_multipart_stream(
                self.rfile,
                ct,
                content_length,
                self.cfg.files_dir,
                max_file_bytes=max_bytes,
            )
        except MultipartError as exc:
            self._send_error_json(exc.status, "multipart_error", str(exc))
            return

        if not self._check_upload_pin(fields.get("pin", "")):
            for f in uploaded:
                try:
                    f.path.unlink()
                except Exception:
                    pass
            self._send_error_json(401, "invalid_pin", "Upload PIN is required or invalid")
            return

        if not uploaded:
            self._send_error_json(400, "no_file", "No file provided in multipart request")
            return

        expires_at = _parse_expire_timestamp(fields.get("expires"), self.cfg)
        max_downloads = _parse_max_downloads(fields.get("max_downloads"))
        password = fields.get("password", "")
        custom_slug = fields.get("custom_slug", "").strip() if len(uploaded) == 1 else ""
        ok_slug, slug_or_err = validate_custom_slug(custom_slug)
        if not ok_slug:
            for f in uploaded:
                try:
                    f.path.unlink()
                except Exception:
                    pass
            self._send_error_json(400, slug_or_err, "Custom link must be 3-32 letters, numbers, - or _")
            return

        results = []
        try:
            for idx, up in enumerate(uploaded):
                mime = up.content_type
                if not mime or mime == "application/octet-stream":
                    mime = _guess_mime(up.filename)
                item = self.store.create_file_item(
                    filename=up.filename,
                    stored_name=up.stored_name,
                    mime_type=mime,
                    size=up.size,
                    sha256=up.sha256,
                    expires_at=expires_at,
                    password=password,
                    max_downloads=max_downloads,
                    custom_slug=slug_or_err if idx == 0 else "",
                )
                results.append(self._format_item_response(item, include_delete_token=True))
        except ValueError as exc:
            for f in uploaded:
                try:
                    if f.path.exists():
                        f.path.unlink()
                except Exception:
                    pass
            self._send_error_json(409, str(exc), "This custom short link is already in use")
            return

        if self._is_cli_client() and "application/json" not in (self.headers.get("Accept") or ""):
            lines = "\n".join(r["short_url"] for r in results) + "\n"
            self._send_bytes(201, lines.encode("utf-8"), "text/plain; charset=utf-8")
            return

        if len(results) == 1:
            self._send_json(201, results[0])
        else:
            self._send_json(201, {"ok": True, "items": results})

    # -------------------- Text Transfer --------------------

    def _handle_create_text(self) -> None:
        ct = (self.headers.get("Content-Type") or "").lower()
        max_body = self.cfg.max_text_bytes + 65536
        data: Dict[str, Any] = {}

        try:
            if "multipart/form-data" in ct:
                length = int(self.headers.get("Content-Length") or "0")
                fields, uploaded = parse_multipart_stream(
                    self.rfile,
                    self.headers.get("Content-Type") or "",
                    length,
                    self.cfg.files_dir,
                    max_file_bytes=self.cfg.max_text_bytes,
                    max_field_bytes=self.cfg.max_text_bytes,
                )
                for f in uploaded:
                    try:
                        f.path.unlink()
                    except Exception:
                        pass
                data = fields
            else:
                raw = self._read_body_bytes(max_body)
                if "application/json" in ct:
                    parsed = json.loads(raw.decode("utf-8") or "{}")
                    if isinstance(parsed, dict):
                        data = parsed
                elif "application/x-www-form-urlencoded" in ct:
                    qs = parse_qs(raw.decode("utf-8", errors="replace"), keep_blank_values=True)
                    data = {k: v[0] for k, v in qs.items()}
                else:
                    data = {"text": raw.decode("utf-8", errors="replace")}
        except OverflowError:
            self._send_error_json(413, "text_too_large", f"Maximum text size is {self.cfg.max_text_kb} KB")
            return
        except Exception:
            self._send_error_json(400, "invalid_payload", "Could not parse text submission")
            return

        if not self._check_upload_pin(str(data.get("pin") or "")):
            self._send_error_json(401, "invalid_pin", "Upload PIN is required or invalid")
            return

        text = str(data.get("text") or "")
        if not text:
            self._send_error_json(400, "empty_text", "Text content cannot be empty")
            return
        if len(text.encode("utf-8")) > self.cfg.max_text_bytes:
            self._send_error_json(413, "text_too_large", f"Maximum text size is {self.cfg.max_text_kb} KB")
            return

        custom_slug = str(data.get("custom_slug") or "").strip()
        ok_slug, slug_or_err = validate_custom_slug(custom_slug)
        if not ok_slug:
            self._send_error_json(400, slug_or_err, "Custom link must be 3-32 letters, numbers, - or _")
            return

        title = str(data.get("title") or "")
        expires_at = _parse_expire_timestamp(data.get("expires"), self.cfg)
        max_downloads = _parse_max_downloads(data.get("max_downloads"))
        password = str(data.get("password") or "")

        try:
            item = self.store.create_text_item(
                text_content=text,
                title=title,
                expires_at=expires_at,
                password=password,
                max_downloads=max_downloads,
                custom_slug=slug_or_err,
            )
        except ValueError as exc:
            self._send_error_json(409, str(exc), "This custom short link is already in use")
            return

        resp = self._format_item_response(item, include_delete_token=True)
        if self._is_cli_client() and "application/json" not in (self.headers.get("Accept") or ""):
            text_out = f"{resp['short_url']}\nRaw: {resp['raw_url']}\n"
            self._send_bytes(201, text_out.encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._send_json(201, resp)

    # -------------------- YouTube Downloader --------------------

    def _handle_youtube_info(self) -> None:
        try:
            raw = self._read_body_bytes(65536)
            data = json.loads(raw.decode("utf-8") or "{}")
            url = str(data.get("url") or "").strip()
        except Exception:
            self._send_error_json(400, "invalid_payload", "Invalid JSON payload")
            return

        try:
            info = fetch_video_info(url, self.cfg)
        except ValueError as exc:
            code = str(exc)
            msg = "Please enter a valid YouTube link (youtube.com or youtu.be)" if code == "unsupported_host" else "Invalid YouTube URL"
            self._send_error_json(400, code, msg)
            return
        except RuntimeError as exc:
            code = str(exc)
            if code == "ytdlp_missing":
                self._send_error_json(503, "ytdlp_missing", "yt-dlp is not installed on this server")
            elif code == "timeout":
                self._send_error_json(504, "timeout", "Timed out while fetching YouTube video info")
            else:
                self._send_error_json(400, "yt_fetch_failed", code)
            return

        self._send_json(200, info)

    def _handle_youtube_download(self) -> None:
        try:
            raw = self._read_body_bytes(65536)
            data = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            self._send_error_json(400, "invalid_payload", "Invalid JSON payload")
            return

        if not self._check_upload_pin(str(data.get("pin") or "")):
            self._send_error_json(401, "invalid_pin", "Upload PIN is required or invalid")
            return

        url = str(data.get("url") or "").strip()
        quality = str(data.get("quality") or "best").strip()
        subtitle_lang = str(data.get("subtitle_lang") or "").strip()
        subtitle_mode = str(data.get("subtitle_mode") or "none").strip()
        password = str(data.get("password") or "")
        expires_at = _parse_expire_timestamp(data.get("expires"), self.cfg)
        max_downloads = _parse_max_downloads(data.get("max_downloads"))

        custom_slug = str(data.get("custom_slug") or "").strip()
        ok_slug, slug_or_err = validate_custom_slug(custom_slug)
        if not ok_slug:
            self._send_error_json(400, slug_or_err, "Custom link must be 3-32 letters, numbers, - or _")
            return

        try:
            job = self.yt_manager.start_download(
                url=url,
                quality=quality,
                subtitle_lang=subtitle_lang,
                subtitle_mode=subtitle_mode,
                expires_at=expires_at,
                password=password,
                max_downloads=max_downloads,
                custom_slug=slug_or_err,
                base_url=self._base_url(),
            )
        except ValueError as exc:
            self._send_error_json(400, str(exc), "Please enter a valid YouTube link (youtube.com or youtu.be)")
            return
        except RuntimeError as exc:
            code = str(exc)
            if code == "ytdlp_missing":
                self._send_error_json(503, "ytdlp_missing", "yt-dlp is not installed on this server")
            elif code == "too_many_jobs":
                self._send_error_json(429, "too_many_jobs", "Too many concurrent YouTube downloads; please wait a moment")
            else:
                self._send_error_json(500, "yt_start_failed", code)
            return

        self._send_json(202, {"ok": True, **job})

    def _verify_or_init_admin(self, password: str, allow_init: bool = False) -> Tuple[bool, str]:
        pw = (password or "").strip()
        admin_file = Path(self.cfg.data_dir) / ".admin_hash"
        if admin_file.is_file():
            stored = admin_file.read_text(encoding="utf-8").strip()
            if verify_password(pw, stored):
                return True, ""
            return False, "wrong_admin_password"
        if not allow_init:
            return False, "admin_not_configured"
        if len(pw) < 4:
            return False, "admin_password_too_short"
        hashed = hash_password(pw)
        admin_file.write_text(hashed, encoding="utf-8")
        try:
            os.chmod(str(admin_file), 0o600)
        except Exception:
            pass
        return True, ""

    def _handle_set_youtube_cookies(self) -> None:
        try:
            raw = self._read_body_bytes(600 * 1024)
            data = json.loads(raw.decode("utf-8") or "{}")
        except OverflowError:
            self._send_error_json(413, "cookies_too_large", "Cookies file is too large (max 512 KB)")
            return
        except Exception:
            self._send_error_json(400, "invalid_payload", "Invalid JSON payload")
            return

        admin_pw = str(data.get("admin_password") or "")
        ok_adm, adm_err = self._verify_or_init_admin(admin_pw, allow_init=True)
        if not ok_adm:
            if adm_err == "admin_password_too_short":
                self._send_error_json(400, adm_err, "Admin password must be at least 4 characters")
            else:
                self._send_error_json(403, adm_err, "Incorrect admin password")
            return

        cookies_text = str(data.get("cookies_text") or "")
        ok_ck, ck_or_err = validate_cookies_text(cookies_text)
        if not ok_ck:
            msgs = {
                "empty_cookies": "Cookies content cannot be empty",
                "cookies_too_large": "Cookies file is too large (max 512 KB)",
                "invalid_cookie_format": "Invalid format: please upload a Netscape cookies.txt file",
                "no_youtube_cookies": "No youtube.com or google.com cookies found in this file",
            }
            self._send_error_json(400, ck_or_err, msgs.get(ck_or_err, "Invalid cookies.txt"))
            return

        dest = Path(self.cfg.data_dir) / "yt_cookies.txt"
        tmp = Path(self.cfg.data_dir) / ".yt_cookies.tmp"
        tmp.write_text(ck_or_err, encoding="utf-8")
        try:
            os.chmod(str(tmp), 0o600)
        except Exception:
            pass
        os.replace(str(tmp), str(dest))

        self._send_json(
            200,
            {
                "ok": True,
                "youtube_has_cookies": True,
                "youtube_admin_configured": True,
            },
        )

    def _handle_delete_youtube_cookies(self) -> None:
        admin_pw = self.headers.get("X-Admin-Password") or ""
        ok_adm, adm_err = self._verify_or_init_admin(admin_pw, allow_init=False)
        if not ok_adm:
            self._send_error_json(403, adm_err, "Incorrect admin password")
            return

        managed = Path(self.cfg.data_dir) / "yt_cookies.txt"
        if managed.is_file():
            try:
                managed.unlink()
            except Exception:
                pass
        self._send_json(200, {"ok": True, "youtube_has_cookies": has_cookies(self.cfg)})

    # -------------------- Retrieval & Download --------------------

    def _handle_get_item_meta(self, item_id: str, query: Dict[str, list]) -> None:
        item = self.store.get_item(item_id)
        if item is None:
            self._send_error_json(404, "not_found", "Item not found or expired")
            return
        resp = self._format_item_response(item, include_delete_token=False)
        if item["kind"] == "text":
            if self._verify_item_access(item, query):
                resp["text_content"] = item["text_content"]
                resp["unlocked"] = True
            else:
                resp["unlocked"] = False
        self._send_json(200, resp)

    def _handle_unlock_item(self, item_id: str) -> None:
        item = self.store.get_item(item_id)
        if item is None:
            self._send_error_json(404, "not_found", "Item not found or expired")
            return

        try:
            raw = self._read_body_bytes(65536)
            body = json.loads(raw.decode("utf-8") or "{}")
            pw = str(body.get("password") or "")
        except Exception:
            self._send_error_json(400, "invalid_payload", "Invalid request body")
            return

        if item.get("has_password") and not self.store.check_password(item_id, pw):
            self._send_error_json(403, "wrong_password", "Incorrect password")
            return

        token = _sign_access_token(self.secret_key, item_id, ttl=3600)
        resp = self._format_item_response(item, include_delete_token=False)
        resp["access_token"] = token
        if item["kind"] == "text":
            resp["text_content"] = item["text_content"]
            _, exhausted = self.store.record_access(item_id)
            resp["downloads"] = int(item.get("downloads", 0)) + 1
            if exhausted:
                self.store.delete_item(item_id)
                resp["burned"] = True
        self._send_json(200, resp)

    def _handle_raw_text(self, item_id: str, query: Dict[str, list], head_only: bool = False) -> None:
        item = self.store.get_item(item_id)
        if item is None or item["kind"] != "text":
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return

        if not self._verify_item_access(item, query):
            self._send_bytes(403, b"Password required", "text/plain; charset=utf-8", head_only=head_only)
            return

        content = item["text_content"].encode("utf-8")
        extra = {"Cache-Control": "no-store"}
        if "download" in query:
            fname = sanitize_filename((item.get("title") or item_id) + ".txt")
            extra["Content-Disposition"] = _content_disposition(fname, inline=False)

        self._send_bytes(200, content, "text/plain; charset=utf-8", extra, head_only=head_only)

        if not head_only:
            _, exhausted = self.store.record_access(item_id)
            if exhausted:
                self.store.delete_item(item_id)

    def _handle_download(self, item_id: str, query: Dict[str, list], head_only: bool = False, inline: bool = False) -> None:
        item = self.store.get_item(item_id)
        if item is None or item["kind"] != "file":
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8", head_only=head_only)
            return

        if not self._verify_item_access(item, query):
            self._send_bytes(403, b"Password required", "text/plain; charset=utf-8", head_only=head_only)
            return

        file_path = (self.cfg.files_dir / os.path.basename(item["stored_name"])).resolve()
        if file_path.parent != self.cfg.files_dir.resolve() or not file_path.is_file():
            self._send_bytes(404, b"File missing on disk", "text/plain; charset=utf-8", head_only=head_only)
            return

        mime = (item.get("mime_type") or "application/octet-stream").split(";")[0].strip().lower()
        if inline and mime not in SAFE_PREVIEW_MIMES:
            inline = False

        file_size = file_path.stat().st_size
        range_header = self.headers.get("Range")
        byte_range = _parse_range_header(range_header, file_size) if range_header else None

        if range_header and byte_range is None and file_size > 0:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if byte_range:
            start, end = byte_range
            status = 206
        else:
            start, end = 0, max(0, file_size - 1)
            status = 200

        send_len = (end - start + 1) if file_size > 0 else 0

        self.send_response(status)
        self.send_header("Content-Type", item.get("mime_type") or "application/octet-stream")
        self.send_header("Content-Length", str(send_len))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Disposition", _content_disposition(item["filename"], inline=inline))
        self.send_header("Cache-Control", "no-store")
        self._send_security_headers()
        if inline:
            self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
        if byte_range:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.end_headers()

        if head_only:
            return

        completed = False
        try:
            if send_len > 0:
                with open(file_path, "rb") as fh:
                    fh.seek(start)
                    remaining = send_len
                    while remaining > 0:
                        chunk = fh.read(min(CHUNK_SIZE, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                    completed = remaining == 0
            else:
                completed = True
        except (BrokenPipeError, ConnectionResetError, OSError):
            completed = False

        # Count download on non-preview full or initial-chunk downloads
        if not inline and completed and start == 0:
            _, exhausted = self.store.record_access(item_id)
            if exhausted:
                self.store.delete_item(item_id)


class _RedirectHTTPHandler(BaseHTTPRequestHandler):
    """Lightweight HTTP->HTTPS redirector that also serves ACME HTTP-01 challenges."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def _handle(self, head_only: bool = False) -> None:
        cfg: Config = self.server.config  # type: ignore
        parsed = urlparse(self.path)
        if parsed.path.startswith("/.well-known/acme-challenge/") and cfg.acme_webroot:
            token = parsed.path[len("/.well-known/acme-challenge/"):]
            if re.match(r"^[a-zA-Z0-9_-]{10,128}$", token):
                root = Path(cfg.acme_webroot).resolve()
                target = (root / ".well-known" / "acme-challenge" / token).resolve()
                if target.is_file() and str(target).startswith(str(root)):
                    data = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    if not head_only:
                        self.wfile.write(data)
                    return

        host = (self.headers.get("Host") or "").split(":", 1)[0]
        if not host:
            host = "localhost"
        port_part = "" if cfg.port == 443 else f":{cfg.port}"
        target_url = f"https://{host}{port_part}{self.path}"
        self.send_response(301)
        self.send_header("Location", target_url)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        self._handle(head_only=False)

    def do_HEAD(self) -> None:
        self._handle(head_only=True)


class _RedirectHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler, config: Config):
        self.config = config
        super().__init__(addr, handler)


def _build_ssl_context(cert_path: str, key_path: str) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    if hasattr(ssl, "TLSVersion"):
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    else:
        ctx.options |= getattr(ssl, "OP_NO_SSLv2", 0)
        ctx.options |= getattr(ssl, "OP_NO_SSLv3", 0)
        ctx.options |= getattr(ssl, "OP_NO_TLSv1", 0)
        ctx.options |= getattr(ssl, "OP_NO_TLSv1_1", 0)
    ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
    return ctx


def _cleanup_loop(storage: Storage, interval_sec: int, stop_event: threading.Event) -> None:
    while not stop_event.wait(max(30, interval_sec)):
        try:
            removed = storage.cleanup_expired()
            if removed:
                LOG.info("Cleaned up %d expired item(s)", removed)
        except Exception as exc:
            LOG.warning("Cleanup error: %s", exc)


def create_server(cfg: Config) -> Tuple[FastDropHTTPServer, Storage, Optional[_RedirectHTTPServer], threading.Event]:
    cfg.ensure_dirs()
    secret_key = _load_or_create_secret(cfg)
    storage = Storage(cfg.db_path, cfg.files_dir)
    storage.cleanup_expired()
    storage.cleanup_orphans()
    yt_manager = YouTubeManager(cfg, storage)

    httpd = FastDropHTTPServer((cfg.host, cfg.port), FastDropHandler, cfg, storage, secret_key, yt_manager)

    ssl_ctx = None
    if cfg.ssl_enabled:
        if not cfg.ssl_cert or not cfg.ssl_key:
            raise RuntimeError("SSL is enabled, but ssl_cert or ssl_key is not configured")
        if not os.path.isfile(cfg.ssl_cert) or not os.path.isfile(cfg.ssl_key):
            raise RuntimeError(f"SSL certificate or key not found: {cfg.ssl_cert}, {cfg.ssl_key}")
        ssl_ctx = _build_ssl_context(cfg.ssl_cert, cfg.ssl_key)
        httpd.socket = ssl_ctx.wrap_socket(httpd.socket, server_side=True)

    redirect_srv = None
    if cfg.ssl_enabled and cfg.http_redirect_port > 0 and cfg.http_redirect_port != cfg.port:
        try:
            redirect_srv = _RedirectHTTPServer((cfg.host, cfg.http_redirect_port), _RedirectHTTPHandler, cfg)
            t_redir = threading.Thread(target=redirect_srv.serve_forever, daemon=True, name="http-redirect")
            t_redir.start()
            LOG.info("HTTP -> HTTPS redirect active on %s:%d", cfg.host, cfg.http_redirect_port)
        except OSError as exc:
            LOG.warning("Could not bind HTTP redirect port %d: %s", cfg.http_redirect_port, exc)

    stop_event = threading.Event()
    t_clean = threading.Thread(
        target=_cleanup_loop,
        args=(storage, cfg.cleanup_interval_sec, stop_event),
        daemon=True,
        name="cleanup",
    )
    t_clean.start()

    # Support SIGHUP certificate reload on Linux
    if hasattr(signal, "SIGHUP") and ssl_ctx is not None:
        def _reload_cert(_signum, _frame):
            try:
                ssl_ctx.load_cert_chain(certfile=cfg.ssl_cert, keyfile=cfg.ssl_key)
                LOG.info("Reloaded SSL certificates")
            except Exception as exc:
                LOG.error("Failed to reload SSL certificates: %s", exc)
        try:
            signal.signal(signal.SIGHUP, _reload_cert)
        except Exception:
            pass

    return httpd, storage, redirect_srv, stop_event


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    config_path = sys.argv[1] if len(sys.argv) > 1 else None
    cfg = Config.load(config_path)
    httpd, _storage, redirect_srv, stop_event = create_server(cfg)

    scheme = "https" if cfg.ssl_enabled else "http"
    LOG.info("FastDrop v%s listening on %s://%s:%d (data: %s)", __version__, scheme, cfg.host, cfg.port, cfg.data_dir)

    def _shutdown(_signum, _frame):
        stop_event.set()
        threading.Thread(target=httpd.shutdown, daemon=True).start()
        if redirect_srv:
            threading.Thread(target=redirect_srv.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        httpd.serve_forever()
    finally:
        stop_event.set()
        httpd.server_close()
        if redirect_srv:
            redirect_srv.server_close()
        LOG.info("FastDrop stopped cleanly")


if __name__ == "__main__":
    main()
