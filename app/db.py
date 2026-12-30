"""SQLite storage layer for FastDrop."""

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SHORT_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CUSTOM_SLUG_RE = re.compile(r"^[a-zA-Z0-9_-]{3,32}$")
RESERVED_SLUGS = {
    "api", "d", "p", "r", "s", "t", "v", "static", "health",
    "favicon.ico", "robots.txt", "admin", "login", "upload",
    "text", "files", "download", "assets", ".well-known",
}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), 120000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), 120000)
    return hmac.compare_digest(dk.hex(), expected)


def generate_short_id(length: int = 5) -> str:
    return "".join(secrets.choice(SHORT_ALPHABET) for _ in range(length))


def validate_custom_slug(slug: str) -> Tuple[bool, str]:
    slug = (slug or "").strip()
    if not slug:
        return True, ""
    if slug.lower() in RESERVED_SLUGS:
        return False, "reserved_slug"
    if not CUSTOM_SLUG_RE.match(slug):
        return False, "invalid_slug"
    return True, slug


class Storage:
    """Thread-safe SQLite metadata & filesystem storage."""

    def __init__(self, db_path: Path, files_dir: Path):
        self.db_path = Path(db_path)
        self.files_dir = Path(files_dir)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._local = threading.local()
        self._init_schema()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=10000;")
            self._local.conn = conn
        return conn

    def close_thread_conn(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            self._local.conn = None

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._conn()
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL CHECK(kind IN ('file', 'text')),
                    title TEXT NOT NULL DEFAULT '',
                    filename TEXT NOT NULL DEFAULT '',
                    stored_name TEXT NOT NULL DEFAULT '',
                    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
                    size INTEGER NOT NULL DEFAULT 0,
                    sha256 TEXT NOT NULL DEFAULT '',
                    text_content TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL DEFAULT '',
                    delete_token TEXT NOT NULL,
                    downloads INTEGER NOT NULL DEFAULT 0,
                    max_downloads INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_expires ON items(expires_at);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_items_created ON items(created_at);")
            conn.commit()

    def _pick_id(self, custom_slug: str = "") -> str:
        conn = self._conn()
        if custom_slug:
            row = conn.execute("SELECT 1 FROM items WHERE id = ?", (custom_slug,)).fetchone()
            if row is not None:
                raise ValueError("slug_taken")
            return custom_slug

        for length in (5, 5, 5, 6, 6, 7):
            candidate = generate_short_id(length)
            if candidate.lower() in RESERVED_SLUGS:
                continue
            row = conn.execute("SELECT 1 FROM items WHERE id = ?", (candidate,)).fetchone()
            if row is None:
                return candidate
        return generate_short_id(8)

    def create_file_item(
        self,
        *,
        filename: str,
        stored_name: str,
        mime_type: str,
        size: int,
        sha256: str,
        expires_at: Optional[int],
        password: str = "",
        max_downloads: int = 0,
        custom_slug: str = "",
    ) -> Dict[str, Any]:
        now = int(time.time())
        pw_hash = hash_password(password) if password else ""
        delete_token = secrets.token_urlsafe(24)

        with self._lock:
            item_id = self._pick_id(custom_slug)
            conn = self._conn()
            conn.execute(
                """
                INSERT INTO items (
                    id, kind, title, filename, stored_name, mime_type, size, sha256,
                    text_content, password_hash, delete_token, downloads, max_downloads,
                    created_at, expires_at
                ) VALUES (?, 'file', '', ?, ?, ?, ?, ?, '', ?, ?, 0, ?, ?, ?)
                """,
                (
                    item_id, filename, stored_name, mime_type, size, sha256,
                    pw_hash, delete_token, max(0, int(max_downloads)), now, expires_at,
                ),
            )
            conn.commit()
            return self.get_item(item_id, include_secret=True)  # type: ignore

    def create_text_item(
        self,
        *,
        text_content: str,
        title: str = "",
        expires_at: Optional[int],
        password: str = "",
        max_downloads: int = 0,
        custom_slug: str = "",
    ) -> Dict[str, Any]:
        now = int(time.time())
        encoded = text_content.encode("utf-8")
        size = len(encoded)
        sha256 = hashlib.sha256(encoded).hexdigest()
        pw_hash = hash_password(password) if password else ""
        delete_token = secrets.token_urlsafe(24)

        with self._lock:
            item_id = self._pick_id(custom_slug)
            conn = self._conn()
            conn.execute(
                """
                INSERT INTO items (
                    id, kind, title, filename, stored_name, mime_type, size, sha256,
                    text_content, password_hash, delete_token, downloads, max_downloads,
                    created_at, expires_at
                ) VALUES (?, 'text', ?, '', '', 'text/plain; charset=utf-8', ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    item_id, title.strip()[:160], size, sha256, text_content,
                    pw_hash, delete_token, max(0, int(max_downloads)), now, expires_at,
                ),
            )
            conn.commit()
            return self.get_item(item_id, include_secret=True)  # type: ignore

    def _row_to_dict(self, row: sqlite3.Row, include_secret: bool = False) -> Dict[str, Any]:
        data = dict(row)
        data["has_password"] = bool(data.get("password_hash"))
        if not include_secret:
            data.pop("password_hash", None)
            data.pop("delete_token", None)
        return data

    def get_item(self, item_id: str, include_secret: bool = False) -> Optional[Dict[str, Any]]:
        conn = self._conn()
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            return None
        now = int(time.time())
        if row["expires_at"] is not None and row["expires_at"] <= now:
            self.delete_item(item_id)
            return None
        if row["max_downloads"] > 0 and row["downloads"] >= row["max_downloads"]:
            self.delete_item(item_id)
            return None
        return self._row_to_dict(row, include_secret=include_secret)

    def check_password(self, item_id: str, password: str) -> bool:
        item = self.get_item(item_id, include_secret=True)
        if not item:
            return False
        if not item["password_hash"]:
            return True
        return verify_password(password, item["password_hash"])

    def record_access(self, item_id: str) -> Tuple[int, bool]:
        """Increment download/view counter. Returns (new_count, exhausted)."""
        with self._lock:
            conn = self._conn()
            row = conn.execute(
                "SELECT downloads, max_downloads FROM items WHERE id = ?", (item_id,)
            ).fetchone()
            if row is None:
                return 0, True
            new_count = int(row["downloads"]) + 1
            max_dl = int(row["max_downloads"])
            conn.execute("UPDATE items SET downloads = ? WHERE id = ?", (new_count, item_id))
            conn.commit()
            exhausted = max_dl > 0 and new_count >= max_dl
            return new_count, exhausted

    def delete_item(self, item_id: str, delete_token: Optional[str] = None) -> bool:
        with self._lock:
            conn = self._conn()
            row = conn.execute(
                "SELECT stored_name, delete_token FROM items WHERE id = ?", (item_id,)
            ).fetchone()
            if row is None:
                return False
            if delete_token is not None:
                if not hmac.compare_digest(str(row["delete_token"]), str(delete_token)):
                    return False
            stored_name = row["stored_name"]
            conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
            conn.commit()

        if stored_name:
            self._remove_file_safe(stored_name)
        return True

    def _remove_file_safe(self, stored_name: str) -> None:
        try:
            target = (self.files_dir / os.path.basename(stored_name)).resolve()
            if target.parent == self.files_dir.resolve() and target.is_file():
                target.unlink()
        except Exception:
            pass

    def cleanup_expired(self) -> int:
        now = int(time.time())
        removed_files: List[str] = []
        with self._lock:
            conn = self._conn()
            rows = conn.execute(
                """
                SELECT id, stored_name FROM items
                WHERE (expires_at IS NOT NULL AND expires_at <= ?)
                   OR (max_downloads > 0 AND downloads >= max_downloads)
                """,
                (now,),
            ).fetchall()
            if not rows:
                return 0
            ids = [r["id"] for r in rows]
            removed_files = [r["stored_name"] for r in rows if r["stored_name"]]
            placeholders = ",".join("?" for _ in ids)
            conn.execute(f"DELETE FROM items WHERE id IN ({placeholders})", ids)
            conn.commit()

        for fname in removed_files:
            self._remove_file_safe(fname)
        return len(rows)

    def cleanup_orphans(self) -> int:
        """Remove temp or orphaned files on disk not referenced in DB."""
        with self._lock:
            conn = self._conn()
            rows = conn.execute("SELECT stored_name FROM items WHERE stored_name != ''").fetchall()
            active = {r["stored_name"] for r in rows}

        removed = 0
        now = time.time()
        try:
            for entry in self.files_dir.iterdir():
                if not entry.is_file():
                    continue
                if entry.name.endswith(".part"):
                    # Only delete stale partial uploads older than 1 hour
                    if now - entry.stat().st_mtime > 3600:
                        entry.unlink()
                        removed += 1
                elif entry.name not in active:
                    entry.unlink()
                    removed += 1
        except Exception:
            pass
        return removed

    def stats(self) -> Dict[str, Any]:
        now = int(time.time())
        conn = self._conn()
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_items,
                SUM(CASE WHEN kind = 'file' THEN 1 ELSE 0 END) AS total_files,
                SUM(CASE WHEN kind = 'text' THEN 1 ELSE 0 END) AS total_texts,
                COALESCE(SUM(size), 0) AS total_bytes,
                COALESCE(SUM(downloads), 0) AS total_downloads
            FROM items
            WHERE (expires_at IS NULL OR expires_at > ?)
              AND (max_downloads = 0 OR downloads < max_downloads)
            """,
            (now,),
        ).fetchone()
        return {
            "total_items": int(row["total_items"] or 0),
            "total_files": int(row["total_files"] or 0),
            "total_texts": int(row["total_texts"] or 0),
            "total_bytes": int(row["total_bytes"] or 0),
            "total_downloads": int(row["total_downloads"] or 0),
        }
