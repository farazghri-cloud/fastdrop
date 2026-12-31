/* FastDrop Main Frontend Controller (100% Offline, Bilingual FA/EN) */
(function () {
  "use strict";

  var I18N = {
    fa: {
      heroTitle: "آپلود سریع فایل و انتقال متن با لینک کوتاه",
      heroSub: "پشتیبانی از تمامی فرمت‌ها • لینک مستقیم و کوتاه • بدون وابستگی اینترنت خارجی",
      tabFile: "آپلود فایل",
      tabText: "انتقال متن",
      dropTitle: "فایل‌ها را اینجا بکشید و رها کنید یا کلیک کنید",
      dropSub: "انتخاب تکی یا چندتایی • پشتیبانی از Ctrl+V برای چسباندن سریع فایل یا عکس",
      badgeFormats: "تمامی فرمت‌ها مجاز (*.*)",
      maxUnlimited: "حداکثر حجم: نامحدود",
      maxSize: "حداکثر حجم: ",
      btnUpload: "شروع آپلود و ساخت لینک کوتاه",
      btnUploading: "در حال آپلود...",
      btnClear: "پاک کردن لیست",
      btnAbort: "لغو آپلود",
      lblTextTitle: "عنوان (اختیاری)",
      phTextTitle: "مثلاً: یادداشت، کد یا کانفیگ...",
      lblTextBody: "متن جهت انتقال",
      phTextBody: "متن، لینک، کد یا هر نوشته دیگری را اینجا وارد کنید...",
      chars: "کاراکتر",
      btnSendText: "ساخت لینک کوتاه متن",
      btnMono: "فونت کد (Monospace)",
      btnClearText: "پاک کردن",
      lblPin: "رمز آپلود سرور (PIN)",
      phPin: "رمز آپلود را وارد کنید",
      optToggle: "تنظیمات اختیاری (زمان انقضا، رمز عبور، لینک دلخواه، یک‌بارمصرف)",
      lblExpire: "زمان نگهداری",
      lblMaxDl: "محدودیت دانلود / نمایش",
      lblPassword: "رمز عبور محافظت",
      phPassword: "اختیاری",
      lblSlug: "لینک کوتاه دلخواه",
      expireOpts: { "1h": "۱ ساعت", "6h": "۶ ساعت", "24h": "۲۴ ساعت", "7d": "۷ روز", "30d": "۳۰ روز", never: "دائمی (بدون انقضا)" },
      maxDlOpts: { "0": "نامحدود", "1": "۱ بار (یک‌بارمصرف)", "3": "۳ بار", "5": "۵ بار", "10": "۱۰ بار", "50": "۵۰ بار" },
      resultHeading: "لینک کوتاه شما آماده است!",
      btnNewUpload: "آپلود جدید",
      shortLink: "لینک کوتاه",
      directLink: "لینک مستقیم دانلود",
      rawLink: "لینک متن خام (Raw)",
      copy: "کپی",
      copied: "کپی شد!",
      open: "باز کردن",
      qr: "QR کد",
      del: "حذف",
      deleted: "آیتم با موفقیت حذف شد",
      historyHeading: "آپلودهای اخیر این مرورگر",
      clearHistory: "پاک کردن تاریخچه",
      cliHeading: "آپلود سریع از ترمینال (cURL)",
      cliSub: "بدون نیاز به مرورگر، مستقیماً از ترمینال فایل یا متن ارسال کنید:",
      qrTitle: "اسکن کد QR",
      uploadingPct: "در حال آپلود",
      done: "تکمیل شد",
      failed: "خطا",
      aborted: "آپلود لغو شد",
      errEmptyText: "لطفاً متنی برای انتقال وارد کنید",
      errTooLarge: "حجم فایل بیشتر از سقف مجاز سرور است",
      errGeneric: "خطا در ارتباط با سرور",
      statsFmt: function (files, texts, bytes) {
        return files + " فایل • " + texts + " متن • " + bytes;
      },
      textKind: "متن",
      fileKind: "فایل",
      pastedFile: "فایل از کلیپ‌بورد اضافه شد",
      pastedText: "متن به بخش انتقال متن اضافه شد",
      tabYt: "دانلود یوتیوب",
      lblYtUrl: "لینک ویدیوی یوتیوب",
      ytFetch: "بررسی ویدیو",
      ytFetching: "در حال بررسی...",
      lblYtQuality: "کیفیت ویدیو / صدا",
      lblYtSubMode: "گزینه زیرنویس",
      lblYtSubLang: "زبان زیرنویس",
      ytSubModes: {
        none: "بدون زیرنویس",
        embed: "چسباندن داخل ویدیو (Soft Sub)",
        separate: "ذخیره فایل زیرنویس جداگانه (.srt)",
        both: "هم داخل ویدیو و هم فایل .srt",
        sub_only: "فقط دانلود فایل زیرنویس (.srt)",
      },
      ytNoSubs: "زیرنویسی برای این ویدیو یافت نشد",
      ytSubAuto: "خودکار",
      ytSubManual: "اصلی",
      ytDownload: "دانلود و ساخت لینک کوتاه",
      ytCancel: "لغو دانلود",
      ytReset: "پاک کردن",
      ytMissing: "ابزار yt-dlp روی سرور نصب نیست. برای فعال‌سازی دانلود یوتیوب در ترمینال سرور اجرا کنید: sudo fastdrop update-ytdlp",
      ytErrUrl: "لطفاً یک لینک معتبر یوتیوب وارد کنید",
      ytStageStarting: "در حال آماده‌سازی دانلود...",
      ytStageDownloading: "در حال دانلود از یوتیوب...",
      ytStageMerging: "در حال ادغام صدا، تصویر و زیرنویس...",
      ytCanceled: "دانلود یوتیوب لغو شد",
      ytViews: "بازدید",
      ytBotErr: "یوتیوب روی IP این سرور درخواست کوکی ورود داده است. فایل cookies.txt را در کادر پایین همین صفحه انتخاب و ذخیره کنید.",
      ytCookieOn: "✅ کوکی یوتیوب متصل است",
      ytCookieOff: "⚠️ کوکی یوتیوب تنظیم نشده",
      ytCookieBtn: "تنظیم کوکی از همینجا",
      ytCookiePick: "انتخاب فایل cookies.txt",
      ytCookieSave: "ذخیره و فعال‌سازی کوکی",
      ytCookieDel: "حذف کوکی",
      ytCookieSaved: "کوکی یوتیوب با موفقیت ذخیره شد! در حال بررسی مجدد...",
      ytCookieDeleted: "کوکی یوتیوب حذف شد",
      ytAdminPwNew: "رمز مدیریت تنظیمات (بار اول: یک رمز دلخواه حداقل ۴ کاراکتری تعیین کنید)",
      ytAdminPwExist: "رمز مدیریت تنظیمات را وارد کنید",
      ytCookieHelp: "اگر یوتیوب روی IP سرور پیام «not a bot» داد، فقط یک‌بار فایل cookies.txt را اینجا انتخاب کنید (بدون نیاز به SSH و ترمینال!). این فایل به‌صورت امن در سرور ذخیره می‌شود و هرگز قابل مشاهده نیست.",
    },
    en: {
      heroTitle: "Fast File Uploader & Text Transfer with Short Links",
      heroSub: "Supports all file formats • Direct & short links • 100% offline & self-hosted",
      tabFile: "Upload File",
      tabText: "Transfer Text",
      dropTitle: "Drag & drop files here or click to browse",
      dropSub: "Single or multiple files • Press Ctrl+V to paste files or screenshots",
      badgeFormats: "All formats supported (*.*)",
      maxUnlimited: "Max size: Unlimited",
      maxSize: "Max size: ",
      btnUpload: "Upload & Create Short Link",
      btnUploading: "Uploading...",
      btnClear: "Clear List",
      btnAbort: "Cancel Upload",
      lblTextTitle: "Title (optional)",
      phTextTitle: "e.g., Notes, code snippet, or config...",
      lblTextBody: "Text Content",
      phTextBody: "Paste or type any text, code, or links here...",
      chars: "chars",
      btnSendText: "Create Short Text Link",
      btnMono: "Monospace Font",
      btnClearText: "Clear",
      lblPin: "Server Upload PIN",
      phPin: "Enter upload PIN",
      optToggle: "Optional Settings (Expiry, Password, Custom Link, Burn After Read)",
      lblExpire: "Expiration",
      lblMaxDl: "Download / View Limit",
      lblPassword: "Password Protection",
      phPassword: "Optional",
      lblSlug: "Custom Short Link",
      expireOpts: { "1h": "1 Hour", "6h": "6 Hours", "24h": "24 Hours", "7d": "7 Days", "30d": "30 Days", never: "Never (Permanent)" },
      maxDlOpts: { "0": "Unlimited", "1": "1 Time (Burn after read)", "3": "3 Times", "5": "5 Times", "10": "10 Times", "50": "50 Times" },
      resultHeading: "Your short link is ready!",
      btnNewUpload: "New Upload",
      shortLink: "Short Link",
      directLink: "Direct Download",
      rawLink: "Raw Text Link",
      copy: "Copy",
      copied: "Copied!",
      open: "Open",
      qr: "QR Code",
      del: "Delete",
      deleted: "Item deleted successfully",
      historyHeading: "Recent Uploads in This Browser",
      clearHistory: "Clear History",
      cliHeading: "Quick Terminal Upload (cURL)",
      cliSub: "Upload files or text directly from Linux/macOS/Windows terminal:",
      qrTitle: "Scan QR Code",
      uploadingPct: "Uploading",
      done: "Done",
      failed: "Error",
      aborted: "Upload canceled",
      errEmptyText: "Please enter some text first",
      errTooLarge: "File exceeds server size limit",
      errGeneric: "Server communication error",
      statsFmt: function (files, texts, bytes) {
        return files + " files • " + texts + " texts • " + bytes;
      },
      textKind: "Text",
      fileKind: "File",
      pastedFile: "File added from clipboard",
      pastedText: "Text pasted into Transfer Text tab",
      tabYt: "YouTube",
      lblYtUrl: "YouTube Video URL",
      ytFetch: "Fetch Video",
      ytFetching: "Checking...",
      lblYtQuality: "Video / Audio Quality",
      lblYtSubMode: "Subtitles",
      lblYtSubLang: "Subtitle Language",
      ytSubModes: {
        none: "No Subtitles",
        embed: "Embed Inside Video (Soft Sub)",
        separate: "Separate Subtitle File (.srt)",
        both: "Both Embedded + Separate .srt",
        sub_only: "Subtitles Only (.srt)",
      },
      ytNoSubs: "No subtitles available for this video",
      ytSubAuto: "Auto",
      ytSubManual: "Manual",
      ytDownload: "Download & Create Short Link",
      ytCancel: "Cancel Download",
      ytReset: "Reset",
      ytMissing: "yt-dlp is not installed on this server. Run on server: sudo fastdrop update-ytdlp",
      ytErrUrl: "Please enter a valid YouTube URL",
      ytStageStarting: "Preparing download...",
      ytStageDownloading: "Downloading from YouTube...",
      ytStageMerging: "Merging video, audio & subtitles...",
      ytCanceled: "YouTube download canceled",
      ytViews: "views",
      ytBotErr: "YouTube requested login cookies on this server IP. Select and save cookies.txt right below in this page.",
      ytCookieOn: "✅ YouTube cookies connected",
      ytCookieOff: "⚠️ YouTube cookies not set",
      ytCookieBtn: "Configure Cookies Here",
      ytCookiePick: "Choose cookies.txt File",
      ytCookieSave: "Save & Activate Cookies",
      ytCookieDel: "Remove Cookies",
      ytCookieSaved: "YouTube cookies saved! Retrying...",
      ytCookieDeleted: "YouTube cookies removed",
      ytAdminPwNew: "Admin password (first time: choose any password, min 4 chars)",
      ytAdminPwExist: "Enter your admin password",
      ytCookieHelp: "If YouTube shows a bot check on your server IP, upload cookies.txt right here once (no SSH/terminal required). It is stored privately on the server and never exposed.",
    },
  };

  var state = {
    lang: localStorage.getItem("fastdrop_lang") || "fa",
    theme: localStorage.getItem("fastdrop_theme") || "dark",
    info: { max_upload_mb: 2048, allow_permanent: true, require_pin: false, site_title: "FastDrop" },
    files: [],
    uploading: false,
    activeXhr: null,
    results: [],
    history: [],
    ytVideo: null,
    ytJobId: null,
    ytPollTimer: null,
  };

  try {
    state.history = JSON.parse(localStorage.getItem("fastdrop_history") || "[]");
    if (!Array.isArray(state.history)) state.history = [];
  } catch (e) {
    state.history = [];
  }

  function $(id) {
    return document.getElementById(id);
  }

  function t() {
    return I18N[state.lang] || I18N.fa;
  }

  function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "0 B";
    var units = ["B", "KB", "MB", "GB", "TB"];
    var idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
    var val = bytes / Math.pow(1024, idx);
    return (val >= 100 || idx === 0 ? val.toFixed(0) : val.toFixed(val >= 10 ? 1 : 2)) + " " + units[idx];
  }

  function formatEta(sec) {
    if (!isFinite(sec) || sec <= 0) return "";
    if (sec < 60) return Math.ceil(sec) + "s";
    var m = Math.floor(sec / 60);
    var s = Math.ceil(sec % 60);
    return m + "m " + s + "s";
  }

  function toast(msg, kind) {
    var el = document.createElement("div");
    el.className = "toast " + (kind || "");
    el.textContent = msg;
    $("toast-stack").appendChild(el);
    setTimeout(function () {
      el.remove();
    }, 3200);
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
    } catch (e) {
      toast(t().errGeneric, "error");
    }
    ta.remove();
  }

  function applyTheme() {
    if (state.theme === "light") {
      document.documentElement.setAttribute("data-theme", "light");
      $("theme-icon-sun").style.display = "none";
      $("theme-icon-moon").style.display = "block";
    } else {
      document.documentElement.removeAttribute("data-theme");
      $("theme-icon-sun").style.display = "block";
      $("theme-icon-moon").style.display = "none";
    }
  }

  function applyLang() {
    var d = t();
    document.documentElement.lang = state.lang;
    document.documentElement.dir = state.lang === "fa" ? "rtl" : "ltr";
    $("lang-toggle").textContent = state.lang === "fa" ? "EN" : "فا";

    $("hero-title").textContent = d.heroTitle;
    $("hero-sub").textContent = d.heroSub;
    $("tab-file-label").textContent = d.tabFile;
    $("tab-text-label").textContent = d.tabText;
    $("tab-yt-label").textContent = d.tabYt;
    $("lbl-yt-url").textContent = d.lblYtUrl;
    $("btn-yt-fetch").textContent = d.ytFetch;
    $("lbl-yt-quality").textContent = d.lblYtQuality;
    $("lbl-yt-sub-mode").textContent = d.lblYtSubMode;
    $("lbl-yt-sub-lang").textContent = d.lblYtSubLang;
    $("btn-yt-download").textContent = d.ytDownload;
    $("btn-yt-cancel").textContent = d.ytCancel;
    $("btn-yt-reset").textContent = d.ytReset;
    $("yt-missing-notice").textContent = d.ytMissing;
    $("btn-yt-cookie-toggle").textContent = d.ytCookieBtn;
    $("btn-yt-cookie-pick").textContent = d.ytCookiePick;
    $("btn-yt-cookie-save").textContent = d.ytCookieSave;
    $("btn-yt-cookie-del").textContent = d.ytCookieDel;
    $("yt-cookie-help").textContent = d.ytCookieHelp;
    updateYouTubeCookieUI();
    Array.from($("yt-sub-mode").options).forEach(function (opt) {
      if (d.ytSubModes[opt.value]) opt.textContent = d.ytSubModes[opt.value];
    });
    if (state.ytVideo) renderYouTubePreview();
    $("drop-title").textContent = d.dropTitle;
    $("drop-sub").textContent = d.dropSub;
    $("badge-formats").textContent = d.badgeFormats;
    updateMaxSizeBadge();
    $("btn-upload-files").textContent = state.uploading ? d.btnUploading : d.btnUpload;
    $("btn-clear-files").textContent = d.btnClear;
    $("btn-abort-upload").textContent = d.btnAbort;
    $("lbl-text-title").textContent = d.lblTextTitle;
    $("text-title").placeholder = d.phTextTitle;
    $("lbl-text-body").textContent = d.lblTextBody;
    $("text-body").placeholder = d.phTextBody;
    updateTextCounter();
    $("btn-send-text").textContent = d.btnSendText;
    $("btn-toggle-mono").textContent = d.btnMono;
    $("btn-clear-text").textContent = d.btnClearText;
    $("lbl-pin").textContent = d.lblPin;
    $("opt-pin").placeholder = d.phPin;
    $("options-toggle-label").textContent = d.optToggle;
    $("lbl-expire").textContent = d.lblExpire;
    $("lbl-maxdl").textContent = d.lblMaxDl;
    $("lbl-password").textContent = d.lblPassword;
    $("opt-password").placeholder = d.phPassword;
    $("lbl-slug").textContent = d.lblSlug;
    $("result-heading").textContent = d.resultHeading;
    $("btn-new-upload").textContent = d.btnNewUpload;
    $("history-heading").textContent = d.historyHeading;
    $("btn-clear-history").textContent = d.clearHistory;
    $("cli-heading").textContent = d.cliHeading;
    $("cli-sub").textContent = d.cliSub;
    $("qr-modal-title").textContent = d.qrTitle;

    var expSel = $("opt-expire");
    Array.from(expSel.options).forEach(function (opt) {
      if (d.expireOpts[opt.value]) opt.textContent = d.expireOpts[opt.value];
    });
    var dlSel = $("opt-maxdl");
    Array.from(dlSel.options).forEach(function (opt) {
      if (d.maxDlOpts[opt.value]) opt.textContent = d.maxDlOpts[opt.value];
    });

    updateStatsUI();
    renderResults();
    renderHistory();
  }

  function updateMaxSizeBadge() {
    var mb = state.info.max_upload_mb;
    $("badge-maxsize").textContent =
      !mb || mb <= 0 ? t().maxUnlimited : t().maxSize + formatBytes(mb * 1024 * 1024);
  }

  function updateStatsUI() {
    var s = state.info && state.info.stats;
    if (!s) return;
    $("stats-text").textContent = t().statsFmt(s.total_files || 0, s.total_texts || 0, formatBytes(s.total_bytes || 0));
    $("stats-pill").style.display = "inline-flex";
  }

  function updateTextCounter() {
    var txt = $("text-body").value || "";
    var bytes = new Blob([txt]).size;
    $("text-counter").textContent = txt.length.toLocaleString() + " " + t().chars + " (" + formatBytes(bytes) + ")";
  }

  function updateCliExamples() {
    var origin = (state.info && state.info.base_url) || window.location.origin;
    $("cli-examples").textContent =
      "# Upload any file:\n" +
      "curl -T myfile.zip " + origin + "/\n" +
      "# Or multipart form:\n" +
      'curl -F "file=@myfile.zip" ' + origin + "/api/upload\n" +
      "# Transfer text:\n" +
      'echo "Hello World" | curl -F "text=<-" ' + origin + "/api/text";
  }

  function switchTab(tab) {
    var isFile = tab === "file";
    var isText = tab === "text";
    var isYt = tab === "youtube";
    $("tab-file").classList.toggle("active", isFile);
    $("tab-text").classList.toggle("active", isText);
    $("tab-youtube").classList.toggle("active", isYt);
    $("tab-file").setAttribute("aria-selected", String(isFile));
    $("tab-text").setAttribute("aria-selected", String(isText));
    $("tab-youtube").setAttribute("aria-selected", String(isYt));
    $("panel-file").style.display = isFile ? "block" : "none";
    $("panel-text").style.display = isText ? "block" : "none";
    $("panel-youtube").style.display = isYt ? "block" : "none";
  }

  function formatDuration(sec) {
    if (!sec || sec <= 0) return "";
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = Math.floor(sec % 60);
    var pad = function (n) { return n < 10 ? "0" + n : String(n); };
    return h > 0 ? h + ":" + pad(m) + ":" + pad(s) : m + ":" + pad(s);
  }

  function syncSubtitleControls() {
    var modeSel = $("yt-sub-mode");
    var qVal = $("yt-quality").value || "best";
    var isAudio = qVal === "audio_mp3" || qVal === "audio_m4a";
    var hasSubs = state.ytVideo && state.ytVideo.subtitles && state.ytVideo.subtitles.length > 0;
    var hasFfmpeg = state.ytVideo ? Boolean(state.ytVideo.has_ffmpeg) : Boolean(state.info.ffmpeg_available);

    Array.from(modeSel.options).forEach(function (opt) {
      if (opt.value === "none") {
        opt.disabled = false;
      } else if (!hasSubs) {
        opt.disabled = true;
      } else if ((opt.value === "embed" || opt.value === "both") && (isAudio || !hasFfmpeg)) {
        opt.disabled = true;
      } else {
        opt.disabled = false;
      }
    });

    if (modeSel.selectedOptions[0] && modeSel.selectedOptions[0].disabled) {
      modeSel.value = "none";
    }
    $("yt-sub-lang-group").style.display = hasSubs && modeSel.value !== "none" ? "flex" : "none";
  }

  function renderYouTubePreview() {
    var v = state.ytVideo;
    if (!v) {
      $("yt-preview").style.display = "none";
      return;
    }
    var d = t();
    $("yt-preview").style.display = "flex";
    $("yt-title").textContent = v.title || "YouTube Video";

    var thumb = $("yt-thumb");
    if (v.thumbnail) {
      thumb.style.display = "block";
      thumb.onerror = function () { thumb.style.display = "none"; };
      thumb.src = v.thumbnail;
    } else {
      thumb.style.display = "none";
    }

    var badges = $("yt-badges");
    badges.innerHTML = "";
    if (v.uploader) {
      var b1 = document.createElement("span");
      b1.className = "pill";
      b1.textContent = v.uploader;
      badges.appendChild(b1);
    }
    if (v.duration) {
      var b2 = document.createElement("span");
      b2.className = "pill";
      b2.dir = "ltr";
      b2.textContent = formatDuration(v.duration);
      badges.appendChild(b2);
    }
    if (v.view_count) {
      var b3 = document.createElement("span");
      b3.className = "pill";
      b3.textContent = Number(v.view_count).toLocaleString() + " " + d.ytViews;
      badges.appendChild(b3);
    }

    // Populate quality options
    var qSel = $("yt-quality");
    var prevQ = qSel.value;
    qSel.innerHTML = "";
    (v.qualities || []).forEach(function (q) {
      var opt = document.createElement("option");
      opt.value = q.id;
      var label = state.lang === "fa" ? q.label_fa : q.label_en;
      if (q.est_size && q.est_size > 0) {
        label += " (~" + formatBytes(q.est_size) + ")";
      }
      opt.textContent = label;
      qSel.appendChild(opt);
    });
    if (prevQ && Array.from(qSel.options).some(function (o) { return o.value === prevQ; })) {
      qSel.value = prevQ;
    }

    // Populate subtitle languages
    var langSel = $("yt-sub-lang");
    var prevLang = langSel.value;
    langSel.innerHTML = "";
    var subs = v.subtitles || [];
    if (!subs.length) {
      var noneOpt = document.createElement("option");
      noneOpt.value = "";
      noneOpt.textContent = d.ytNoSubs;
      langSel.appendChild(noneOpt);
    } else {
      subs.forEach(function (s) {
        var opt = document.createElement("option");
        opt.value = s.lang;
        var tag = s.auto ? d.ytSubAuto : d.ytSubManual;
        opt.textContent = s.name + " [" + tag + "]";
        langSel.appendChild(opt);
      });
      if (prevLang && Array.from(langSel.options).some(function (o) { return o.value === prevLang; })) {
        langSel.value = prevLang;
      }
    }

    syncSubtitleControls();
  }

  function updateYouTubeCookieUI() {
    var d = t();
    var hasC = Boolean(state.info && state.info.youtube_has_cookies);
    var hasAdm = Boolean(state.info && state.info.youtube_admin_configured);
    var badge = $("yt-cookie-status");
    badge.textContent = hasC ? d.ytCookieOn : d.ytCookieOff;
    badge.className = "pill " + (hasC ? "pill-success" : "pill-warn");
    $("lbl-yt-admin-pw").textContent = hasAdm ? d.ytAdminPwExist : d.ytAdminPwNew;
    $("btn-yt-cookie-del").style.display = hasC ? "inline-flex" : "none";
  }

  async function saveYouTubeCookies() {
    var cookiesText = ($("yt-cookie-text").value || "").trim();
    var adminPw = ($("yt-admin-pw").value || "").trim();
    var btn = $("btn-yt-cookie-save");
    btn.disabled = true;
    try {
      var res = await fetch("/api/youtube/cookies", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cookies_text: cookiesText, admin_password: adminPw }),
      });
      var data = await res.json();
      if (!res.ok || !data.ok) {
        toast(data.message || t().errGeneric, "error");
        return;
      }
      state.info.youtube_has_cookies = true;
      state.info.youtube_admin_configured = true;
      updateYouTubeCookieUI();
      $("yt-cookie-text").value = "";
      $("yt-cookie-filename").textContent = "";
      $("yt-cookie-panel").style.display = "none";
      toast(t().ytCookieSaved, "success");
      if (($("yt-url").value || "").trim()) {
        fetchYouTubeInfo();
      }
    } catch (e) {
      toast(t().errGeneric, "error");
    } finally {
      btn.disabled = false;
    }
  }

  async function deleteYouTubeCookies() {
    var adminPw = ($("yt-admin-pw").value || "").trim();
    try {
      var res = await fetch("/api/youtube/cookies", {
        method: "DELETE",
        headers: { "X-Admin-Password": adminPw },
      });
      var data = await res.json();
      if (!res.ok || !data.ok) {
        toast(data.message || t().errGeneric, "error");
        return;
      }
      state.info.youtube_has_cookies = Boolean(data.youtube_has_cookies);
      updateYouTubeCookieUI();
      toast(t().ytCookieDeleted, "success");
    } catch (e) {
      toast(t().errGeneric, "error");
    }
  }

  async function fetchYouTubeInfo() {
    var url = ($("yt-url").value || "").trim();
    if (!url) {
      toast(t().ytErrUrl, "error");
      return;
    }
    var btn = $("btn-yt-fetch");
    btn.disabled = true;
    btn.textContent = t().ytFetching;
    try {
      var res = await fetch("/api/youtube/info", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url }),
      });
      var data = await res.json();
      if (!res.ok || !data.ok) {
        var msg = data.message || t().errGeneric;
        if (msg.indexOf("confirm you're not a bot") !== -1 || msg.indexOf("confirm you\u2019re not a bot") !== -1) {
          msg = t().ytBotErr;
          $("yt-cookie-panel").style.display = "flex";
        }
        toast(msg, "error");
        return;
      }
      state.ytVideo = data;
      renderYouTubePreview();
    } catch (e) {
      toast(t().errGeneric, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = t().ytFetch;
    }
  }

  function stopYouTubePoll() {
    if (state.ytPollTimer) {
      clearInterval(state.ytPollTimer);
      state.ytPollTimer = null;
    }
  }

  async function startYouTubeDownload() {
    var url = (state.ytVideo && state.ytVideo.webpage_url) || ($("yt-url").value || "").trim();
    if (!url) {
      toast(t().ytErrUrl, "error");
      return;
    }

    $("btn-yt-download").disabled = true;
    $("btn-yt-fetch").disabled = true;
    $("yt-progress").style.display = "flex";
    $("yt-progress-fill").style.width = "2%";
    $("yt-progress-stage").textContent = t().ytStageStarting;
    $("yt-progress-meta").textContent = "0%";

    try {
      var headers = { "Content-Type": "application/json" };
      var pin = $("opt-pin").value;
      if (pin) headers["X-Upload-Pin"] = pin;

      var subMode = $("yt-sub-mode").value || "none";
      var subLang = subMode === "none" ? "" : ($("yt-sub-lang").value || "");

      var res = await fetch("/api/youtube/download", {
        method: "POST",
        headers: headers,
        body: JSON.stringify({
          url: url,
          quality: $("yt-quality").value || "best",
          subtitle_mode: subMode,
          subtitle_lang: subLang,
          expires: $("opt-expire").value,
          max_downloads: parseInt($("opt-maxdl").value || "0", 10),
          password: $("opt-password").value || "",
          custom_slug: ($("opt-slug").value || "").trim(),
        }),
      });
      var data = await res.json();
      if (!res.ok || !data.ok) {
        toast(data.message || t().errGeneric, "error");
        $("yt-progress").style.display = "none";
        $("btn-yt-download").disabled = false;
        $("btn-yt-fetch").disabled = false;
        return;
      }

      state.ytJobId = data.job_id;
      stopYouTubePoll();
      state.ytPollTimer = setInterval(pollYouTubeJob, 900);
      pollYouTubeJob();
    } catch (e) {
      toast(t().errGeneric, "error");
      $("yt-progress").style.display = "none";
      $("btn-yt-download").disabled = false;
      $("btn-yt-fetch").disabled = false;
    }
  }

  async function pollYouTubeJob() {
    if (!state.ytJobId) return;
    try {
      var res = await fetch("/api/youtube/job/" + encodeURIComponent(state.ytJobId));
      var job = await res.json();
      if (!res.ok || !job.ok) return;

      var d = t();
      var pct = Math.max(0, Math.min(100, Number(job.percent || 0)));
      $("yt-progress-fill").style.width = pct + "%";

      if (job.stage === "merging") {
        $("yt-progress-stage").textContent = d.ytStageMerging;
      } else if (job.stage === "downloading") {
        $("yt-progress-stage").textContent = d.ytStageDownloading;
      } else {
        $("yt-progress-stage").textContent = d.ytStageStarting;
      }

      var meta = [Math.round(pct) + "%"];
      if (job.total_str) meta.push(job.total_str);
      if (job.speed) meta.push(job.speed);
      if (job.eta) meta.push("ETA " + job.eta);
      $("yt-progress-meta").textContent = meta.join(" • ");

      if (job.status === "done") {
        stopYouTubePoll();
        state.ytJobId = null;
        $("yt-progress").style.display = "none";
        $("btn-yt-download").disabled = false;
        $("btn-yt-fetch").disabled = false;
        if (job.items && job.items.length) {
          state.results = job.items;
          job.items.forEach(saveToHistory);
          $("opt-slug").value = "";
          renderResults();
          fetchInfo();
        }
      } else if (job.status === "error" || job.status === "canceled") {
        stopYouTubePoll();
        state.ytJobId = null;
        $("yt-progress").style.display = "none";
        $("btn-yt-download").disabled = false;
        $("btn-yt-fetch").disabled = false;
        toast(job.status === "canceled" ? d.ytCanceled : (job.error || d.errGeneric), "error");
      }
    } catch (e) {}
  }

  async function cancelYouTubeJob() {
    if (!state.ytJobId) return;
    try {
      await fetch("/api/youtube/job/" + encodeURIComponent(state.ytJobId), { method: "DELETE" });
    } catch (e) {}
  }

  function showQR(url) {
    if (!window.FastDropQR) return;
    try {
      $("qr-container").innerHTML = window.FastDropQR.renderSVG(url, 220);
      $("qr-url-label").textContent = url;
      $("qr-modal").style.display = "grid";
    } catch (e) {
      toast(t().errGeneric, "error");
    }
  }

  function closeQR() {
    $("qr-modal").style.display = "none";
  }

  function addFiles(fileList) {
    if (!fileList || !fileList.length) return;
    var maxBytes = (state.info.max_upload_mb || 0) * 1024 * 1024;
    for (var i = 0; i < fileList.length; i++) {
      var f = fileList[i];
      if (maxBytes > 0 && f.size > maxBytes) {
        toast(t().errTooLarge + ": " + f.name, "error");
        continue;
      }
      state.files.push({ file: f, status: "pending", progress: 0, speed: "" });
    }
    renderQueue();
  }

  function renderQueue() {
    var list = $("queue-list");
    var actions = $("file-actions");
    if (!state.files.length) {
      list.style.display = "none";
      actions.style.display = "none";
      list.innerHTML = "";
      return;
    }
    list.style.display = "flex";
    actions.style.display = "flex";
    list.innerHTML = "";

    state.files.forEach(function (entry, idx) {
      var row = document.createElement("div");
      row.className = "queue-item";

      var top = document.createElement("div");
      top.className = "queue-item-top";

      var nameEl = document.createElement("div");
      nameEl.className = "queue-name";
      nameEl.textContent = entry.file.name;

      var metaEl = document.createElement("div");
      metaEl.className = "queue-meta";
      var metaParts = [formatBytes(entry.file.size)];
      if (entry.status === "uploading") {
        metaParts.push(Math.round(entry.progress) + "%");
        if (entry.speed) metaParts.push(entry.speed);
      } else if (entry.status === "done") {
        metaParts.push(t().done);
      } else if (entry.status === "error") {
        metaParts.push(entry.errorMsg || t().failed);
      }
      metaEl.textContent = metaParts.join(" • ");

      top.appendChild(nameEl);
      top.appendChild(metaEl);

      if (!state.uploading && entry.status === "pending") {
        var rm = document.createElement("button");
        rm.type = "button";
        rm.className = "icon-btn";
        rm.style.height = "28px";
        rm.style.minWidth = "28px";
        rm.textContent = "×";
        rm.onclick = function () {
          state.files.splice(idx, 1);
          renderQueue();
        };
        top.appendChild(rm);
      }

      row.appendChild(top);

      if (entry.status === "uploading" || entry.status === "done") {
        var track = document.createElement("div");
        track.className = "progress-track";
        var fill = document.createElement("div");
        fill.className = "progress-fill";
        fill.style.width = entry.progress + "%";
        track.appendChild(fill);
        row.appendChild(track);
      }

      list.appendChild(row);
    });
  }

  function uploadSingleFile(entry, useSlug) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      state.activeXhr = xhr;
      var startTime = Date.now();
      entry.status = "uploading";
      entry.progress = 0;

      xhr.open("POST", "/api/upload-raw", true);
      xhr.setRequestHeader("X-File-Name", encodeURIComponent(entry.file.name));
      xhr.setRequestHeader("X-File-Type", entry.file.type || "application/octet-stream");
      xhr.setRequestHeader("X-Expires", $("opt-expire").value);
      xhr.setRequestHeader("X-Max-Downloads", $("opt-maxdl").value);
      var pw = $("opt-password").value;
      if (pw) xhr.setRequestHeader("X-Password", encodeURIComponent(pw));
      if (useSlug) xhr.setRequestHeader("X-Custom-Slug", encodeURIComponent(useSlug));
      var pin = $("opt-pin").value;
      if (pin) xhr.setRequestHeader("X-Upload-Pin", pin);

      xhr.upload.onprogress = function (e) {
        if (!e.lengthComputable) return;
        entry.progress = (e.loaded / e.total) * 100;
        var elapsed = (Date.now() - startTime) / 1000;
        if (elapsed > 0.2) {
          var bps = e.loaded / elapsed;
          var eta = bps > 0 ? (e.total - e.loaded) / bps : 0;
          entry.speed = formatBytes(bps) + "/s" + (eta > 1 ? " (" + formatEta(eta) + ")" : "");
        }
        renderQueue();
      };

      xhr.onload = function () {
        state.activeXhr = null;
        var data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch (e) {}
        if (xhr.status >= 200 && xhr.status < 300 && data.ok) {
          entry.status = "done";
          entry.progress = 100;
          renderQueue();
          resolve(data);
        } else {
          entry.status = "error";
          entry.errorMsg = data.message || t().failed;
          renderQueue();
          reject(new Error(data.message || t().errGeneric));
        }
      };

      xhr.onerror = function () {
        state.activeXhr = null;
        entry.status = "error";
        entry.errorMsg = t().errGeneric;
        renderQueue();
        reject(new Error(t().errGeneric));
      };

      xhr.onabort = function () {
        state.activeXhr = null;
        entry.status = "error";
        entry.errorMsg = t().aborted;
        renderQueue();
        reject(new Error(t().aborted));
      };

      xhr.send(entry.file);
    });
  }

  async function startFileUpload() {
    if (state.uploading || !state.files.length) return;
    state.uploading = true;
    $("btn-upload-files").disabled = true;
    $("btn-upload-files").textContent = t().btnUploading;
    $("btn-clear-files").style.display = "none";
    $("btn-abort-upload").style.display = "inline-flex";

    var slug = state.files.length === 1 ? ($("opt-slug").value || "").trim() : "";
    var uploadedNow = [];

    for (var i = 0; i < state.files.length; i++) {
      var entry = state.files[i];
      if (entry.status === "done") continue;
      try {
        var res = await uploadSingleFile(entry, i === 0 ? slug : "");
        uploadedNow.push(res);
        saveToHistory(res);
      } catch (err) {
        toast(err.message || t().errGeneric, "error");
        if (err.message === t().aborted) break;
      }
    }

    state.uploading = false;
    $("btn-upload-files").disabled = false;
    $("btn-upload-files").textContent = t().btnUpload;
    $("btn-clear-files").style.display = "inline-flex";
    $("btn-abort-upload").style.display = "none";

    if (uploadedNow.length) {
      state.results = uploadedNow;
      state.files = [];
      $("file-input").value = "";
      $("opt-slug").value = "";
      renderQueue();
      renderResults();
      fetchInfo();
    }
  }

  async function submitText() {
    var text = $("text-body").value;
    if (!text || !text.trim()) {
      toast(t().errEmptyText, "error");
      return;
    }

    var btn = $("btn-send-text");
    btn.disabled = true;

    try {
      var headers = { "Content-Type": "application/json" };
      var pin = $("opt-pin").value;
      if (pin) headers["X-Upload-Pin"] = pin;

      var res = await fetch("/api/text", {
        method: "POST",
        headers: headers,
        body: JSON.stringify({
          title: $("text-title").value || "",
          text: text,
          expires: $("opt-expire").value,
          max_downloads: parseInt($("opt-maxdl").value || "0", 10),
          password: $("opt-password").value || "",
          custom_slug: ($("opt-slug").value || "").trim(),
        }),
      });
      var data = await res.json();
      if (!res.ok || !data.ok) {
        toast(data.message || t().errGeneric, "error");
      } else {
        state.results = [data];
        saveToHistory(data);
        $("text-title").value = "";
        $("text-body").value = "";
        $("opt-slug").value = "";
        updateTextCounter();
        renderResults();
        fetchInfo();
      }
    } catch (e) {
      toast(t().errGeneric, "error");
    } finally {
      btn.disabled = false;
    }
  }

  function saveToHistory(item) {
    state.history = state.history.filter(function (x) { return x.id !== item.id; });
    state.history.unshift({
      id: item.id,
      kind: item.kind,
      label: item.kind === "file" ? item.filename : (item.title || item.id),
      size: item.size,
      short_url: item.short_url,
      direct_url: item.direct_url,
      delete_token: item.delete_token || "",
      created_at: item.created_at || Math.floor(Date.now() / 1000),
    });
    if (state.history.length > 20) state.history.length = 20;
    try {
      localStorage.setItem("fastdrop_history", JSON.stringify(state.history));
    } catch (e) {}
    renderHistory();
  }

  async function deleteRemoteItem(id, token) {
    if (!token) return;
    try {
      var res = await fetch("/api/item/" + encodeURIComponent(id), {
        method: "DELETE",
        headers: { "X-Delete-Token": token },
      });
      if (res.ok || res.status === 404) {
        toast(t().deleted, "success");
        state.results = state.results.filter(function (x) { return x.id !== id; });
        state.history = state.history.filter(function (x) { return x.id !== id; });
        try { localStorage.setItem("fastdrop_history", JSON.stringify(state.history)); } catch (e) {}
        renderResults();
        renderHistory();
        fetchInfo();
      } else {
        toast(t().errGeneric, "error");
      }
    } catch (e) {
      toast(t().errGeneric, "error");
    }
  }

  function makeLinkRow(label, url) {
    var wrap = document.createElement("div");
    var lbl = document.createElement("div");
    lbl.className = "field-label";
    lbl.style.marginBottom = "4px";
    lbl.textContent = label;

    var box = document.createElement("div");
    box.className = "link-box";

    var inp = document.createElement("input");
    inp.type = "text";
    inp.readOnly = true;
    inp.dir = "ltr";
    inp.value = url;
    inp.onclick = function () { inp.select(); };

    var btnCopy = document.createElement("button");
    btnCopy.type = "button";
    btnCopy.className = "btn btn-primary btn-sm";
    btnCopy.textContent = t().copy;
    btnCopy.onclick = function () { copyText(url); };

    box.appendChild(inp);
    box.appendChild(btnCopy);
    wrap.appendChild(lbl);
    wrap.appendChild(box);
    return wrap;
  }

  function renderResults() {
    var card = $("result-card");
    var list = $("result-list");
    if (!state.results.length) {
      card.style.display = "none";
      return;
    }
    card.style.display = "block";
    list.innerHTML = "";

    state.results.forEach(function (item) {
      var box = document.createElement("div");
      box.className = "result-entry";

      var titleRow = document.createElement("div");
      titleRow.style.display = "flex";
      titleRow.style.justifyContent = "space-between";
      titleRow.style.alignItems = "center";
      titleRow.style.gap = "8px";
      titleRow.style.marginBottom = "10px";

      var name = document.createElement("strong");
      name.textContent = item.kind === "file" ? item.filename : (item.title || t().textKind + " #" + item.id);
      var size = document.createElement("span");
      size.className = "pill";
      size.textContent = formatBytes(item.size);
      titleRow.appendChild(name);
      titleRow.appendChild(size);
      box.appendChild(titleRow);

      box.appendChild(makeLinkRow(t().shortLink, item.short_url));
      box.appendChild(makeLinkRow(item.kind === "file" ? t().directLink : t().rawLink, item.direct_url));

      var actions = document.createElement("div");
      actions.className = "btn-row";
      actions.style.marginTop = "8px";

      var openBtn = document.createElement("a");
      openBtn.className = "btn btn-secondary btn-sm";
      openBtn.href = item.short_url;
      openBtn.target = "_blank";
      openBtn.rel = "noopener";
      openBtn.textContent = t().open;
      actions.appendChild(openBtn);

      var qrBtn = document.createElement("button");
      qrBtn.type = "button";
      qrBtn.className = "btn btn-secondary btn-sm";
      qrBtn.textContent = t().qr;
      qrBtn.onclick = function () { showQR(item.short_url); };
      actions.appendChild(qrBtn);

      if (item.delete_token) {
        var delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-danger btn-sm";
        delBtn.textContent = t().del;
        delBtn.onclick = function () { deleteRemoteItem(item.id, item.delete_token); };
        actions.appendChild(delBtn);
      }

      box.appendChild(actions);
      list.appendChild(box);
    });

    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function renderHistory() {
    var card = $("history-card");
    var list = $("history-list");
    if (!state.history.length) {
      card.style.display = "none";
      return;
    }
    card.style.display = "block";
    list.innerHTML = "";

    state.history.forEach(function (item) {
      var row = document.createElement("div");
      row.className = "history-item";

      var info = document.createElement("div");
      info.className = "history-info";

      var title = document.createElement("div");
      title.className = "history-title";
      title.textContent = (item.kind === "text" ? "📝 " : "📄 ") + item.label;

      var sub = document.createElement("div");
      sub.className = "history-sub";
      sub.dir = "ltr";
      sub.textContent = item.short_url + " • " + formatBytes(item.size);

      info.appendChild(title);
      info.appendChild(sub);

      var acts = document.createElement("div");
      acts.className = "history-actions";

      var cBtn = document.createElement("button");
      cBtn.type = "button";
      cBtn.className = "btn btn-secondary btn-sm";
      cBtn.textContent = t().copy;
      cBtn.onclick = function () { copyText(item.short_url); };
      acts.appendChild(cBtn);

      var oBtn = document.createElement("a");
      oBtn.className = "btn btn-ghost btn-sm";
      oBtn.href = item.short_url;
      oBtn.target = "_blank";
      oBtn.textContent = t().open;
      acts.appendChild(oBtn);

      var qBtn = document.createElement("button");
      qBtn.type = "button";
      qBtn.className = "btn btn-ghost btn-sm";
      qBtn.textContent = "QR";
      qBtn.onclick = function () { showQR(item.short_url); };
      acts.appendChild(qBtn);

      if (item.delete_token) {
        var dBtn = document.createElement("button");
        dBtn.type = "button";
        dBtn.className = "btn btn-danger btn-sm";
        dBtn.textContent = t().del;
        dBtn.onclick = function () { deleteRemoteItem(item.id, item.delete_token); };
        acts.appendChild(dBtn);
      }

      row.appendChild(info);
      row.appendChild(acts);
      list.appendChild(row);
    });
  }

  async function fetchInfo() {
    try {
      var res = await fetch("/api/info");
      if (!res.ok) return;
      var data = await res.json();
      state.info = data;
      if (data.site_title) {
        document.title = data.site_title;
        $("site-title").textContent = data.site_title;
      }
      if (!localStorage.getItem("fastdrop_lang") && data.default_lang) {
        state.lang = data.default_lang;
        applyLang();
      }
      if (!data.allow_permanent) {
        var neverOpt = $("opt-expire-never");
        if (neverOpt) neverOpt.remove();
      }
      $("pin-section").style.display = data.require_pin ? "block" : "none";
      $("yt-missing-notice").style.display = data.youtube_enabled === false ? "block" : "none";
      updateYouTubeCookieUI();
      updateMaxSizeBadge();
      updateStatsUI();
      updateCliExamples();
    } catch (e) {}
  }

  // Event bindings
  $("tab-file").onclick = function () { switchTab("file"); };
  $("tab-text").onclick = function () { switchTab("text"); };
  $("tab-youtube").onclick = function () { switchTab("youtube"); };

  $("btn-yt-fetch").onclick = fetchYouTubeInfo;
  $("yt-url").addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      e.preventDefault();
      fetchYouTubeInfo();
    }
  });
  $("yt-quality").onchange = syncSubtitleControls;
  $("yt-sub-mode").onchange = syncSubtitleControls;
  $("btn-yt-download").onclick = startYouTubeDownload;
  $("btn-yt-cancel").onclick = cancelYouTubeJob;
  $("btn-yt-reset").onclick = function () {
    state.ytVideo = null;
    $("yt-url").value = "";
    $("yt-preview").style.display = "none";
  };

  $("btn-yt-cookie-toggle").onclick = function () {
    var p = $("yt-cookie-panel");
    p.style.display = p.style.display === "none" ? "flex" : "none";
  };
  $("btn-yt-cookie-pick").onclick = function () {
    $("yt-cookie-file").click();
  };
  $("yt-cookie-file").onchange = function () {
    var f = this.files && this.files[0];
    if (!f) return;
    $("yt-cookie-filename").textContent = f.name;
    var reader = new FileReader();
    reader.onload = function () {
      $("yt-cookie-text").value = String(reader.result || "");
    };
    reader.readAsText(f);
    this.value = "";
  };
  $("btn-yt-cookie-save").onclick = saveYouTubeCookies;
  $("btn-yt-cookie-del").onclick = deleteYouTubeCookies;

  $("lang-toggle").onclick = function () {
    state.lang = state.lang === "fa" ? "en" : "fa";
    localStorage.setItem("fastdrop_lang", state.lang);
    applyLang();
  };

  $("theme-toggle").onclick = function () {
    state.theme = state.theme === "dark" ? "light" : "dark";
    localStorage.setItem("fastdrop_theme", state.theme);
    applyTheme();
  };

  var dz = $("dropzone");
  var fi = $("file-input");
  dz.onclick = function () { if (!state.uploading) fi.click(); };
  dz.onkeydown = function (e) {
    if ((e.key === "Enter" || e.key === " ") && !state.uploading) {
      e.preventDefault();
      fi.click();
    }
  };
  fi.onchange = function () {
    addFiles(fi.files);
    fi.value = "";
  };

  ["dragenter", "dragover"].forEach(function (ev) {
    dz.addEventListener(ev, function (e) {
      e.preventDefault();
      e.stopPropagation();
      dz.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach(function (ev) {
    dz.addEventListener(ev, function (e) {
      e.preventDefault();
      e.stopPropagation();
      dz.classList.remove("dragover");
    });
  });
  dz.addEventListener("drop", function (e) {
    if (state.uploading) return;
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
      addFiles(e.dataTransfer.files);
    }
  });

  // Global Ctrl+V clipboard paste support
  document.addEventListener("paste", function (e) {
    var active = document.activeElement;
    var isInput = active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA");
    var cd = e.clipboardData;
    if (!cd) return;
    if (cd.files && cd.files.length > 0) {
      e.preventDefault();
      switchTab("file");
      addFiles(cd.files);
      toast(t().pastedFile, "success");
      return;
    }
    if (!isInput) {
      var pasted = cd.getData("text/plain");
      if (pasted && pasted.trim()) {
        if (/^https?:\/\/((www|m|music)\.)?(youtube\.com|youtu\.be)\//i.test(pasted.trim())) {
          switchTab("youtube");
          $("yt-url").value = pasted.trim();
          fetchYouTubeInfo();
          return;
        }
        switchTab("text");
        $("text-body").value = pasted;
        updateTextCounter();
        toast(t().pastedText, "success");
      }
    }
  });

  $("btn-upload-files").onclick = startFileUpload;
  $("btn-clear-files").onclick = function () {
    state.files = [];
    renderQueue();
  };
  $("btn-abort-upload").onclick = function () {
    if (state.activeXhr) state.activeXhr.abort();
  };

  $("text-body").oninput = updateTextCounter;
  $("btn-send-text").onclick = submitText;
  $("btn-toggle-mono").onclick = function () {
    $("text-body").classList.toggle("mono");
  };
  $("btn-clear-text").onclick = function () {
    $("text-title").value = "";
    $("text-body").value = "";
    updateTextCounter();
  };

  $("options-toggle").onclick = function () {
    var grid = $("options-grid");
    var open = grid.style.display === "none";
    grid.style.display = open ? "grid" : "none";
    $("options-toggle").setAttribute("aria-expanded", String(open));
  };

  $("btn-new-upload").onclick = function () {
    state.results = [];
    renderResults();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  $("btn-clear-history").onclick = function () {
    state.history = [];
    localStorage.removeItem("fastdrop_history");
    renderHistory();
  };

  $("qr-close").onclick = closeQR;
  $("qr-modal").onclick = function (e) {
    if (e.target === $("qr-modal")) closeQR();
  };
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeQR();
  });

  // Boot
  applyTheme();
  applyLang();
  updateCliExamples();
  fetchInfo();
})();
