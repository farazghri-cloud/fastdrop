"""HTML templates for FastDrop share, download, text viewer, and error pages.

100% self-contained with zero external CDN requests so everything works offline
on Iranian intranet (national internet) and air-gapped networks.
"""

import html
import json
from typing import Any, Dict

SAFE_PREVIEW_IMAGE = {"image/png", "image/jpeg", "image/gif", "image/webp"}
SAFE_PREVIEW_VIDEO = {"video/mp4", "video/webm"}
SAFE_PREVIEW_AUDIO = {"audio/mpeg", "audio/ogg", "audio/wav", "audio/mp4"}


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def render_item_page(item: Dict[str, Any], site_title: str, base_url: str, default_lang: str = "fa") -> str:
    item_id = item["id"]
    kind = item["kind"]
    locked = bool(item.get("has_password"))
    short_url = f"{base_url}/{item_id}"
    direct_url = f"{base_url}/d/{item_id}" if kind == "file" else f"{base_url}/r/{item_id}"
    preview_url = f"{base_url}/p/{item_id}"

    mime = (item.get("mime_type") or "application/octet-stream").split(";")[0].strip().lower()
    preview_kind = ""
    if kind == "file":
        if mime in SAFE_PREVIEW_IMAGE:
            preview_kind = "image"
        elif mime in SAFE_PREVIEW_VIDEO:
            preview_kind = "video"
        elif mime in SAFE_PREVIEW_AUDIO:
            preview_kind = "audio"

    payload = {
        "id": item_id,
        "kind": kind,
        "title": item.get("title") or "",
        "filename": item.get("filename") or "",
        "mime_type": item.get("mime_type") or "application/octet-stream",
        "size": item.get("size") or 0,
        "sha256": item.get("sha256") or "",
        "downloads": item.get("downloads") or 0,
        "max_downloads": item.get("max_downloads") or 0,
        "created_at": item.get("created_at") or 0,
        "expires_at": item.get("expires_at"),
        "has_password": locked,
        "burned": bool(item.get("burned")),
        "text_content": "" if locked else (item.get("text_content") or ""),
        "short_url": short_url,
        "direct_url": direct_url,
        "preview_url": preview_url,
        "preview_kind": preview_kind,
        "site_title": site_title,
        "default_lang": default_lang,
    }

    page_title = (
        f"{item.get('filename') or item_id} - {site_title}"
        if kind == "file"
        else f"{item.get('title') or item_id} - {site_title}"
    )

    return f"""<!DOCTYPE html>
<html lang="{_esc(default_lang)}" dir="{'rtl' if default_lang == 'fa' else 'ltr'}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>{_esc(page_title)}</title>
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <div class="bg-orb bg-orb-1" aria-hidden="true"></div>
  <div class="bg-orb bg-orb-2" aria-hidden="true"></div>

  <header class="topbar">
    <div class="container topbar-inner">
      <a href="/" class="brand">
        <span class="brand-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 3v12"/>
            <path d="m7 10 5-7 5 7"/>
            <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>
          </svg>
        </span>
        <span class="brand-name">{_esc(site_title)}</span>
      </a>
      <div class="topbar-actions">
        <a href="/" class="btn btn-ghost btn-sm" id="nav-new-upload"></a>
        <button type="button" class="icon-btn" id="lang-toggle" title="Language">EN</button>
        <button type="button" class="icon-btn" id="theme-toggle" title="Theme" aria-label="Theme">
          <svg id="theme-icon-sun" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>
          <svg id="theme-icon-moon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" style="display:none"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
      </div>
    </div>
  </header>

  <main class="container main-shell">
    <section class="card view-card" id="item-root"></section>
  </main>

  <div class="modal-backdrop" id="qr-modal" style="display:none">
    <div class="modal-card">
      <div class="modal-header">
        <h3 id="qr-modal-title">QR Code</h3>
        <button type="button" class="icon-btn" id="qr-close">&times;</button>
      </div>
      <div class="qr-box" id="qr-container"></div>
      <p class="mono-url" id="qr-url-label" dir="ltr"></p>
    </div>
  </div>

  <div class="toast-stack" id="toast-stack"></div>

  <script>window.__FASTDROP_ITEM__ = {_safe_json_for_script(payload)};</script>
  <script src="/static/qr.js"></script>
  <script src="/static/view.js"></script>
</body>
</html>"""


def render_not_found(site_title: str, default_lang: str = "fa") -> str:
    is_fa = default_lang == "fa"
    heading = "لینک پیدا نشد یا منقضی شده است" if is_fa else "Link Not Found or Expired"
    desc = (
        "این فایل یا متن ممکن است حذف شده، منقضی شده یا به سقف مجاز دانلود رسیده باشد."
        if is_fa
        else "This file or text may have been deleted, expired, or reached its download limit."
    )
    btn = "بازگشت به صفحه اصلی" if is_fa else "Back to Home"
    return f"""<!DOCTYPE html>
<html lang="{_esc(default_lang)}" dir="{'rtl' if is_fa else 'ltr'}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>404 - {_esc(site_title)}</title>
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <div class="bg-orb bg-orb-1" aria-hidden="true"></div>
  <div class="bg-orb bg-orb-2" aria-hidden="true"></div>
  <main class="container main-shell">
    <section class="card empty-state-card">
      <div class="empty-code">404</div>
      <h1>{_esc(heading)}</h1>
      <p class="muted">{_esc(desc)}</p>
      <a href="/" class="btn btn-primary">{_esc(btn)}</a>
    </section>
  </main>
  <script>
    (function() {{
      var t = localStorage.getItem('fastdrop_theme');
      if (t === 'light') document.documentElement.setAttribute('data-theme', 'light');
    }})();
  </script>
</body>
</html>"""
