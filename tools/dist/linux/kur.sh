#!/bin/sh
# Programı uygulama menüsüne ekler. / Adds the program to the application menu. / Bernameyê li menuya sepanan zêde dike.
# Klasörü taşırsan yeniden çalıştır. Yönetici parolası istemez.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
printf '[Desktop Entry]\nType=Application\nName=Beginner OSINT\nExec="%s/BeginnerOSINT"\nIcon=%s/icon.png\nCategories=Utility;Network;\nTerminal=false\n' "$here" "$here" > "$apps/beginner-osint.desktop"
echo "Hazır: uygulama menüsünde \"Beginner OSINT\". / Ready: see the application menu. / Amade ye: li menuya sepanan binêre."
if [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" = 1 ]; then
  echo "Bu sistemde .deb paketini kullan. / Use the .deb package on this system. / Li ser vê pergalê pakêta .deb bi kar bîne."
fi
