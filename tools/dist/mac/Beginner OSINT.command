#!/bin/bash
# Beginner OSINT: çift tıkla. / Double-click. / Du caran bitikîne.
# İlk açılışta uv aracını, Python'u ve kütüphaneleri kendi klasörüne indirir; hepsi sabit sürüm ve SHA-256 özetiyle denetlenir.
# Sisteme bir şey kurmaz, yönetici parolası istemez. Kaldırmak için DATA klasörünü sil.
set -euo pipefail
cd "$(dirname "$0")"
UV_VERSION=0.11.15
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64)  TARGET=aarch64-apple-darwin;       SUM=7e5b336108f8576eda1939920ca0a805b4a9a3c3d3eb2f6140e38b7092fbe4f3 ;;
  Darwin-x86_64) TARGET=x86_64-apple-darwin;        SUM=42bca7cc879d117ed7139a0e26de8cab0b6f033ad439a32144f324d1f8580d8c ;;
  Linux-x86_64)  TARGET=x86_64-unknown-linux-gnu;   SUM=b03e572f010bea94a4a52d42671ba72981e12894f71576181a1d26ff68546da7 ;;
  *) echo "Desteklenmeyen sistem / Unsupported system: $(uname -sm)"; exit 1 ;;
esac
if [ "$(uname -s)" = Darwin ]; then DATA="$HOME/Library/Application Support/BeginnerOSINT"; else DATA="${XDG_DATA_HOME:-$HOME/.local/share}/BeginnerOSINT"; fi
RUN="$DATA/runtime"
umask 077
mkdir -p "$RUN"
sha() { if command -v shasum >/dev/null; then shasum -a 256 "$1"; else sha256sum "$1"; fi | cut -d' ' -f1; }
LOCK="$(sha tools/dist/requirements.txt)"
export UV_PYTHON_INSTALL_DIR="$RUN/python" UV_CACHE_DIR="$RUN/cache" UV_NO_CONFIG=1 UV_LINK_MODE=copy
if [ "$(cat "$RUN/ready" 2>/dev/null || true)" != "$LOCK" ]; then
  echo "İlk hazırlık yapılıyor, birkaç dakika sürebilir. / First-time setup, this can take a few minutes. / Amadekariya yekem, dibe ku çend deqeyan bidome."
  trap 'echo; echo "Hazırlık tamamlanamadı. İnternetini denetleyip yeniden aç. / Setup failed. Check your internet and open again. / Amadekarî temam nebû. Înternetê kontrol bike û dîsa veke."' ERR
  curl --proto '=https' --tlsv1.2 -fsSL "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$TARGET.tar.gz" -o "$RUN/uv.tar.gz"
  if [ "$(sha "$RUN/uv.tar.gz")" != "$SUM" ]; then echo "SHA-256 uyuşmadı / mismatch"; rm -f "$RUN/uv.tar.gz"; false; fi
  tar -xzf "$RUN/uv.tar.gz" -C "$RUN" --strip-components 1
  "$RUN/uv" venv --quiet --clear --managed-python --python 3.13 "$RUN/venv"
  "$RUN/uv" pip sync --quiet --python "$RUN/venv/bin/python" --require-hashes --only-binary :all: --find-links tools/dist/wheels tools/dist/requirements.txt
  rm -rf "$RUN/cache" "$RUN/uv.tar.gz"
  printf %s "$LOCK" > "$RUN/ready"
  trap - ERR
fi
export PYTHONDONTWRITEBYTECODE=1
exec "$RUN/venv/bin/python" app/main.py
