"""YouTube video & subtitle downloader module for FastDrop (powered by yt-dlp + ffmpeg)."""

import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from app.config import Config
from app.db import Storage
from app.multipart import sanitize_filename

LOG = logging.getLogger("fastdrop.youtube")

ALLOWED_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

PRIORITY_SUB_LANGS = ["fa", "en", "en-US", "en-GB", "ar", "tr", "de", "fr", "es", "ru"]

LANG_NAMES = {
    "fa": "فارسی (Persian)",
    "en": "English",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "ar": "العربية (Arabic)",
    "tr": "Türkçe (Turkish)",
    "de": "Deutsch (German)",
    "fr": "Français (French)",
    "es": "Español (Spanish)",
    "ru": "Русский (Russian)",
    "zh-Hans": "中文 (Simplified)",
    "ja": "日本語 (Japanese)",
    "ko": "한국어 (Korean)",
    "it": "Italiano (Italian)",
    "pt": "Português (Portuguese)",
    "hi": "हिन्दी (Hindi)",
    "ur": "اردو (Urdu)",
}

PROGRESS_RE = re.compile(
    r"\[download\]\s+(\d+(?:\.\d+)?)%(?:\s+of\s+~?\s*([^\s]+))?(?:\s+at\s+([^\s]+))?(?:\s+ETA\s+([^\s]+))?"
)

MAX_CONCURRENT_JOBS = 4
JOB_TTL_SECONDS = 1800


def find_ytdlp() -> Optional[str]:
    for candidate in ("/usr/local/bin/yt-dlp", "/usr/bin/yt-dlp"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which("yt-dlp")


def find_ffmpeg() -> Optional[str]:
    for candidate in ("/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which("ffmpeg")


def validate_youtube_url(url: str) -> Tuple[bool, str]:
    raw = (url or "").strip()
    if not raw or len(raw) > 2048:
        return False, "invalid_url"
    if raw.startswith("-"):
        return False, "invalid_url"
    try:
        parsed = urlparse(raw)
    except Exception:
        return False, "invalid_url"
    if parsed.scheme not in ("http", "https"):
        return False, "invalid_url"
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_YOUTUBE_HOSTS:
        return False, "unsupported_host"
    return True, raw


def get_effective_cookies_path(cfg: Config) -> Optional[Path]:
    configured = getattr(cfg, "yt_cookies_file", "")
    if configured and os.path.isfile(configured):
        return Path(configured)
    managed = Path(cfg.data_dir) / "yt_cookies.txt"
    if managed.is_file():
        return managed
    return None


def has_cookies(cfg: Config) -> bool:
    return get_effective_cookies_path(cfg) is not None


def validate_cookies_text(text: str) -> Tuple[bool, str]:
    raw = (text or "").strip()
    if not raw:
        return False, "empty_cookies"
    if len(raw.encode("utf-8")) > 512 * 1024:
        return False, "cookies_too_large"
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    valid_entries = 0
    has_yt_or_google = False
    for ln in lines:
        parts = ln.split("\t")
        if len(parts) >= 7:
            valid_entries += 1
            dom = parts[0].lower()
            if "youtube.com" in dom or "google.com" in dom:
                has_yt_or_google = True
    if valid_entries == 0:
        return False, "invalid_cookie_format"
    if not has_yt_or_google:
        return False, "no_youtube_cookies"
    return True, raw + "\n"


def _base_ytdlp_cmd(ytdlp_bin: str, cfg: Config, cookies_copy: Optional[Path] = None) -> List[str]:
    cmd = [ytdlp_bin, "--no-playlist", "--no-warnings", "--no-color"]
    if cookies_copy and cookies_copy.is_file():
        cmd.extend(["--cookies", str(cookies_copy)])
    else:
        eff = get_effective_cookies_path(cfg)
        if eff:
            cmd.extend(["--cookies", str(eff)])
    return cmd


def _extract_qualities(info: Dict[str, Any], has_ffmpeg: bool) -> List[Dict[str, Any]]:
    formats = info.get("formats") or []
    heights: Dict[int, Dict[str, Any]] = {}

    for fmt in formats:
        vcodec = fmt.get("vcodec") or "none"
        acodec = fmt.get("acodec") or "none"
        height = fmt.get("height")
        if vcodec == "none" or not height:
            continue
        # Without ffmpeg we can only guarantee combined progressive formats (usually 360p/720p)
        if not has_ffmpeg and acodec == "none":
            continue
        try:
            h = int(height)
        except (TypeError, ValueError):
            continue
        if h < 144:
            continue
        fsize = fmt.get("filesize") or fmt.get("filesize_approx") or 0
        fps = fmt.get("fps") or 0
        prev = heights.get(h)
        if prev is None or fsize > prev.get("size", 0):
            heights[h] = {"height": h, "size": int(fsize or 0), "fps": int(fps or 0)}

    # Estimate best audio size to make size estimates more accurate
    audio_sizes = [
        int(f.get("filesize") or f.get("filesize_approx") or 0)
        for f in formats
        if (f.get("vcodec") == "none" and (f.get("acodec") or "none") != "none")
    ]
    best_audio_size = max(audio_sizes) if audio_sizes else 0

    options: List[Dict[str, Any]] = [
        {"id": "best", "label_fa": "بهترین کیفیت موجود", "label_en": "Best Available", "height": 9999, "est_size": 0}
    ]

    standard_tiers = [2160, 1440, 1080, 720, 480, 360, 240]
    found_heights = sorted(heights.keys(), reverse=True)
    added = set()
    for tier in standard_tiers:
        # Match exact or close height (e.g. 1080 for 1080p)
        match = None
        for h in found_heights:
            if h == tier and h not in added:
                match = h
                break
        if match is not None:
            added.add(match)
            meta = heights[match]
            tag = "4K " if match >= 2160 else ("2K " if match >= 1440 else ("Full HD " if match == 1080 else ("HD " if match == 720 else "")))
            fps_tag = f" {meta['fps']}fps" if meta.get("fps", 0) >= 50 else ""
            est = (meta["size"] + best_audio_size) if (meta["size"] > 0 and has_ffmpeg) else meta["size"]
            label = f"{tag}{match}p{fps_tag}"
            options.append({
                "id": str(match),
                "label_fa": label,
                "label_en": label,
                "height": match,
                "est_size": est,
            })

    # Include any non-standard detected height if none of the standard ones matched
    if len(options) == 1:
        for h in found_heights[:5]:
            meta = heights[h]
            options.append({
                "id": str(h),
                "label_fa": f"{h}p",
                "label_en": f"{h}p",
                "height": h,
                "est_size": meta["size"],
            })

    if has_ffmpeg:
        options.append({
            "id": "audio_mp3",
            "label_fa": "فقط صدا (MP3)",
            "label_en": "Audio Only (MP3)",
            "height": 0,
            "est_size": best_audio_size,
        })
    options.append({
        "id": "audio_m4a",
        "label_fa": "فقط صدا (M4A)",
        "label_en": "Audio Only (M4A)",
        "height": 0,
        "est_size": best_audio_size,
    })

    return options


def _extract_subtitles(info: Dict[str, Any]) -> List[Dict[str, Any]]:
    manual = info.get("subtitles") or {}
    auto = info.get("automatic_captions") or {}

    seen: Dict[str, Dict[str, Any]] = {}

    def _add(lang_code: str, tracks: Any, is_auto: bool) -> None:
        if not lang_code or lang_code == "live_chat":
            return
        if lang_code in seen:
            return
        name = LANG_NAMES.get(lang_code)
        if not name and isinstance(tracks, list) and tracks:
            first = tracks[0]
            if isinstance(first, dict) and first.get("name"):
                name = str(first["name"])
        if not name:
            name = lang_code
        seen[lang_code] = {
            "lang": lang_code,
            "name": name,
            "auto": is_auto,
        }

    for code, tracks in manual.items():
        _add(code, tracks, is_auto=False)
    for code, tracks in auto.items():
        _add(code, tracks, is_auto=True)

    # Sort: priority languages first (manual before auto), then manual alphabetically, then auto alphabetically
    def sort_key(item: Dict[str, Any]) -> Tuple[int, int, str]:
        code = item["lang"]
        if code in PRIORITY_SUB_LANGS:
            return (0, PRIORITY_SUB_LANGS.index(code), code)
        return (1 if not item["auto"] else 2, 0, code)

    result = sorted(seen.values(), key=sort_key)
    # Keep list clean & manageable (priority + all manual + top auto captions)
    trimmed: List[Dict[str, Any]] = []
    auto_extra = 0
    for s in result:
        if not s["auto"] or s["lang"] in PRIORITY_SUB_LANGS:
            trimmed.append(s)
        elif auto_extra < 15:
            trimmed.append(s)
            auto_extra += 1
    return trimmed


def fetch_video_info(url: str, cfg: Config) -> Dict[str, Any]:
    ytdlp = find_ytdlp()
    if not ytdlp:
        raise RuntimeError("ytdlp_missing")

    ok, clean_url = validate_youtube_url(url)
    if not ok:
        raise ValueError(clean_url)

    has_ffmpeg = bool(find_ffmpeg())
    tmp_cookie_dir = None
    cookies_copy = None
    eff_cookies = get_effective_cookies_path(cfg)
    if eff_cookies:
        tmp_cookie_dir = tempfile.mkdtemp(prefix="fd_ytc_")
        cookies_copy = Path(tmp_cookie_dir) / "cookies.txt"
        try:
            shutil.copyfile(str(eff_cookies), str(cookies_copy))
        except Exception:
            cookies_copy = None

    cmd = _base_ytdlp_cmd(ytdlp, cfg, cookies_copy=cookies_copy) + [
        "--dump-single-json",
        "--skip-download",
        "--socket-timeout", "20",
        "--",
        clean_url,
    ]

    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=45,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("timeout")
    finally:
        if tmp_cookie_dir:
            shutil.rmtree(tmp_cookie_dir, ignore_errors=True)

    if proc.returncode != 0:
        err_msg = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        detail = err_msg[-1] if err_msg else "Failed to inspect YouTube video"
        raise RuntimeError(detail)

    try:
        info = json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except Exception:
        raise RuntimeError("Invalid metadata returned from yt-dlp")

    return {
        "ok": True,
        "id": info.get("id") or "",
        "title": info.get("title") or "YouTube Video",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": int(info.get("duration") or 0),
        "view_count": int(info.get("view_count") or 0),
        "thumbnail": info.get("thumbnail") or "",
        "webpage_url": info.get("webpage_url") or clean_url,
        "has_ffmpeg": has_ffmpeg,
        "qualities": _extract_qualities(info, has_ffmpeg),
        "subtitles": _extract_subtitles(info),
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class YouTubeManager:
    """Manages background yt-dlp download jobs and stores outputs into FastDrop Storage."""

    def __init__(self, cfg: Config, storage: Storage):
        self.cfg = cfg
        self.storage = storage
        self.tmp_root = Path(cfg.data_dir) / "yt_tmp"
        self.tmp_root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._procs: Dict[str, subprocess.Popen] = {}
        self._cleanup_stale_tmp()

    def _cleanup_stale_tmp(self) -> None:
        try:
            for entry in self.tmp_root.iterdir():
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
        except Exception:
            pass

    def _prune_old_jobs(self) -> None:
        now = time.time()
        with self._lock:
            stale = [
                jid for jid, j in self._jobs.items()
                if j["status"] in ("done", "error", "canceled") and (now - j["updated_at"]) > JOB_TTL_SECONDS
            ]
            for jid in stale:
                self._jobs.pop(jid, None)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        self._prune_old_jobs()
        with self._lock:
            j = self._jobs.get(job_id)
            return dict(j) if j else None

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return False
            job["canceled"] = True
            proc = self._procs.get(job_id)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        return True

    def start_download(
        self,
        *,
        url: str,
        quality: str,
        subtitle_lang: str,
        subtitle_mode: str,
        expires_at: Optional[int],
        password: str,
        max_downloads: int,
        custom_slug: str,
        base_url: str,
    ) -> Dict[str, Any]:
        ytdlp = find_ytdlp()
        if not ytdlp:
            raise RuntimeError("ytdlp_missing")

        ok, clean_url = validate_youtube_url(url)
        if not ok:
            raise ValueError(clean_url)

        self._prune_old_jobs()
        with self._lock:
            active = sum(1 for j in self._jobs.values() if j["status"] in ("queued", "downloading", "processing"))
            if active >= MAX_CONCURRENT_JOBS:
                raise RuntimeError("too_many_jobs")

            job_id = secrets.token_hex(8)
            now = time.time()
            job = {
                "job_id": job_id,
                "status": "queued",
                "stage": "starting",
                "percent": 0.0,
                "speed": "",
                "eta": "",
                "total_str": "",
                "error": "",
                "items": [],
                "canceled": False,
                "created_at": now,
                "updated_at": now,
            }
            self._jobs[job_id] = job

        t = threading.Thread(
            target=self._run_job,
            kwargs={
                "job_id": job_id,
                "ytdlp": ytdlp,
                "url": clean_url,
                "quality": (quality or "best").strip(),
                "subtitle_lang": (subtitle_lang or "").strip(),
                "subtitle_mode": (subtitle_mode or "none").strip(),
                "expires_at": expires_at,
                "password": password,
                "max_downloads": max_downloads,
                "custom_slug": custom_slug,
                "base_url": base_url,
            },
            daemon=True,
            name=f"yt-{job_id}",
        )
        t.start()
        return self.get_job(job_id)  # type: ignore

    def _update(self, job_id: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.update(fields)
                job["updated_at"] = time.time()

    def _build_command(
        self,
        ytdlp: str,
        work_dir: Path,
        url: str,
        quality: str,
        subtitle_lang: str,
        subtitle_mode: str,
        has_ffmpeg: bool,
    ) -> List[str]:
        cookies_copy = None
        eff_cookies = get_effective_cookies_path(self.cfg)
        if eff_cookies:
            cookies_copy = work_dir / ".cookies.txt"
            try:
                shutil.copyfile(str(eff_cookies), str(cookies_copy))
            except Exception:
                cookies_copy = None

        cmd = _base_ytdlp_cmd(ytdlp, self.cfg, cookies_copy=cookies_copy) + [
            "--newline",
            "--progress",
            "--restrict-filenames",
            "--trim-filenames", "120",
            "--socket-timeout", "25",
            "-o", str(work_dir / "%(title)s.%(ext)s"),
        ]

        if self.cfg.max_upload_mb > 0:
            cmd.extend(["--max-filesize", f"{self.cfg.max_upload_mb}M"])

        # Validate subtitle language token strictly
        safe_sub_lang = subtitle_lang if re.match(r"^[a-zA-Z0-9_-]{2,20}$", subtitle_lang) else ""
        if subtitle_mode not in ("none", "embed", "separate", "both", "sub_only"):
            subtitle_mode = "none"
        if not safe_sub_lang:
            subtitle_mode = "none"

        if subtitle_mode == "sub_only":
            cmd.extend([
                "--skip-download",
                "--write-subs",
                "--write-auto-subs",
                "--sub-langs", safe_sub_lang,
            ])
            if has_ffmpeg:
                cmd.extend(["--convert-subs", "srt"])
            cmd.extend(["--", url])
            return cmd

        # Video / Audio quality selector
        if quality == "audio_mp3" and has_ffmpeg:
            cmd.extend(["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"])
        elif quality == "audio_m4a":
            if has_ffmpeg:
                cmd.extend(["-f", "bestaudio[ext=m4a]/bestaudio/best", "-x", "--audio-format", "m4a"])
            else:
                cmd.extend(["-f", "bestaudio[ext=m4a]/bestaudio/best"])
        elif quality.isdigit():
            h = int(quality)
            if has_ffmpeg:
                cmd.extend([
                    "-f",
                    f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={h}]+bestaudio/best[height<={h}]/best",
                    "--merge-output-format", "mp4",
                ])
            else:
                cmd.extend(["-f", f"best[height<={h}][ext=mp4]/best[height<={h}]/best"])
        else:
            if has_ffmpeg:
                cmd.extend([
                    "-f",
                    "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",
                    "--merge-output-format", "mp4",
                ])
            else:
                cmd.extend(["-f", "best[ext=mp4]/best"])

        # Subtitles alongside video (skip embed on audio-only)
        is_audio = quality in ("audio_mp3", "audio_m4a")
        if safe_sub_lang and subtitle_mode in ("embed", "separate", "both"):
            cmd.extend([
                "--write-subs",
                "--write-auto-subs",
                "--sub-langs", safe_sub_lang,
            ])
            if has_ffmpeg:
                cmd.extend(["--convert-subs", "srt"])
            if not is_audio and has_ffmpeg and subtitle_mode in ("embed", "both"):
                cmd.append("--embed-subs")

        cmd.extend(["--", url])
        return cmd

    def _run_job(
        self,
        *,
        job_id: str,
        ytdlp: str,
        url: str,
        quality: str,
        subtitle_lang: str,
        subtitle_mode: str,
        expires_at: Optional[int],
        password: str,
        max_downloads: int,
        custom_slug: str,
        base_url: str,
    ) -> None:
        work_dir = self.tmp_root / job_id
        work_dir.mkdir(parents=True, exist_ok=True)
        has_ffmpeg = bool(find_ffmpeg())

        try:
            cmd = self._build_command(ytdlp, work_dir, url, quality, subtitle_lang, subtitle_mode, has_ffmpeg)
            self._update(job_id, status="downloading", stage="downloading", percent=0.0)

            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                encoding="utf-8",
                errors="replace",
            )
            with self._lock:
                self._procs[job_id] = proc

            last_lines: List[str] = []
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                last_lines.append(line)
                if len(last_lines) > 12:
                    last_lines.pop(0)

                m = PROGRESS_RE.search(line)
                if m:
                    pct = float(m.group(1))
                    self._update(
                        job_id,
                        status="downloading",
                        stage="downloading",
                        percent=min(99.0, pct),
                        total_str=m.group(2) or "",
                        speed=m.group(3) or "",
                        eta=m.group(4) or "",
                    )
                elif any(tag in line for tag in ("[Merger]", "[ExtractAudio]", "[EmbedSubtitle]", "[SubtitlesConvertor]")):
                    self._update(job_id, status="processing", stage="merging", percent=99.0, speed="", eta="")

            ret = proc.wait()
            with self._lock:
                self._procs.pop(job_id, None)
                was_canceled = self._jobs.get(job_id, {}).get("canceled", False)

            if was_canceled:
                self._update(job_id, status="canceled", stage="canceled", error="Download canceled")
                return

            if ret != 0:
                err_text = "Download failed"
                for ln in reversed(last_lines):
                    if "ERROR:" in ln:
                        err_text = ln.split("ERROR:", 1)[1].strip()
                        break
                self._update(job_id, status="error", stage="error", error=err_text)
                return

            # Collect output files (skip temp .part / .ytdl / hidden .cookies.txt)
            produced = [
                p for p in sorted(work_dir.iterdir())
                if p.is_file() and not p.name.startswith(".") and not p.name.endswith((".part", ".ytdl", ".temp"))
            ]
            if not produced:
                self._update(
                    job_id,
                    status="error",
                    stage="error",
                    error="No output file was produced (subtitle may be unavailable for this language).",
                )
                return

            # If user asked for embed-only (not separate/both/sub_only), drop leftover .srt/.vtt sidecar
            if subtitle_mode == "embed":
                media_only = [p for p in produced if p.suffix.lower() not in (".srt", ".vtt", ".ass", ".ttml")]
                if media_only:
                    produced = media_only

            # Sort media files before subtitle files
            produced.sort(key=lambda p: (1 if p.suffix.lower() in (".srt", ".vtt", ".ass") else 0, p.name))

            stored_results: List[Dict[str, Any]] = []
            max_bytes = self.cfg.max_upload_bytes
            for idx, fpath in enumerate(produced):
                size = fpath.stat().st_size
                if max_bytes > 0 and size > max_bytes:
                    raise RuntimeError(f"Downloaded file exceeds server limit ({self.cfg.max_upload_mb} MB)")

                stored_name = secrets.token_hex(16)
                dest = self.cfg.files_dir / stored_name
                sha256 = _sha256_file(fpath)
                shutil.move(str(fpath), str(dest))

                clean_name = sanitize_filename(fpath.name)
                ext = fpath.suffix.lower()
                mime_map = {
                    ".mp4": "video/mp4",
                    ".webm": "video/webm",
                    ".mkv": "video/x-matroska",
                    ".mp3": "audio/mpeg",
                    ".m4a": "audio/mp4",
                    ".opus": "audio/ogg",
                    ".srt": "text/plain; charset=utf-8",
                    ".vtt": "text/vtt; charset=utf-8",
                }
                mime = mime_map.get(ext, "application/octet-stream")

                slug = custom_slug if (idx == 0 and len(produced) == 1) else ""
                try:
                    item = self.storage.create_file_item(
                        filename=clean_name,
                        stored_name=stored_name,
                        mime_type=mime,
                        size=size,
                        sha256=sha256,
                        expires_at=expires_at,
                        password=password,
                        max_downloads=max_downloads,
                        custom_slug=slug,
                    )
                except ValueError:
                    # Fallback to auto slug if custom slug collided
                    item = self.storage.create_file_item(
                        filename=clean_name,
                        stored_name=stored_name,
                        mime_type=mime,
                        size=size,
                        sha256=sha256,
                        expires_at=expires_at,
                        password=password,
                        max_downloads=max_downloads,
                        custom_slug="",
                    )

                item_id = item["id"]
                stored_results.append({
                    "ok": True,
                    "id": item_id,
                    "kind": "file",
                    "filename": item["filename"],
                    "mime_type": item["mime_type"],
                    "size": item["size"],
                    "sha256": item["sha256"],
                    "downloads": item["downloads"],
                    "max_downloads": item["max_downloads"],
                    "created_at": item["created_at"],
                    "expires_at": item["expires_at"],
                    "has_password": bool(item.get("has_password")),
                    "short_url": f"{base_url}/{item_id}",
                    "direct_url": f"{base_url}/d/{item_id}",
                    "raw_url": f"{base_url}/d/{item_id}",
                    "delete_token": item["delete_token"],
                })

            self._update(job_id, status="done", stage="done", percent=100.0, items=stored_results)

        except Exception as exc:
            LOG.warning("YouTube job %s failed: %s", job_id, exc)
            self._update(job_id, status="error", stage="error", error=str(exc))
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
