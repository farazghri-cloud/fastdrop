"""Configuration loader for FastDrop (Python 3.6+ compatible)."""

import json
import os
from pathlib import Path
from typing import Optional


def _parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _parse_int(value, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class Config:
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 8080,
        data_dir: str = "./data",
        site_title: str = "FastDrop",
        base_url: str = "",
        max_upload_mb: int = 2048,
        max_text_kb: int = 10240,
        default_expire_hours: int = 168,
        allow_permanent: bool = True,
        upload_pin: str = "",
        cleanup_interval_sec: int = 300,
        ssl_enabled: bool = False,
        ssl_cert: str = "",
        ssl_key: str = "",
        http_redirect_port: int = 0,
        acme_webroot: str = "",
        default_lang: str = "fa",
        secret_key: str = "",
        yt_cookies_file: str = "",
        config_path: Optional[str] = None,
    ):
        self.host = host
        self.port = port
        self.data_dir = data_dir
        self.site_title = site_title
        self.base_url = base_url
        self.max_upload_mb = max_upload_mb
        self.max_text_kb = max_text_kb
        self.default_expire_hours = default_expire_hours
        self.allow_permanent = allow_permanent
        self.upload_pin = upload_pin
        self.cleanup_interval_sec = cleanup_interval_sec
        self.ssl_enabled = ssl_enabled
        self.ssl_cert = ssl_cert
        self.ssl_key = ssl_key
        self.http_redirect_port = http_redirect_port
        self.acme_webroot = acme_webroot
        self.default_lang = default_lang
        self.secret_key = secret_key
        self.yt_cookies_file = yt_cookies_file
        self.config_path = config_path

    @property
    def files_dir(self) -> Path:
        return Path(self.data_dir) / "files"

    @property
    def db_path(self) -> Path:
        return Path(self.data_dir) / "fastdrop.db"

    @property
    def max_upload_bytes(self) -> int:
        if self.max_upload_mb <= 0:
            return 0
        return self.max_upload_mb * 1024 * 1024

    @property
    def max_text_bytes(self) -> int:
        return max(1024, self.max_text_kb * 1024)

    def ensure_dirs(self) -> None:
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        if self.acme_webroot:
            Path(self.acme_webroot).mkdir(parents=True, exist_ok=True)

    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "Config":
        raw = {}
        candidate_paths = []
        if config_path:
            candidate_paths.append(config_path)
        env_cfg = os.environ.get("FASTDROP_CONFIG")
        if env_cfg:
            candidate_paths.append(env_cfg)
        candidate_paths.extend(["/etc/fastdrop/config.json", "./config.json"])

        loaded_path = None
        for path in candidate_paths:
            if path and os.path.isfile(path):
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                        if isinstance(data, dict):
                            raw = data
                            loaded_path = path
                            break
                except Exception:
                    pass

        def get(key: str, env_key: str, default):
            env_val = os.environ.get(env_key)
            if env_val is not None and env_val != "":
                return env_val
            return raw.get(key, default)

        return cls(
            host=str(get("host", "FASTDROP_HOST", "0.0.0.0")),
            port=_parse_int(get("port", "FASTDROP_PORT", 8080), 8080),
            data_dir=str(get("data_dir", "FASTDROP_DATA_DIR", "./data")),
            site_title=str(get("site_title", "FASTDROP_SITE_TITLE", "FastDrop")),
            base_url=str(get("base_url", "FASTDROP_BASE_URL", "")).rstrip("/"),
            max_upload_mb=_parse_int(get("max_upload_mb", "FASTDROP_MAX_UPLOAD_MB", 2048), 2048),
            max_text_kb=_parse_int(get("max_text_kb", "FASTDROP_MAX_TEXT_KB", 10240), 10240),
            default_expire_hours=_parse_int(get("default_expire_hours", "FASTDROP_DEFAULT_EXPIRE_HOURS", 168), 168),
            allow_permanent=_parse_bool(get("allow_permanent", "FASTDROP_ALLOW_PERMANENT", True), True),
            upload_pin=str(get("upload_pin", "FASTDROP_UPLOAD_PIN", "")),
            cleanup_interval_sec=_parse_int(get("cleanup_interval_sec", "FASTDROP_CLEANUP_INTERVAL", 300), 300),
            ssl_enabled=_parse_bool(get("ssl_enabled", "FASTDROP_SSL_ENABLED", False), False),
            ssl_cert=str(get("ssl_cert", "FASTDROP_SSL_CERT", "")),
            ssl_key=str(get("ssl_key", "FASTDROP_SSL_KEY", "")),
            http_redirect_port=_parse_int(get("http_redirect_port", "FASTDROP_HTTP_REDIRECT_PORT", 0), 0),
            acme_webroot=str(get("acme_webroot", "FASTDROP_ACME_WEBROOT", "")),
            default_lang=str(get("default_lang", "FASTDROP_DEFAULT_LANG", "fa")),
            secret_key=str(get("secret_key", "FASTDROP_SECRET_KEY", "")),
            yt_cookies_file=str(get("yt_cookies_file", "FASTDROP_YT_COOKIES_FILE", "")),
            config_path=loaded_path,
        )
