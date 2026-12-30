/* FastDrop Item Download & Text Viewer Page (100% Offline, Bilingual FA/EN) */
(function () {
  "use strict";

  var item = window.__FASTDROP_ITEM__ || {};
  var accessToken = "";

  var I18N = {
    fa: {
      newUpload: "آپلود جدید",
      size: "حجم",
      type: "فرمت / نوع",
      downloads: "تعداد دریافت",
      views: "تعداد نمایش",
      expires: "انقضا",
      never: "دائمی",
      checksum: "کد SHA-256",
      downloadBtn: "دانلود فایل",
      copyShort: "کپی لینک کوتاه",
      copyDirect: "کپی لینک مستقیم",
      copyText: "کپی کل متن",
      downloadTxt: "دانلود فایل .txt",
      rawView: "نمایش خام (Raw)",
      qrBtn: "کد QR",
      monoToggle: "فونت کد",
      wrapToggle: "شکستن خطوط",
      previewBtn: "پیش‌نمایش فایل",
      lockTitle: "این محتوا با رمز عبور محافظت شده است",
      lockSub: "برای مشاهده یا دانلود، رمز عبور را وارد کنید:",
      lockPh: "رمز عبور...",
      unlockBtn: "باز کردن قفل",
      wrongPw: "رمز عبور اشتباه است",
      burnedNotice: "این آیتم یک‌بارمصرف بود و پس از این نمایش از سرور حذف شد.",
      burnWarn: "یک‌بارمصرف: پس از دانلود/نمایش حذف می‌شود",
      copied: "کپی شد!",
      errGeneric: "خطا در برقراری ارتباط",
      qrTitle: "اسکن کد QR",
      untitledText: "متن اشتراک‌گذاری شده",
      lines: "خط",
      chars: "کاراکتر",
    },
    en: {
      newUpload: "New Upload",
      size: "Size",
      type: "Type / MIME",
      downloads: "Downloads",
      views: "Views",
      expires: "Expires",
      never: "Never",
      checksum: "SHA-256",
      downloadBtn: "Download File",
      copyShort: "Copy Short Link",
      copyDirect: "Copy Direct Link",
      copyText: "Copy Text",
      downloadTxt: "Download .txt",
      rawView: "Raw Text",
      qrBtn: "QR Code",
      monoToggle: "Monospace",
      wrapToggle: "Word Wrap",
      previewBtn: "Preview Media",
      lockTitle: "Password Protected",
      lockSub: "Enter the password to access this content:",
      lockPh: "Password...",
      unlockBtn: "Unlock",
      wrongPw: "Incorrect password",
      burnedNotice: "This was a one-time item and has now been deleted from the server.",
      burnWarn: "Burn after reading: will be deleted after download",
      copied: "Copied!",
      errGeneric: "Request failed",
      qrTitle: "Scan QR Code",
      untitledText: "Shared Text",
      lines: "lines",
      chars: "chars",
    },
  };

  var lang = localStorage.getItem("fastdrop_lang") || item.default_lang || "fa";
  var theme = localStorage.getItem("fastdrop_theme") || "dark";
  var unlocked = !item.has_password;
  var textContent = item.text_content || "";
  var showPreview = false;
  var isMono = false;
  var isNowrap = false;

  function $(id) { return document.getElementById(id); }
  function t() { return I18N[lang] || I18N.fa; }

  function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "0 B";
    var units = ["B", "KB", "MB", "GB", "TB"];
    var idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
    var val = bytes / Math.pow(1024, idx);
    return (val >= 100 || idx === 0 ? val.toFixed(0) : val.toFixed(val >= 10 ? 1 : 2)) + " " + units[idx];
  }

  function formatExpiry(ts) {
    if (!ts) return t().never;
    var diff = ts - Math.floor(Date.now() / 1000);
    if (diff <= 0) return "0m";
    var d = Math.floor(diff / 86400);
    var h = Math.floor((diff % 86400) / 3600);
    var m = Math.floor((diff % 3600) / 60);
    if (lang === "fa") {
      if (d > 0) return d + " روز و " + h + " ساعت";
      if (h > 0) return h + " ساعت و " + m + " دقیقه";
      return Math.max(1, m) + " دقیقه";
    }
    if (d > 0) return d + "d " + h + "h";
    if (h > 0) return h + "h " + m + "m";
    return Math.max(1, m) + "m";
  }

  function toast(msg, kind) {
    var el = document.createElement("div");
    el.className = "toast " + (kind || "");
    el.textContent = msg;
    $("toast-stack").appendChild(el);
    setTimeout(function () { el.remove(); }, 3000);
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(
        function () { toast(t().copied, "success"); },
        function () { fallbackCopy(text); }
      );
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    try {
      document.execCommand("copy");
      toast(t().copied, "success");
    } catch (e) {}
    ta.remove();
  }

  function showQR(url) {
    if (!window.FastDropQR) return;
    $("qr-container").innerHTML = window.FastDropQR.renderSVG(url, 220);
    $("qr-url-label").textContent = url;
    $("qr-modal-title").textContent = t().qrTitle;
    $("qr-modal").style.display = "grid";
  }

  function applyTheme() {
    if (theme === "light") {
      document.documentElement.setAttribute("data-theme", "light");
      $("theme-icon-sun").style.display = "none";
      $("theme-icon-moon").style.display = "block";
    } else {
      document.documentElement.removeAttribute("data-theme");
      $("theme-icon-sun").style.display = "block";
      $("theme-icon-moon").style.display = "none";
    }
  }

  function fileExt(name) {
    if (!name || name.indexOf(".") === -1) return "FILE";
    var ext = name.split(".").pop().slice(0, 6);
    return ext || "FILE";
  }

  function withToken(url) {
    if (!accessToken) return url;
    return url + (url.indexOf("?") === -1 ? "?" : "&") + "token=" + encodeURIComponent(accessToken);
  }

  function render() {
    var d = t();
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "fa" ? "rtl" : "ltr";
    $("lang-toggle").textContent = lang === "fa" ? "EN" : "فا";
    $("nav-new-upload").textContent = d.newUpload;

    var root = $("item-root");
    root.innerHTML = "";

    // Header
    var hero = document.createElement("div");
    hero.className = "file-hero";

    var badge = document.createElement("div");
    badge.className = "file-badge";
    badge.textContent = item.kind === "file" ? fileExt(item.filename) : "TXT";
    hero.appendChild(badge);

    var headText = document.createElement("div");
    headText.style.flex = "1";
    headText.style.minWidth = "0";

    var h1 = document.createElement("h1");
    h1.className = "file-title";
    h1.textContent = item.kind === "file" ? item.filename : (item.title || d.untitledText);
    headText.appendChild(h1);

    var badges = document.createElement("div");
    badges.className = "badge-row";
    badges.style.justifyContent = "flex-start";

    var idPill = document.createElement("span");
    idPill.className = "pill";
    idPill.dir = "ltr";
    idPill.textContent = "/" + item.id;
    badges.appendChild(idPill);

    if (item.burned) {
      var burnDone = document.createElement("span");
      burnDone.className = "pill pill-danger";
      burnDone.textContent = d.burnedNotice;
      badges.appendChild(burnDone);
    } else if (item.max_downloads === 1) {
      var burnP = document.createElement("span");
      burnP.className = "pill pill-warn";
      burnP.textContent = d.burnWarn;
      badges.appendChild(burnP);
    }

    headText.appendChild(badges);
    hero.appendChild(headText);
    root.appendChild(hero);

    // Metadata Grid
    var grid = document.createElement("div");
    grid.className = "meta-grid";

    var dlStat = item.max_downloads > 0 ? item.downloads + " / " + item.max_downloads : String(item.downloads);
    var tiles = [
      [d.size, formatBytes(item.size)],
      [item.kind === "file" ? d.downloads : d.views, dlStat],
      [d.expires, formatExpiry(item.expires_at)],
    ];
    if (item.kind === "file") {
      tiles.splice(1, 0, [d.type, (item.mime_type || "application/octet-stream").split(";")[0]]);
    } else if (unlocked) {
      var lineCount = textContent ? textContent.split("\n").length : 0;
      tiles.splice(1, 0, [d.lines + " / " + d.chars, lineCount + " / " + textContent.length]);
    }

    tiles.forEach(function (pair) {
      var tile = document.createElement("div");
      tile.className = "meta-tile";
      var k = document.createElement("div");
      k.className = "meta-k";
      k.textContent = pair[0];
      var v = document.createElement("div");
      v.className = "meta-v";
      v.textContent = pair[1];
      tile.appendChild(k);
      tile.appendChild(v);
      grid.appendChild(tile);
    });
    root.appendChild(grid);

    // Locked state
    if (!unlocked) {
      var lock = document.createElement("div");
      lock.className = "lock-box";

      var lt = document.createElement("h3");
      lt.style.margin = "0 0 6px";
      lt.textContent = d.lockTitle;
      var ls = document.createElement("p");
      ls.className = "muted";
      ls.style.margin = "0 0 14px";
      ls.style.fontSize = "0.88rem";
      ls.textContent = d.lockSub;

      var form = document.createElement("form");
      form.onsubmit = async function (e) {
        e.preventDefault();
        var pw = pwInput.value;
        unlockBtn.disabled = true;
        try {
          var res = await fetch("/api/item/" + encodeURIComponent(item.id) + "/unlock", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ password: pw }),
          });
          var data = await res.json();
          if (!res.ok || !data.ok) {
            toast(res.status === 403 ? d.wrongPw : (data.message || d.errGeneric), "error");
          } else {
            unlocked = true;
            accessToken = data.access_token || "";
            if (item.kind === "text") {
              textContent = data.text_content || "";
              item.downloads = data.downloads || item.downloads;
              item.burned = Boolean(data.burned);
            }
            render();
          }
        } catch (err) {
          toast(d.errGeneric, "error");
        } finally {
          unlockBtn.disabled = false;
        }
      };

      var pwInput = document.createElement("input");
      pwInput.type = "password";
      pwInput.className = "input";
      pwInput.placeholder = d.lockPh;
      pwInput.required = true;
      pwInput.style.marginBottom = "12px";

      var unlockBtn = document.createElement("button");
      unlockBtn.type = "submit";
      unlockBtn.className = "btn btn-primary btn-block";
      unlockBtn.textContent = d.unlockBtn;

      form.appendChild(pwInput);
      form.appendChild(unlockBtn);
      lock.appendChild(lt);
      lock.appendChild(ls);
      lock.appendChild(form);
      root.appendChild(lock);
      return;
    }

    // Unlocked File View
    if (item.kind === "file") {
      if (item.preview_kind && showPreview) {
        var prev = document.createElement("div");
        prev.className = "preview-box";
        var src = withToken(item.preview_url);
        if (item.preview_kind === "image") {
          var img = document.createElement("img");
          img.src = src;
          img.alt = item.filename;
          prev.appendChild(img);
        } else if (item.preview_kind === "video") {
          var vid = document.createElement("video");
          vid.src = src;
          vid.controls = true;
          prev.appendChild(vid);
        } else if (item.preview_kind === "audio") {
          var aud = document.createElement("audio");
          aud.src = src;
          aud.controls = true;
          prev.appendChild(aud);
        }
        root.appendChild(prev);
      }

      var acts = document.createElement("div");
      acts.className = "btn-row";
      acts.style.marginTop = "4px";

      var dlBtn = document.createElement("a");
      dlBtn.className = "btn btn-primary btn-lg";
      dlBtn.href = withToken(item.direct_url);
      dlBtn.textContent = d.downloadBtn;
      acts.appendChild(dlBtn);

      if (item.preview_kind && !showPreview) {
        var pvBtn = document.createElement("button");
        pvBtn.type = "button";
        pvBtn.className = "btn btn-secondary";
        pvBtn.textContent = d.previewBtn;
        pvBtn.onclick = function () { showPreview = true; render(); };
        acts.appendChild(pvBtn);
      }

      var csBtn = document.createElement("button");
      csBtn.type = "button";
      csBtn.className = "btn btn-secondary";
      csBtn.textContent = d.copyShort;
      csBtn.onclick = function () { copyText(item.short_url); };
      acts.appendChild(csBtn);

      var cdBtn = document.createElement("button");
      cdBtn.type = "button";
      cdBtn.className = "btn btn-secondary";
      cdBtn.textContent = d.copyDirect;
      cdBtn.onclick = function () { copyText(withToken(item.direct_url)); };
      acts.appendChild(cdBtn);

      var qBtn = document.createElement("button");
      qBtn.type = "button";
      qBtn.className = "btn btn-ghost";
      qBtn.textContent = d.qrBtn;
      qBtn.onclick = function () { showQR(item.short_url); };
      acts.appendChild(qBtn);

      root.appendChild(acts);

      if (item.sha256) {
        var shaBox = document.createElement("div");
        shaBox.className = "meta-tile";
        var sk = document.createElement("div");
        sk.className = "meta-k";
        sk.textContent = d.checksum;
        var sv = document.createElement("div");
        sv.className = "meta-v";
        sv.style.fontFamily = "var(--font-mono)";
        sv.style.fontSize = "0.78rem";
        sv.style.cursor = "pointer";
        sv.dir = "ltr";
        sv.textContent = item.sha256;
        sv.onclick = function () { copyText(item.sha256); };
        shaBox.appendChild(sk);
        shaBox.appendChild(sv);
        root.appendChild(shaBox);
      }
      return;
    }

    // Unlocked Text View
    var tActs = document.createElement("div");
    tActs.className = "btn-row";
    tActs.style.marginTop = "0";

    var copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-primary";
    copyBtn.textContent = d.copyText;
    copyBtn.onclick = function () { copyText(textContent); };
    tActs.appendChild(copyBtn);

    var dlTxtBtn = document.createElement("button");
    dlTxtBtn.type = "button";
    dlTxtBtn.className = "btn btn-secondary";
    dlTxtBtn.textContent = d.downloadTxt;
    dlTxtBtn.onclick = function () {
      var blob = new Blob([textContent], { type: "text/plain;charset=utf-8" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = (item.title || item.id) + ".txt";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    };
    tActs.appendChild(dlTxtBtn);

    if (!item.burned) {
      var rawBtn = document.createElement("a");
      rawBtn.className = "btn btn-secondary";
      rawBtn.href = withToken(item.direct_url);
      rawBtn.target = "_blank";
      rawBtn.textContent = d.rawView;
      tActs.appendChild(rawBtn);
    }

    var monoBtn = document.createElement("button");
    monoBtn.type = "button";
    monoBtn.className = "btn btn-ghost btn-sm";
    monoBtn.textContent = d.monoToggle;
    monoBtn.onclick = function () { isMono = !isMono; render(); };
    tActs.appendChild(monoBtn);

    var wrapBtn = document.createElement("button");
    wrapBtn.type = "button";
    wrapBtn.className = "btn btn-ghost btn-sm";
    wrapBtn.textContent = d.wrapToggle;
    wrapBtn.onclick = function () { isNowrap = !isNowrap; render(); };
    tActs.appendChild(wrapBtn);

    var linkBtn = document.createElement("button");
    linkBtn.type = "button";
    linkBtn.className = "btn btn-ghost btn-sm";
    linkBtn.textContent = d.copyShort;
    linkBtn.onclick = function () { copyText(item.short_url); };
    tActs.appendChild(linkBtn);

    var qrBtn2 = document.createElement("button");
    qrBtn2.type = "button";
    qrBtn2.className = "btn btn-ghost btn-sm";
    qrBtn2.textContent = d.qrBtn;
    qrBtn2.onclick = function () { showQR(item.short_url); };
    tActs.appendChild(qrBtn2);

    root.appendChild(tActs);

    var pre = document.createElement("pre");
    pre.className = "text-viewer" + (isMono ? " mono" : "") + (isNowrap ? " nowrap" : "");
    pre.dir = "auto";
    pre.textContent = textContent;
    root.appendChild(pre);
  }

  $("lang-toggle").onclick = function () {
    lang = lang === "fa" ? "en" : "fa";
    localStorage.setItem("fastdrop_lang", lang);
    render();
  };

  $("theme-toggle").onclick = function () {
    theme = theme === "dark" ? "light" : "dark";
    localStorage.setItem("fastdrop_theme", theme);
    applyTheme();
  };

  $("qr-close").onclick = function () { $("qr-modal").style.display = "none"; };
  $("qr-modal").onclick = function (e) {
    if (e.target === $("qr-modal")) $("qr-modal").style.display = "none";
  };

  applyTheme();
  render();
})();
