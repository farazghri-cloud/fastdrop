# 🚀 FastDrop — آپلودر فایل و انتقال متن با لینک کوتاه (آفلاین و سبک)

**FastDrop** یک وب‌سایت آپلودر سریع، زیبا و کاملاً مستقل (Self-Hosted) است که **بدون نیاز به هیچ پکیج خارجی** (بدون Docker، بدون Node.js، بدون pip و بدون CDN خارجی) روی تمامی نسخه‌های اوبونتو اجرا می‌شود و حتی در شرایط **اینترنت ملی / سرور کاملاً آفلاین** به‌صورت ۱۰۰٪ بدون مشکل کار می‌کند.

---

## ✨ امکانات کلیدی

- **پشتیبانی از تمامی فرمت‌ها (`*.*`)**: بدون هیچ محدودیتی در پسوند فایل (ویدیو، آرشیو، اپلیکیشن، ISO، فایل‌های متنی، کد، باینری و...).
- **انتقال سریع متن (Text Transfer)**: اشتراک‌گذاری یادداشت، کد، لینک یا کانفیگ با لینک کوتاه، کپی تک‌کلیک، نمایش خام (`/r/ID`) و دانلود `.txt`.
- **دانلود ویدیوی یوتیوب (YouTube Downloader)**:
  - انتخاب کیفیت دلخواه (4K / 2K / 1080p / 720p / 480p / 360p یا فقط صدا MP3 / M4A)
  - انتخاب **زیرنویس** (فارسی، انگلیسی و سایر زبان‌ها؛ زیرنویس اصلی و خودکار) با ۴ حالت: چسباندن داخل ویدیو (Soft Sub)، فایل `.srt` جداگانه، هر دو، یا فقط دانلود زیرنویس!
  - تولید فوری لینک کوتاه و لینک دانلود مستقیم (سازگار با IDM) با نمایش زنده پیشرفت دانلود.
- **تولید لینک دانلود کوتاه و مستقیم**:
  - لینک کوتاه صفحه نمایش/دانلود: `http(s)://server/aB3k9`
  - لینک مستقیم دانلود (سازگار با IDM / ADM / Resume): `http(s)://server/d/aB3k9`
  - لینک متن خام: `http(s)://server/r/aB3k9`
  - امکان تعیین نام لینک دلخواه (مثلاً `/my-file`)
- **رابط کاربری مدرن و آسان (دوزبانه فارسی / انگلیسی)**:
  - تم تاریک و روشن (Dark / Light Mode)
  - کشیدن و رها کردن (Drag & Drop)، انتخاب چند فایل هم‌زمان و چسباندن مستقیم با `Ctrl+V`
  - نمایش زنده درصد پیشرفت، سرعت آپلود و زمان باقی‌مانده + دکمه لغو
  - تولید **QR کد کاملاً آفلاین** (بدون هیچ سرویس خارجی)
  - تنظیم زمان انقضا، رمز عبور محافظت، حالت یک‌بارمصرف (Burn after reading) و تاریخچه آپلودهای اخیر
- **SSL کاملاً اختیاری**:
  1. **بدون SSL (HTTP)** — اجرا فوری با IP سرور بدون نیاز به دامنه
  2. **SSL رایگان خودکار (Let's Encrypt)** — همراه با تمدید خودکار
  3. **گواهی SSL شخصی** (`fullchain.pem` / `privkey.pem`)
  4. **گواهی SSL خودامضا (Self-Signed)** — کاملاً آفلاین با OpenSSL
- **سازگار با تمامی نسخه‌های Ubuntu**: اوبونتو `18.04`, `20.04`, `22.04`, `24.04`, `24.10`, `25.x` (معماری‌های `amd64` و `arm64`) — فقط با `python3` پیش‌فرض خود اوبونتو!
- **آماده برای شرایط اینترنت ملی (۱۰۰٪ آفلاین)**:
  - صفر درخواست به CDN یا فونت‌های خارجی (همه استایل‌ها، آیکون‌ها و QR کد از خود سرور بارگذاری می‌شوند).
  - بسته نصبی آفلاین (`fastdrop-offline.tar.gz`) با حجم زیر ۱۰۰ کیلوبایت.

---

## ⚡ نصب تک‌خطی روی اوبونتو (آنلاین)

روی هر نسخه از Ubuntu دستور زیر را اجرا کنید:

```bash
curl -fsSL https://raw.githubusercontent.com/farazghri-cloud/fastdrop/main/install.sh -o /tmp/fastdrop-install.sh && sudo bash /tmp/fastdrop-install.sh
```

یا با `wget`:

```bash
wget -qO /tmp/fastdrop-install.sh https://raw.githubusercontent.com/farazghri-cloud/fastdrop/main/install.sh && sudo bash /tmp/fastdrop-install.sh
```

در حین نصب، منوی ساده از شما می‌پرسد که سایت را **بدون SSL (HTTP)** یا **با SSL** (Let's Encrypt / گواهی شخصی / خودامضا)، روی چه پورتی و با چه سقف حجمی بالا بیاورد.

### مثال‌های نصب سریع بدون سوال (Non-Interactive)

- **نصب بدون SSL روی پورت 80 (مناسب IP مستقیم):**
  ```bash
  curl -fsSL https://raw.githubusercontent.com/farazghri-cloud/fastdrop/main/install.sh | sudo bash -s -- --non-interactive --ssl=none --port=80
  ```

- **نصب بدون SSL روی پورت 8080 (اگر پورت 80 اشغال است):**
  ```bash
  curl -fsSL https://raw.githubusercontent.com/farazghri-cloud/fastdrop/main/install.sh | sudo bash -s -- --non-interactive --ssl=none --port=8080
  ```

- **نصب با SSL رایگان Let's Encrypt روی دامنه:**
  ```bash
  curl -fsSL https://raw.githubusercontent.com/farazghri-cloud/fastdrop/main/install.sh | sudo bash -s -- --non-interactive --ssl=letsencrypt --domain=up.example.com --email=admin@example.com
  ```

---

## 🇮🇷 نصب آفلاین روی سرورهای ایرانی (مناسب زمان اینترنت ملی)

از آنجا که FastDrop هیچ وابستگی خارجی (`apt`، `pip`، `npm`، `docker`) ندارد، می‌توانید حتی روی سروری که **هیچ دسترسی به اینترنت بین‌الملل ندارد** آن را در کمتر از ۵ ثانیه نصب کنید:

### روش ۱: استفاده از فایل آماده آفلاین (از بخش Releases)
1. فایل `fastdrop-offline.tar.gz` را از [صفحه Releases](https://github.com/farazghri-cloud/fastdrop/releases/latest) دانلود کنید (حجم کمتر از ۱۰۰ کیلوبایت).
2. فایل را با `scp` یا هر روش دیگر به سرور ایرانی منتقل کنید:
   ```bash
   scp fastdrop-offline.tar.gz root@SERVER_IP:/root/
   ```
3. در سرور ایرانی دستور زیر را اجرا کنید (**بدون هیچ اتصال به اینترنت**):
   ```bash
   tar -xzf fastdrop-offline.tar.gz && cd fastdrop-offline && sudo bash install.sh --offline
   ```

### روش ۲: ساخت بسته آفلاین از یک سرور نصب‌شده برای سایر سرورها
اگر FastDrop روی یک سرور شما نصب است، با دستور زیر یک فایل نصبی آفلاین بسازید و به سایر سرورهای داخلی منتقل کنید:

```bash
sudo fastdrop export-offline /root/fastdrop-offline.tar.gz
```

---

## 🛠️ مدیریت سرویس پس از نصب

پس از نصب، دستور `fastdrop` در ترمینال اضافه می‌شود:

```bash
sudo fastdrop                  # باز کردن منوی مدیریت تعاملی
sudo fastdrop status           # مشاهده وضعیت سرویس و تنظیمات فعلی
sudo fastdrop ssl              # تغییر وضعیت SSL (فعال/غیرفعال/تعویض گواهی)
sudo fastdrop config           # تغییر پورت، حداکثر حجم آپلود، رمز آپلود (PIN) و عنوان سایت
sudo fastdrop update           # آپدیت FastDrop با حفظ تنظیمات و فایل‌های فعلی
sudo fastdrop update-ytdlp     # نصب یا آپدیت موتور دانلود یوتیوب (yt-dlp + ffmpeg)
sudo fastdrop logs             # مشاهده لاگ‌های سرویس
sudo fastdrop export-offline   # خروجی گرفتن بسته نصبی آفلاین (.tar.gz)
sudo fastdrop uninstall        # حذف کامل سرویس
```

مسیر فایل تنظیمات: `/etc/fastdrop/config.json`  
مسیر فایل‌های آپلودشده و دیتابیس: `/var/lib/fastdrop`

---

## 💻 آپلود سریع از ترمینال (cURL)

```bash
# آپلود هر نوع فایل با دستور PUT
curl -T myfile.zip http://YOUR_SERVER/

# آپلود با multipart
curl -F "file=@myfile.zip" http://YOUR_SERVER/api/upload

# انتقال متن از ترمینال
echo "متن تست من" | curl -F "text=<-" http://YOUR_SERVER/api/text
```

---

## English Summary

**FastDrop** is a zero-dependency, self-hosted file uploader & text transfer service built with Python 3 standard library + SQLite + a 100% offline-ready bilingual (FA/EN) frontend.

- **All file formats supported** with streaming O(1)-RAM uploads & resumable HTTP Range downloads (`206 Partial Content`).
- **Text transfer** with short links, raw view, `.txt` export, and optional burn-after-read / password protection.
- **Optional SSL**: HTTP-only, Let's Encrypt auto-SSL, Custom cert, or Offline Self-Signed cert.
- **One-line Ubuntu install** (18.04–26.04) and **100% offline bundle** (`install.sh --offline`) with zero external CDNs or package downloads.

### Local Development

```bash
python3 run.py
# Open http://127.0.0.1:8080
```

### Run Tests

```bash
python3 -m unittest discover -s tests -v
```
