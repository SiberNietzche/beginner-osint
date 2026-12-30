#!/bin/bash
# Linux paketleri: bash tools/dist/linux/build.sh CIKTI_KLASORU SURUM   (Ubuntu 22.04 x86_64; eski glibc daha çok sistemde çalışır)
set -euo pipefail
src="$(cd "$(dirname "$0")/../../.." && pwd)"; out="$1"; version="$2"
work=/tmp/bosint-build   # kişisel yol içermeyen klasör
rm -rf "$work"; mkdir -p "$work/src"; cd "$work"
(cd "$src" && tar --exclude=__pycache__ -cf - app engine tools LICENSE* README.md THIRD_PARTY_NOTICES.txt consensus_gui.spec kilavuz) | tar -C src --warning=no-timestamp -xf -
sum=b03e572f010bea94a4a52d42671ba72981e12894f71576181a1d26ff68546da7
curl -fsSL https://github.com/astral-sh/uv/releases/download/0.11.15/uv-x86_64-unknown-linux-gnu.tar.gz -o uv.tgz
echo "$sum  uv.tgz" | sha256sum -c --quiet; tar -xzf uv.tgz --strip-components 1
export UV_PYTHON_INSTALL_DIR="$work/python" UV_CACHE_DIR="$work/cache" UV_NO_CONFIG=1
./uv venv -q --managed-python --python 3.13 venv
./uv pip sync -q --python venv/bin/python --require-hashes --only-binary :all: --find-links src/tools/dist/wheels src/tools/dist/requirements.txt
./uv pip install -q --python venv/bin/python pyinstaller==6.22.3 patchelf==0.17.2.4
# Masaüstü kitaplıkları kurulmadan indirilir ve pakete eklenir.
mkdir -p debs libs; (cd debs && apt-get download -q libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-util1 libxcb-xinerama0 libxcb-xkb1 libxcb-dri3-0 libxkbcommon-x11-0 libxkbcommon0 libxkbfile1 libnss3 libnspr4 libasound2 libxdamage1 libxrandr2 libxtst6 libxcomposite1 >/dev/null)
for d in debs/*.deb; do dpkg-deb -x "$d" libs; done
export LD_LIBRARY_PATH="$work/libs/usr/lib/x86_64-linux-gnu:$work/libs/usr/lib/x86_64-linux-gnu/nss"
cd src; ../venv/bin/python -m PyInstaller --noconfirm --log-level WARN --distpath ../dist --workpath ../build consensus_gui.spec 2>&1 | grep -vE "Hidden import|lextab|yacctab" || true
app="$work/dist/BeginnerOSINT"; test -x "$app/BeginnerOSINT"
# Tarayıcı işlemi ayrı bir programdır; birlikte verilen kitaplıkları yalnızca Qt6/lib içinde arar.
qt="$app/_internal/PyQt6/Qt6/lib"
find "$work/libs" -name "*.so*" -print0 | while IFS= read -r -d '' lib; do
  name="$(basename "$lib")"; [ -e "$qt/$name" ] && [ ! -L "$qt/$name" ] && continue
  rm -f "$app/_internal/$name" "$qt/$name"; cp -L "$lib" "$qt/$name"; chmod 755 "$qt/$name"
  "$work/venv/bin/patchelf" --set-rpath '$ORIGIN' "$qt/$name"; ln -s "PyQt6/Qt6/lib/$name" "$app/_internal/$name"
done
cp -r kilavuz "$app/"; cp tools/dist/icon.png tools/dist/NASIL-ACILIR.txt "$app/"
chmod -R u+rwX,go+rX,go-w "$app"
mkdir -p "$out"
install -m 755 tools/dist/linux/kur.sh "$app/kur.sh"
tar -C "$work/dist" --owner=0 --group=0 -czf "$out/BeginnerOSINT-$version-linux-x64.tar.gz" BeginnerOSINT
rm "$app/kur.sh"
root="$work/deb"; mkdir -p "$root/opt" "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/applications" "$root/usr/share/icons/hicolor/256x256/apps"
mv "$app" "$root/opt/beginner-osint"
ln -s /opt/beginner-osint/BeginnerOSINT "$root/usr/bin/beginner-osint"
cp tools/dist/icon.png "$root/usr/share/icons/hicolor/256x256/apps/beginner-osint.png"
printf '[Desktop Entry]\nType=Application\nName=Beginner OSINT\nExec=/opt/beginner-osint/BeginnerOSINT\nIcon=beginner-osint\nCategories=Utility;Network;\nTerminal=false\n' > "$root/usr/share/applications/beginner-osint.desktop"
# Tarayıcı koruması (sandbox) kapatılmaz; Ubuntu 24.04+ için programa bu izni veren profil kurulur.
printf 'abi <abi/4.0>,\ninclude <tunables/global>\nprofile beginner-osint /opt/beginner-osint/** flags=(unconfined) {\n  userns,\n}\n' > "$root/opt/beginner-osint/apparmor-profile"
cat > "$root/DEBIAN/control" <<C
Package: beginner-osint
Version: $version
Architecture: amd64
Maintainer: Beginner OSINT <https://x.com/seyfi_polat21>
Section: net
Priority: optional
Installed-Size: $(du -sk "$root/opt" | cut -f1)
Depends: libc6 (>= 2.35), libegl1, libgl1, libfontconfig1, libdbus-1-3, libx11-6, xdg-utils, fonts-dejavu-core
Homepage: https://cybergah.com/tr/
Description: Open source research tool (Türkçe, English, Kurdî)
 Unofficial interface for the Consensus OSINT engine. GPL-3.0-or-later.
C
cat > "$root/DEBIAN/postinst" <<'C'
#!/bin/sh
set -e
if [ -e /etc/apparmor.d/abi/4.0 ]; then
  cp /opt/beginner-osint/apparmor-profile /etc/apparmor.d/beginner-osint
  apparmor_parser -r /etc/apparmor.d/beginner-osint 2>/dev/null || true
fi
C
cat > "$root/DEBIAN/postrm" <<'C'
#!/bin/sh
set -e
if [ "$1" = remove ] || [ "$1" = purge ]; then
  apparmor_parser -R /etc/apparmor.d/beginner-osint 2>/dev/null || true
  rm -f /etc/apparmor.d/beginner-osint
fi
C
chmod 755 "$root/DEBIAN/postinst" "$root/DEBIAN/postrm"; chmod -R go-w "$root"
dpkg-deb --root-owner-group -Zxz --build "$root" "$out/beginner-osint_${version}_amd64.deb" >/dev/null
ls -la "$out"
