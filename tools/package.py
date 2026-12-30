"""Dağıtım paketleri: python tools/package.py SURUM [aranacak-kisisel-sozcuk ...]

dagitim/ altına Windows, macOS ve kaynak (GPL) ZIP'lerini, bir de SHA256SUMS.txt yazar. Linux paketleri önceden
tools/dist/linux/build.sh ile aynı klasöre üretilmiş olmalı. Kullanıcı adı veya verilen bir sözcük
herhangi bir dosyada geçerse paket oluşturulmaz.
"""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT, OUT = Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent / "dagitim"
SOURCE = ("app", "art", "engine", "kilavuz", "tests", "tools", "LICENSE", "LICENSE-Lattice-Apache-2.0.txt", "LICENSE-Maigret.txt",
          "README.md", "THIRD_PARTY_NOTICES.txt", "build.ps1", "consensus_gui.spec")
version, words = sys.argv[1], [Path.home().name, *sys.argv[2:]]
private = re.compile(b"|".join(re.escape(w.encode(c)) for w in words for c in ("utf-8", "utf-16-le")), re.I)


def walk(top):
    return [top] if top.is_file() else sorted(f for f in top.rglob("*") if f.is_file())


program, dist = ROOT / "dist" / "BeginnerOSINT", ROOT / "tools" / "dist"
howto, command = dist / "NASIL-ACILIR.txt", dist / "mac" / "Beginner OSINT.command"
RUNTIME = [n for n in SOURCE if n not in ("art", "tests", "tools", "build.ps1", "consensus_gui.spec")]


def tree(names, top):
    return [(f, Path(top) / f.relative_to(ROOT)) for name in names for f in walk(ROOT / name) if "__pycache__" not in f.parts]


packages = {
    f"BeginnerOSINT-{version}-windows.zip": [(f, f.relative_to(program.parent)) for f in walk(program) if f.name != howto.name]
    + [(howto, Path("BeginnerOSINT") / howto.name)],
    f"BeginnerOSINT-{version}-macos.zip": [(command, Path("BeginnerOSINT-macOS") / command.name), (howto, Path("BeginnerOSINT-macOS") / howto.name)]
    + tree([*RUNTIME, "tools/dist/requirements.txt", "tools/dist/wheels"], "BeginnerOSINT-macOS"),
    f"BeginnerOSINT-{version}-kaynak.zip": tree(SOURCE, f"BeginnerOSINT-{version}-kaynak")}
linux = [OUT / f"beginner-osint_{version}_amd64.deb", OUT / f"BeginnerOSINT-{version}-linux-x64.tar.gz"]
leaks = [str(f) for files in packages.values() for f, _ in files if private.search(f.read_bytes()) or private.search(str(_).encode())]
if leaks:
    raise SystemExit("Kişisel iz bulundu, paket oluşturulmadı:\n" + "\n".join(leaks[:30]))
OUT.mkdir(exist_ok=True)
sums = []
for name, files in packages.items():
    with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for file, inside in files:
            info = zipfile.ZipInfo.from_file(file, inside)
            info.create_system, info.compress_type = 3, zipfile.ZIP_DEFLATED  # Mac ve Linux çalıştırma iznini görsün
            info.external_attr = (0o100755 if file.suffix in (".command", ".sh") else 0o100644) << 16
            z.writestr(info, file.read_bytes(), compresslevel=6)
    digest = hashlib.sha256((OUT / name).read_bytes()).hexdigest()
    sums.append(f"{digest}  {name}\n")
    print(name, len(files), "dosya", (OUT / name).stat().st_size >> 20, "MB")
for file in linux:  # tools/dist/linux/build.sh üretir
    if file.exists():
        sums.append(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.name}\n")
        print(file.name, file.stat().st_size >> 20, "MB")
    else:
        print("EKSİK:", file.name)
(OUT / "SHA256SUMS.txt").write_text("".join(sums), encoding="utf-8", newline="\n")
