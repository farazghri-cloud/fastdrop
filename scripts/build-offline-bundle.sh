#!/usr/bin/env bash
# Builds a self-contained offline installation tarball (fastdrop-offline.tar.gz)
# for air-gapped or Iranian national-internet Ubuntu servers.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_FILE="${1:-${ROOT_DIR}/fastdrop-offline.tar.gz}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

PKG_DIR="${TMP_DIR}/fastdrop-offline"
mkdir -p "${PKG_DIR}/bin" "${PKG_DIR}/scripts"

cp -a "${ROOT_DIR}/app" "${PKG_DIR}/"
cp -f "${ROOT_DIR}/run.py" "${PKG_DIR}/"
cp -f "${ROOT_DIR}/install.sh" "${PKG_DIR}/"
cp -f "${ROOT_DIR}/LICENSE" "${PKG_DIR}/" 2>/dev/null || true
cp -f "${ROOT_DIR}/README.md" "${PKG_DIR}/" 2>/dev/null || true
cp -f "${ROOT_DIR}/bin/fastdrop" "${PKG_DIR}/bin/"
cp -f "${ROOT_DIR}/scripts/build-offline-bundle.sh" "${PKG_DIR}/scripts/"

find "${PKG_DIR}" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find "${PKG_DIR}" -type f -name "*.pyc" -delete 2>/dev/null || true

chmod +x "${PKG_DIR}/install.sh" "${PKG_DIR}/run.py" "${PKG_DIR}/bin/fastdrop" "${PKG_DIR}/scripts/build-offline-bundle.sh"

tar -czf "${OUT_FILE}" -C "${TMP_DIR}" fastdrop-offline
echo "Created offline bundle: ${OUT_FILE} ($(du -h "${OUT_FILE}" | awk '{print $1}'))"
