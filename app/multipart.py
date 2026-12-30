"""Zero-dependency streaming multipart/form-data parser.

Handles arbitrarily large file uploads in O(1) memory without relying on the
deprecated/removed `cgi` module.
"""

import hashlib
import os
import re
import secrets
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote

CHUNK_SIZE = 65536


class MultipartError(Exception):
    """Raised when multipart input is malformed or exceeds size limits."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class UploadedFile:
    def __init__(
        self,
        field_name: str,
        filename: str,
        stored_name: str,
        path: Path,
        content_type: str,
        size: int,
        sha256: str,
    ):
        self.field_name = field_name
        self.filename = filename
        self.stored_name = stored_name
        self.path = path
        self.content_type = content_type
        self.size = size
        self.sha256 = sha256


def extract_boundary(content_type: str) -> bytes:
    if not content_type:
        raise MultipartError("Missing Content-Type header", 400)
    match = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, re.IGNORECASE)
    if not match:
        raise MultipartError("Missing multipart boundary", 400)
    boundary = (match.group(1) or match.group(2) or "").strip()
    if not boundary:
        raise MultipartError("Empty multipart boundary", 400)
    return boundary.encode("latin-1")


def _parse_content_disposition(header_val: str) -> Tuple[str, Optional[str]]:
    name = ""
    filename = None

    m_name = re.search(r'name="([^"]*)"', header_val)
    if m_name:
        name = m_name.group(1)

    # RFC 5987 filename*=UTF-8''... takes precedence over filename="..."
    m_ext = re.search(r"filename\*=([^;]+)", header_val, re.IGNORECASE)
    if m_ext:
        raw = m_ext.group(1).strip().strip('"')
        parts = raw.split("''", 1)
        if len(parts) == 2:
            filename = unquote(parts[1])
        else:
            filename = unquote(raw)
    else:
        m_fn = re.search(r'filename="([^"]*)"', header_val)
        if m_fn:
            filename = m_fn.group(1)

    return name, filename


def sanitize_filename(filename: str) -> str:
    """Keep any Unicode/Persian filename safe while stripping path traversal chars."""
    if not filename:
        return "file"
    # Strip directory components (both / and \)
    name = filename.replace("\\", "/").split("/")[-1]
    # Remove null bytes and control characters
    name = "".join(ch for ch in name if ord(ch) >= 32 and ch != "\x7f")
    name = name.strip().strip(".")
    if not name:
        return "file"
    # Limit length while preserving extension
    if len(name) > 200:
        stem, dot, ext = name.rpartition(".")
        if dot and len(ext) <= 20:
            name = stem[: 200 - len(ext) - 1] + "." + ext
        else:
            name = name[:200]
    return name


class _BoundedReader:
    def __init__(self, rfile, remaining: int):
        self._rfile = rfile
        self.remaining = remaining

    def read(self, n: int = CHUNK_SIZE) -> bytes:
        if self.remaining <= 0:
            return b""
        to_read = min(n, self.remaining)
        data = self._rfile.read(to_read)
        if not data:
            self.remaining = 0
            return b""
        self.remaining -= len(data)
        return data


def parse_multipart_stream(
    rfile,
    content_type: str,
    content_length: int,
    files_dir: Path,
    max_file_bytes: int = 0,
    max_field_bytes: int = 16 * 1024 * 1024,
) -> Tuple[Dict[str, str], List[UploadedFile]]:
    """Stream-parse multipart/form-data into (fields, uploaded_files)."""
    boundary = extract_boundary(content_type)
    first_delim = b"--" + boundary
    mid_delim = b"\r\n--" + boundary
    tail_keep = len(mid_delim) + 4  # keep enough bytes to catch boundary across chunks

    reader = _BoundedReader(rfile, content_length)
    buf = b""
    fields: Dict[str, str] = {}
    uploaded: List[UploadedFile] = []

    def cleanup_uploaded() -> None:
        for item in uploaded:
            try:
                if item.path.exists():
                    item.path.unlink()
            except Exception:
                pass

    def fill(min_bytes: int) -> None:
        nonlocal buf
        while len(buf) < min_bytes and reader.remaining > 0:
            chunk = reader.read(CHUNK_SIZE)
            if not chunk:
                break
            buf += chunk

    try:
        # Locate opening boundary
        fill(len(first_delim) + 4)
        idx = buf.find(first_delim)
        while idx == -1 and reader.remaining > 0:
            # Discard preamble safely while keeping tail
            if len(buf) > len(first_delim):
                buf = buf[-len(first_delim):]
            chunk = reader.read(CHUNK_SIZE)
            if not chunk:
                break
            buf += chunk
            idx = buf.find(first_delim)

        if idx == -1:
            raise MultipartError("Multipart boundary not found in request body", 400)

        buf = buf[idx + len(first_delim):]

        while True:
            fill(4)
            if buf.startswith(b"--"):
                # Reached closing boundary --boundary--
                break
            if buf.startswith(b"\r\n"):
                buf = buf[2:]
            elif buf.startswith(b"\n"):
                buf = buf[1:]
            else:
                if not buf:
                    break
                raise MultipartError("Malformed boundary line ending", 400)

            # Read part headers until \r\n\r\n
            header_end = buf.find(b"\r\n\r\n")
            while header_end == -1:
                if len(buf) > 65536:
                    raise MultipartError("Part headers too large", 400)
                if reader.remaining <= 0:
                    raise MultipartError("Unexpected EOF inside part headers", 400)
                chunk = reader.read(CHUNK_SIZE)
                if not chunk:
                    raise MultipartError("Unexpected EOF inside part headers", 400)
                buf += chunk
                header_end = buf.find(b"\r\n\r\n")

            raw_headers = buf[:header_end].decode("utf-8", errors="replace")
            buf = buf[header_end + 4:]

            headers: Dict[str, str] = {}
            for line in raw_headers.split("\r\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            disp = headers.get("content-disposition", "")
            field_name, raw_filename = _parse_content_disposition(disp)
            part_ct = headers.get("content-type", "application/octet-stream")

            is_file = raw_filename is not None

            if is_file:
                clean_name = sanitize_filename(raw_filename or "file")
                stored_name = secrets.token_hex(16)
                part_path = files_dir / f"{stored_name}.part"
                final_path = files_dir / stored_name
                hasher = hashlib.sha256()
                written = 0

                try:
                    with open(part_path, "wb") as out:
                        while True:
                            pos = buf.find(mid_delim)
                            if pos != -1:
                                data = buf[:pos]
                                if data:
                                    written += len(data)
                                    if max_file_bytes > 0 and written > max_file_bytes:
                                        raise MultipartError("File exceeds maximum upload size", 413)
                                    out.write(data)
                                    hasher.update(data)
                                buf = buf[pos + len(mid_delim):]
                                break

                            if len(buf) > tail_keep:
                                flush_len = len(buf) - tail_keep
                                data = buf[:flush_len]
                                written += len(data)
                                if max_file_bytes > 0 and written > max_file_bytes:
                                    raise MultipartError("File exceeds maximum upload size", 413)
                                out.write(data)
                                hasher.update(data)
                                buf = buf[flush_len:]

                            if reader.remaining <= 0:
                                raise MultipartError("Unexpected EOF inside file part", 400)
                            chunk = reader.read(CHUNK_SIZE)
                            if not chunk:
                                raise MultipartError("Unexpected EOF inside file part", 400)
                            buf += chunk

                    os.replace(part_path, final_path)
                except Exception:
                    try:
                        if part_path.exists():
                            part_path.unlink()
                    except Exception:
                        pass
                    raise

                uploaded.append(
                    UploadedFile(
                        field_name=field_name,
                        filename=clean_name,
                        stored_name=stored_name,
                        path=final_path,
                        content_type=part_ct or "application/octet-stream",
                        size=written,
                        sha256=hasher.hexdigest(),
                    )
                )
            else:
                chunks: List[bytes] = []
                total_len = 0
                while True:
                    pos = buf.find(mid_delim)
                    if pos != -1:
                        data = buf[:pos]
                        total_len += len(data)
                        if total_len > max_field_bytes:
                            raise MultipartError("Form field too large", 413)
                        chunks.append(data)
                        buf = buf[pos + len(mid_delim):]
                        break

                    if len(buf) > tail_keep:
                        flush_len = len(buf) - tail_keep
                        data = buf[:flush_len]
                        total_len += len(data)
                        if total_len > max_field_bytes:
                            raise MultipartError("Form field too large", 413)
                        chunks.append(data)
                        buf = buf[flush_len:]

                    if reader.remaining <= 0:
                        raise MultipartError("Unexpected EOF inside form field", 400)
                    chunk = reader.read(CHUNK_SIZE)
                    if not chunk:
                        raise MultipartError("Unexpected EOF inside form field", 400)
                    buf += chunk

                if field_name:
                    fields[field_name] = b"".join(chunks).decode("utf-8", errors="replace")

        return fields, uploaded
    except Exception:
        cleanup_uploaded()
        raise
