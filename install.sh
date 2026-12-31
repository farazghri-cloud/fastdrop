#!/usr/bin/env bash
# FastDrop Installer for Ubuntu (18.04 / 20.04 / 22.04 / 24.04 / 24.10 / 25.x+)
# Supports Online One-Line Install, 100% Offline Install (Iranian National Internet),
# and Optional SSL (HTTP-only / Let's Encrypt / Custom Cert / Offline Self-Signed).

set -euo pipefail

REPO_OWNER="farazghri-cloud"
REPO_NAME="fastdrop"
REPO_BRANCH="main"
INSTALL_DIR="/opt/fastdrop"
CONFIG_DIR="/etc/fastdrop"
CONFIG_FILE="${CONFIG_DIR}/config.json"
DATA_DIR="/var/lib/fastdrop"
SERVICE_FILE="/etc/systemd/system/fastdrop.service"
BIN_LINK="/usr/local/bin/fastdrop"
SERVICE_USER="fastdrop"

OFFLINE_MODE=0
NON_INTERACTIVE=0
UPGRADE_MODE=0
SKIP_YOUTUBE=0
SSL_MODE=""
PORT=""
HTTP_REDIRECT_PORT=0
DOMAIN=""
EMAIL=""
SSL_CERT=""
SSL_KEY=""
MAX_UPLOAD_MB="2048"
UPLOAD_PIN=""
SITE_TITLE="FastDrop"
ARCHIVE_URL="${FASTDROP_ARCHIVE_URL:-https://github.com/${REPO_OWNER}/${REPO_NAME}/archive/refs/heads/${REPO_BRANCH}.tar.gz}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()  { echo -e "${CYAN}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
err()   { echo -e "${RED}[ERROR]${NC} $*" >&2; }

usage() {
  cat <<'EOF'
FastDrop Ubuntu Installer

Usage:
  sudo bash install.sh [options]

Options:
  --offline                 Install 100% offline using local bundle files (zero internet)
  --upgrade                 Update app code & yt-dlp while keeping existing config/SSL/data
  --no-youtube              Skip installing yt-dlp and ffmpeg
  --non-interactive         Skip prompts and use CLI options / defaults
  --ssl=MODE                SSL mode: none | letsencrypt | custom | selfsigned
  --port=PORT               Listen port (default: 80 for HTTP, 443 for HTTPS)
  --domain=DOMAIN           Domain name (required for letsencrypt, optional otherwise)
  --email=EMAIL             Email for Let's Encrypt notifications (optional)
  --cert=PATH               Path to SSL certificate fullchain.pem (for --ssl=custom)
  --key=PATH                Path to SSL private key privkey.pem (for --ssl=custom)
  --max-mb=MB               Max upload size in MB (0 = unlimited, default: 2048)
  --pin=PIN                 Optional upload PIN/passcode
  --title=TITLE             Custom site title (default: FastDrop)
  -h, --help                Show this help
EOF
}

for arg in "$@"; do
  case "$arg" in
    --offline) OFFLINE_MODE=1 ;;
    --upgrade) UPGRADE_MODE=1 ;;
    --no-youtube) SKIP_YOUTUBE=1 ;;
    --non-interactive|-y) NON_INTERACTIVE=1 ;;
    --ssl=*) SSL_MODE="${arg#*=}" ;;
    --port=*) PORT="${arg#*=}" ;;
    --domain=*) DOMAIN="${arg#*=}" ;;
    --email=*) EMAIL="${arg#*=}" ;;
    --cert=*) SSL_CERT="${arg#*=}" ;;
    --key=*) SSL_KEY="${arg#*=}" ;;
    --max-mb=*) MAX_UPLOAD_MB="${arg#*=}" ;;
    --pin=*) UPLOAD_PIN="${arg#*=}" ;;
    --title=*) SITE_TITLE="${arg#*=}" ;;
    -h|--help) usage; exit 0 ;;
    *) warn "Unknown option: $arg" ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  err "Please run as root (use: sudo bash install.sh)"
  exit 1
fi

SCRIPT_SOURCE="${BASH_SOURCE[0]:-}"
SCRIPT_DIR=""
if [[ -n "$SCRIPT_SOURCE" && -f "$SCRIPT_SOURCE" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_SOURCE")" 2>/dev/null && pwd || true)"
fi
if [[ -n "$SCRIPT_DIR" && -f "${SCRIPT_DIR}/app/server.py" && -f "${SCRIPT_DIR}/run.py" ]]; then
  LOCAL_SRC_DIR="$SCRIPT_DIR"
else
  LOCAL_SRC_DIR=""
fi

echo -e "${BOLD}${CYAN}"
cat <<'BANNER'
  ______         _   _____
 |  ____|       | | |  __ \
 | |__ __ _  ___| |_| |  | |_ __ ___  _ __
 |  __/ _` |/ __| __| |  | | '__/ _ \| '_ \
 | | | (_| |\__ \ |_| |__| | | | (_) | |_) |
 |_|  \__,_||___/\__|_____/|_|  \___/| .__/
                                     | |
   File Uploader & Text Transfer     |_|
BANNER
echo -e "${NC}"

check_python() {
  if ! command -v python3 >/dev/null 2>&1; then
    if [[ "$OFFLINE_MODE" -eq 1 ]]; then
      err "python3 is not installed and --offline mode is enabled."
      err "Ubuntu normally includes python3 by default. Please install python3 first."
      exit 1
    fi
    info "Installing python3..."
    apt-get update -qq && apt-get install -y -qq python3
  fi

  if ! python3 -c "import sys, sqlite3, ssl, http.server; assert sys.version_info >= (3, 6)" 2>/dev/null; then
    err "Python 3.6+ with sqlite3 and ssl modules is required."
    exit 1
  fi
  ok "Python $(python3 -c 'import platform; print(platform.python_version())') detected (zero external packages needed)"
}

install_youtube_tools() {
  if [[ "$OFFLINE_MODE" -eq 1 || "$SKIP_YOUTUBE" -eq 1 ]]; then
    return 0
  fi

  info "Setting up YouTube downloader support (yt-dlp + ffmpeg)..."
  if ! command -v ffmpeg >/dev/null 2>&1; then
    info "Installing ffmpeg (for HD merging & subtitles)..."
    if apt-get update -qq 2>/dev/null && apt-get install -y -qq ffmpeg 2>/dev/null; then
      ok "ffmpeg installed"
    else
      warn "Could not install ffmpeg via apt; YouTube 1080p merging/embedding will be limited until ffmpeg is installed."
    fi
  else
    ok "ffmpeg already installed"
  fi

  local ytdlp_url="https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
  if command -v curl >/dev/null 2>&1; then
    if curl -fsSL --connect-timeout 15 --max-time 120 "$ytdlp_url" -o /usr/local/bin/yt-dlp.tmp 2>/dev/null; then
      chmod 755 /usr/local/bin/yt-dlp.tmp
      mv -f /usr/local/bin/yt-dlp.tmp /usr/local/bin/yt-dlp
      ok "yt-dlp installed to /usr/local/bin/yt-dlp"
    else
      rm -f /usr/local/bin/yt-dlp.tmp
      warn "Could not download yt-dlp (network restricted?); file uploader & text transfer will still work."
    fi
  elif command -v wget >/dev/null 2>&1; then
    if wget -qO /usr/local/bin/yt-dlp.tmp "$ytdlp_url" 2>/dev/null; then
      chmod 755 /usr/local/bin/yt-dlp.tmp
      mv -f /usr/local/bin/yt-dlp.tmp /usr/local/bin/yt-dlp
      ok "yt-dlp installed to /usr/local/bin/yt-dlp"
    else
      rm -f /usr/local/bin/yt-dlp.tmp
      warn "Could not download yt-dlp; file uploader & text transfer will still work."
    fi
  fi
}

detect_ip() {
  local ip=""
  if [[ "$OFFLINE_MODE" -eq 0 ]]; then
    if command -v curl >/dev/null 2>&1; then
      ip="$(curl -4fsS --connect-timeout 2 --max-time 3 https://api.ipify.org 2>/dev/null || true)"
    fi
  fi
  if [[ -z "$ip" ]]; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  if [[ -z "$ip" ]]; then
    ip="127.0.0.1"
  fi
  echo "$ip"
}

fetch_sources() {
  local target_tmp="$1"
  if [[ -n "$LOCAL_SRC_DIR" ]]; then
    info "Using local source files from ${LOCAL_SRC_DIR}"
    cp -a "${LOCAL_SRC_DIR}/." "${target_tmp}/"
    return 0
  fi

  if [[ "$OFFLINE_MODE" -eq 1 ]]; then
    err "Offline mode requested, but app/server.py was not found next to install.sh."
    err "Extract fastdrop-offline.tar.gz first and run: sudo bash install.sh --offline"
    exit 1
  fi

  info "Downloading FastDrop from ${ARCHIVE_URL} ..."
  local tar_file="${target_tmp}/src.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --connect-timeout 15 --max-time 120 "$ARCHIVE_URL" -o "$tar_file"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$tar_file" "$ARCHIVE_URL"
  else
    err "Neither curl nor wget found. Please install curl or use the offline bundle."
    exit 1
  fi

  tar -xzf "$tar_file" -C "$target_tmp" --strip-components=1
  rm -f "$tar_file"
  if [[ ! -f "${target_tmp}/app/server.py" ]]; then
    err "Downloaded archive is missing app/server.py"
    exit 1
  fi
  ok "Source files downloaded"
}

prompt_tty() {
  local prompt_text="$1"
  local default_val="${2:-}"
  local reply=""
  if [[ -t 0 ]]; then
    read -r -p "$prompt_text" reply || true
  elif [[ -e /dev/tty ]]; then
    read -r -p "$prompt_text" reply </dev/tty || true
  fi
  if [[ -z "$reply" ]]; then
    echo "$default_val"
  else
    echo "$reply"
  fi
}

configure_interactive() {
  if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
    if [[ -z "$SSL_MODE" ]]; then
      SSL_MODE="none"
    fi
    if [[ -z "$PORT" ]]; then
      if [[ "$SSL_MODE" == "none" ]]; then
        PORT="80"
      else
        PORT="443"
      fi
    fi
    return
  fi

  if [[ -z "$SSL_MODE" ]]; then
    echo ""
    echo -e "${BOLD}1) Choose SSL / HTTPS Mode (Optional):${NC}"
    echo "   [1] No SSL (HTTP only - works with IP, best for offline/local servers) [Default]"
    if [[ "$OFFLINE_MODE" -eq 0 ]]; then
      echo "   [2] Free Auto SSL (Let's Encrypt - requires a domain pointing to this server)"
    else
      echo "   [2] Free Auto SSL (Let's Encrypt - unavailable in --offline mode)"
    fi
    echo "   [3] Custom SSL Certificate (provide your own fullchain.pem & privkey.pem)"
    echo "   [4] Self-Signed SSL Certificate (offline HTTPS via OpenSSL)"
    local ssl_choice
    ssl_choice="$(prompt_tty "Select [1-4] (default: 1): " "1")"

    case "$ssl_choice" in
      2)
        if [[ "$OFFLINE_MODE" -eq 1 ]]; then
          warn "Let's Encrypt requires internet. Switching to Self-Signed SSL (or re-run with Custom Cert)."
          SSL_MODE="selfsigned"
        else
          SSL_MODE="letsencrypt"
        fi
        ;;
      3) SSL_MODE="custom" ;;
      4) SSL_MODE="selfsigned" ;;
      *) SSL_MODE="none" ;;
    esac
  fi

  if [[ "$SSL_MODE" == "none" ]]; then
    PORT="$(prompt_tty "2) HTTP Port (default: 80, e.g. 8080 if 80 is busy): " "${PORT:-80}")"
    DOMAIN="$(prompt_tty "3) Domain or leave empty to auto-detect IP/Host: " "$DOMAIN")"
  elif [[ "$SSL_MODE" == "letsencrypt" ]]; then
    while [[ -z "$DOMAIN" ]]; do
      DOMAIN="$(prompt_tty "2) Domain name (e.g. up.example.com): " "")"
    done
    EMAIL="$(prompt_tty "3) Email for Let's Encrypt (optional): " "$EMAIL")"
    PORT="$(prompt_tty "4) HTTPS Port (default: 443): " "${PORT:-443}")"
    HTTP_REDIRECT_PORT=80
  elif [[ "$SSL_MODE" == "custom" ]]; then
    DOMAIN="$(prompt_tty "2) Domain name (optional, e.g. up.example.com): " "$DOMAIN")"
    while [[ -z "$SSL_CERT" || ! -f "$SSL_CERT" ]]; do
      SSL_CERT="$(prompt_tty "3) Full path to SSL certificate (fullchain.pem): " "$SSL_CERT")"
      if [[ ! -f "$SSL_CERT" ]]; then
        warn "File not found: $SSL_CERT"
      fi
    done
    while [[ -z "$SSL_KEY" || ! -f "$SSL_KEY" ]]; do
      SSL_KEY="$(prompt_tty "4) Full path to SSL private key (privkey.pem): " "$SSL_KEY")"
      if [[ ! -f "$SSL_KEY" ]]; then
        warn "File not found: $SSL_KEY"
      fi
    done
    PORT="$(prompt_tty "5) HTTPS Port (default: 443): " "${PORT:-443}")"
    local redir
    redir="$(prompt_tty "6) Redirect HTTP port 80 -> HTTPS? [Y/n]: " "y")"
    if [[ "${redir,,}" == "y" || "${redir,,}" == "yes" ]]; then
      HTTP_REDIRECT_PORT=80
    fi
  elif [[ "$SSL_MODE" == "selfsigned" ]]; then
    DOMAIN="$(prompt_tty "2) Domain or Server IP (leave empty for auto-detect): " "$DOMAIN")"
    PORT="$(prompt_tty "3) HTTPS Port (default: 443): " "${PORT:-443}")"
    local redir2
    redir2="$(prompt_tty "4) Redirect HTTP port 80 -> HTTPS? [Y/n]: " "y")"
    if [[ "${redir2,,}" == "y" || "${redir2,,}" == "yes" ]]; then
      HTTP_REDIRECT_PORT=80
    fi
  fi

  MAX_UPLOAD_MB="$(prompt_tty "Max upload file size in MB (0 = unlimited, default: 2048): " "$MAX_UPLOAD_MB")"
  UPLOAD_PIN="$(prompt_tty "Optional upload PIN (leave empty for open public upload): " "$UPLOAD_PIN")"
}

setup_ssl() {
  local ssl_enabled="false"
  mkdir -p "${CONFIG_DIR}/certs"

  if [[ "$SSL_MODE" == "letsencrypt" ]]; then
    if [[ -z "$DOMAIN" ]]; then
      err "--domain is required for --ssl=letsencrypt"
      exit 1
    fi
    if ! command -v certbot >/dev/null 2>&1; then
      info "Installing certbot..."
      apt-get update -qq && apt-get install -y -qq certbot
    fi
    systemctl stop fastdrop 2>/dev/null || true
    info "Requesting Let's Encrypt certificate for ${DOMAIN}..."
    local email_args=(--register-unsafely-without-email)
    if [[ -n "$EMAIL" ]]; then
      email_args=(--email "$EMAIL")
    fi
    certbot certonly --standalone --non-interactive --agree-tos "${email_args[@]}" -d "$DOMAIN"
    SSL_CERT="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
    SSL_KEY="/etc/letsencrypt/live/${DOMAIN}/privkey.pem"
    ssl_enabled="true"
    HTTP_REDIRECT_PORT="${HTTP_REDIRECT_PORT:-80}"

    # Add certbot renew deploy hook to reload fastdrop cleanly
    mkdir -p /etc/letsencrypt/renewal-hooks/deploy
    cat >/etc/letsencrypt/renewal-hooks/deploy/fastdrop-reload.sh <<'HOOK'
#!/usr/bin/env bash
systemctl reload-or-restart fastdrop || true
HOOK
    chmod +x /etc/letsencrypt/renewal-hooks/deploy/fastdrop-reload.sh
    ok "Let's Encrypt SSL certificate installed and auto-renewal configured"

  elif [[ "$SSL_MODE" == "custom" ]]; then
    if [[ ! -f "$SSL_CERT" || ! -f "$SSL_KEY" ]]; then
      err "Custom SSL cert or key file not found."
      exit 1
    fi
    cp -f "$SSL_CERT" "${CONFIG_DIR}/certs/fullchain.pem"
    cp -f "$SSL_KEY" "${CONFIG_DIR}/certs/privkey.pem"
    SSL_CERT="${CONFIG_DIR}/certs/fullchain.pem"
    SSL_KEY="${CONFIG_DIR}/certs/privkey.pem"
    ssl_enabled="true"
    ok "Custom SSL certificate configured"

  elif [[ "$SSL_MODE" == "selfsigned" ]]; then
    if ! command -v openssl >/dev/null 2>&1; then
      if [[ "$OFFLINE_MODE" -eq 1 ]]; then
        err "openssl is required to generate a self-signed certificate."
        exit 1
      fi
      apt-get update -qq && apt-get install -y -qq openssl
    fi
    local cn="${DOMAIN:-$(detect_ip)}"
    local san="DNS:localhost,IP:127.0.0.1"
    if [[ "$cn" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      san="${san},IP:${cn}"
    else
      san="${san},DNS:${cn}"
    fi
    SSL_CERT="${CONFIG_DIR}/certs/selfsigned.crt"
    SSL_KEY="${CONFIG_DIR}/certs/selfsigned.key"
    info "Generating offline 10-year self-signed TLS certificate for ${cn}..."
    openssl req -x509 -nodes -newkey rsa:2048 -days 3650 \
      -keyout "$SSL_KEY" -out "$SSL_CERT" \
      -subj "/CN=${cn}" \
      -addext "subjectAltName=${san}" 2>/dev/null || \
    openssl req -x509 -nodes -newkey rsa:2048 -days 3650 \
      -keyout "$SSL_KEY" -out "$SSL_CERT" \
      -subj "/CN=${cn}"
    ssl_enabled="true"
    ok "Offline self-signed SSL certificate generated"
  fi

  SSL_ENABLED_JSON="$ssl_enabled"
}

write_config() {
  local base_url=""
  if [[ -n "$DOMAIN" ]]; then
    if [[ "$SSL_ENABLED_JSON" == "true" ]]; then
      if [[ "$PORT" == "443" ]]; then
        base_url="https://${DOMAIN}"
      else
        base_url="https://${DOMAIN}:${PORT}"
      fi
    else
      if [[ "$PORT" == "80" ]]; then
        base_url="http://${DOMAIN}"
      else
        base_url="http://${DOMAIN}:${PORT}"
      fi
    fi
  fi

  mkdir -p "$CONFIG_DIR" "$DATA_DIR/files" "$DATA_DIR/acme"

  python3 - "$CONFIG_FILE" "$PORT" "$DATA_DIR" "$SITE_TITLE" "$base_url" \
    "$MAX_UPLOAD_MB" "$UPLOAD_PIN" "$SSL_ENABLED_JSON" "$SSL_CERT" "$SSL_KEY" "$HTTP_REDIRECT_PORT" <<'PYEOF'
import json, secrets, sys

cfg_path, port, data_dir, title, base_url, max_mb, pin, ssl_en, cert, key, redir_port = sys.argv[1:]
existing = {}
try:
    with open(cfg_path, "r", encoding="utf-8") as fh:
        existing = json.load(fh)
except Exception:
    pass

cfg = {
    "host": "0.0.0.0",
    "port": int(port),
    "data_dir": data_dir,
    "site_title": title or "FastDrop",
    "base_url": base_url,
    "max_upload_mb": int(max_mb) if str(max_mb).isdigit() else 2048,
    "max_text_kb": 10240,
    "default_expire_hours": 168,
    "allow_permanent": True,
    "upload_pin": pin,
    "cleanup_interval_sec": 300,
    "ssl_enabled": ssl_en == "true",
    "ssl_cert": cert if ssl_en == "true" else "",
    "ssl_key": key if ssl_en == "true" else "",
    "http_redirect_port": int(redir_port) if ssl_en == "true" else 0,
    "acme_webroot": data_dir + "/acme",
    "default_lang": existing.get("default_lang", "fa"),
    "secret_key": existing.get("secret_key") or secrets.token_hex(32),
    "yt_cookies_file": existing.get("yt_cookies_file", ""),
}

with open(cfg_path, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2, ensure_ascii=False)
PYEOF

  chmod 640 "$CONFIG_FILE"
  ok "Configuration written to ${CONFIG_FILE}"
}

install_service() {
  if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
    useradd --system --no-create-home --shell /usr/sbin/nologin "$SERVICE_USER" 2>/dev/null || \
    useradd --system --no-create-home --shell /bin/false "$SERVICE_USER"
  fi

  chown -R "${SERVICE_USER}:${SERVICE_USER}" "$DATA_DIR"
  chgrp -R "$SERVICE_USER" "$CONFIG_DIR" 2>/dev/null || true
  chmod 750 "$CONFIG_DIR"
  if [[ -d "${CONFIG_DIR}/certs" ]]; then
    chmod 750 "${CONFIG_DIR}/certs"
  fi
  if [[ -n "$SSL_KEY" && -f "$SSL_KEY" ]]; then
    chmod 640 "$SSL_KEY" 2>/dev/null || true
  fi

  # If using Let's Encrypt cert owned by root, run service as root or grant group read
  local run_user="$SERVICE_USER"
  if [[ "$SSL_MODE" == "letsencrypt" ]]; then
    run_user="root"
  fi

  cat >"$SERVICE_FILE" <<UNIT
[Unit]
Description=FastDrop File Uploader & Text Transfer Service
After=network.target

[Service]
Type=simple
User=${run_user}
WorkingDirectory=${INSTALL_DIR}
ExecStart=/usr/bin/python3 ${INSTALL_DIR}/run.py ${CONFIG_FILE}
ExecReload=/bin/kill -HUP \$MAINPID
Restart=always
RestartSec=3
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
UNIT

  systemctl daemon-reload
  systemctl enable fastdrop >/dev/null 2>&1
  systemctl restart fastdrop

  sleep 1
  if systemctl is-active --quiet fastdrop; then
    ok "FastDrop systemd service is running"
  else
    err "FastDrop failed to start. Check logs with: journalctl -u fastdrop -n 50 --no-pager"
    exit 1
  fi
}

configure_firewall() {
  if command -v ufw >/dev/null 2>&1; then
    if ufw status 2>/dev/null | grep -qi "Status: active"; then
      info "Opening port ${PORT}/tcp in UFW..."
      ufw allow "${PORT}/tcp" >/dev/null 2>&1 || true
      if [[ "$HTTP_REDIRECT_PORT" -gt 0 ]]; then
        ufw allow "${HTTP_REDIRECT_PORT}/tcp" >/dev/null 2>&1 || true
      fi
      ok "Firewall rules updated"
    fi
  fi
}

TMP_DIR=""
cleanup_tmp() {
  if [[ -n "${TMP_DIR:-}" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup_tmp EXIT

main() {
  check_python

  if [[ "$UPGRADE_MODE" -eq 1 && -f "$CONFIG_FILE" ]]; then
    info "Upgrade mode: preserving existing configuration (${CONFIG_FILE}) and data (${DATA_DIR})"
    TMP_DIR="$(mktemp -d)"

    fetch_sources "$TMP_DIR"
    info "Updating FastDrop in ${INSTALL_DIR}..."
    mkdir -p "$INSTALL_DIR"
    rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/scripts"
    cp -a "${TMP_DIR}/app" "${INSTALL_DIR}/"
    cp -f "${TMP_DIR}/run.py" "${INSTALL_DIR}/run.py"
    cp -f "${TMP_DIR}/install.sh" "${INSTALL_DIR}/install.sh"
    if [[ -d "${TMP_DIR}/scripts" ]]; then
      cp -a "${TMP_DIR}/scripts" "${INSTALL_DIR}/"
    fi
    if [[ -f "${TMP_DIR}/bin/fastdrop" ]]; then
      mkdir -p "${INSTALL_DIR}/bin"
      cp -f "${TMP_DIR}/bin/fastdrop" "${INSTALL_DIR}/bin/fastdrop"
      chmod +x "${INSTALL_DIR}/bin/fastdrop"
      ln -sf "${INSTALL_DIR}/bin/fastdrop" "$BIN_LINK"
    fi
    chmod +x "${INSTALL_DIR}/run.py" "${INSTALL_DIR}/install.sh"

    install_youtube_tools
    systemctl restart fastdrop
    sleep 1
    if systemctl is-active --quiet fastdrop; then
      ok "FastDrop upgraded and restarted successfully!"
    else
      err "FastDrop failed to restart. Check: journalctl -u fastdrop -n 50 --no-pager"
      exit 1
    fi
    exit 0
  fi

  configure_interactive

  TMP_DIR="$(mktemp -d)"

  fetch_sources "$TMP_DIR"

  info "Installing FastDrop to ${INSTALL_DIR}..."
  mkdir -p "$INSTALL_DIR"
  rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/scripts"
  cp -a "${TMP_DIR}/app" "${INSTALL_DIR}/"
  cp -f "${TMP_DIR}/run.py" "${INSTALL_DIR}/run.py"
  cp -f "${TMP_DIR}/install.sh" "${INSTALL_DIR}/install.sh"
  if [[ -d "${TMP_DIR}/scripts" ]]; then
    cp -a "${TMP_DIR}/scripts" "${INSTALL_DIR}/"
  fi
  if [[ -f "${TMP_DIR}/bin/fastdrop" ]]; then
    mkdir -p "${INSTALL_DIR}/bin"
    cp -f "${TMP_DIR}/bin/fastdrop" "${INSTALL_DIR}/bin/fastdrop"
    chmod +x "${INSTALL_DIR}/bin/fastdrop"
    ln -sf "${INSTALL_DIR}/bin/fastdrop" "$BIN_LINK"
  fi
  chmod +x "${INSTALL_DIR}/run.py" "${INSTALL_DIR}/install.sh"

  install_youtube_tools
  setup_ssl
  write_config
  install_service
  configure_firewall

  local display_host="${DOMAIN:-$(detect_ip)}"
  local scheme="http"
  if [[ "$SSL_ENABLED_JSON" == "true" ]]; then
    scheme="https"
  fi
  local port_suffix=""
  if [[ "$scheme" == "http" && "$PORT" != "80" ]] || [[ "$scheme" == "https" && "$PORT" != "443" ]]; then
    port_suffix=":${PORT}"
  fi

  echo ""
  echo -e "${GREEN}${BOLD}=====================================================${NC}"
  echo -e "${GREEN}${BOLD}  FastDrop Installed Successfully!${NC}"
  echo -e "${GREEN}${BOLD}=====================================================${NC}"
  echo -e "  Web URL:      ${CYAN}${BOLD}${scheme}://${display_host}${port_suffix}${NC}"
  echo -e "  SSL Mode:     ${BOLD}${SSL_MODE}${NC}"
  echo -e "  Config File:  ${CONFIG_FILE}"
  echo -e "  Data Dir:     ${DATA_DIR}"
  echo -e "  Manage CLI:   ${BOLD}fastdrop${NC}  (status | ssl | config | export-offline | uninstall)"
  echo -e "${GREEN}${BOLD}=====================================================${NC}"
}

main
