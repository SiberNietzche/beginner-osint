# Motor PYZ'ye gömülmez: _internal/engine altında durur ve güncelleyici tarafından geçersiz kılınabilir.
import compileall
import os
import py_compile
import re
import sys
from importlib import metadata
from PyInstaller.utils.hooks import collect_all, collect_delvewheel_libs_directory, copy_metadata
from packaging.requirements import Requirement

ENGINE = "consensus-osint"

# Önbellekler (.pyc) derleyenin klasör yolunu, dolayısıyla kullanıcı adını içerir; yolu çıkarılmış olarak yeniden üretilir.
compileall.compile_dir("engine", force=True, quiet=1, workers=4, stripdir=os.path.abspath("engine"),
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
datas = [("app/ui", "ui"), ("engine", "engine"), ("app/wide.json", "."), ("LICENSE", "."), ("LICENSE-Maigret.txt", "."), ("LICENSE-Lattice-Apache-2.0.txt", "."), ("THIRD_PARTY_NOTICES.txt", "."), ("README.md", ".")]
binaries, hidden = [], []

# Motorun bütün bağımlılıkları eksiksiz alınır; yeni motor sürümleri başka alt modülleri kullanabilir.
pending, seen = [(ENGINE, ("", "modules", "pdf"))], set()
while pending:
    name, extras = pending.pop()
    key = name.lower().replace("_", "-")
    if key in seen:
        continue
    seen.add(key)
    for line in metadata.requires(name) or []:
        need = Requirement(line)
        if need.marker is None or any(need.marker.evaluate({"extra": e}) for e in extras):
            pending.append((need.name, ("", *need.extras)))
owners = {}
for module, dists in metadata.packages_distributions().items():
    for dist in dists:
        owners.setdefault(dist.lower().replace("_", "-"), []).append(module)
for key in sorted(seen - {ENGINE}):
    datas += copy_metadata(key)
    for module in owners.get(key, []):
        if "/" in module or module.endswith(".libs"):
            continue
        d, b, h = collect_all(module, filter_submodules=lambda n: ".tests" not in n and ".testing" not in n)
        datas += d; binaries += b; hidden += h + [module]
if sys.platform == "win32":
    datas, binaries = collect_delvewheel_libs_directory("curl_cffi", datas=datas, binaries=binaries)

skip = {"antigravity", "this", "idlelib", "turtledemo", "turtle", "tkinter", "lib2to3", "test", "ensurepip"}
hidden += [m for m in sys.stdlib_module_names if not m.startswith("_") and m not in skip]
hidden += ["worker", "shell", "i18n", "updater", "paths", "catalog", "enrich", "phonecard", "cases", "telegram", "insight", "emailkeys", "netinfo", "iptext", "bs4", "lxml.etree", "PIL.Image", "packaging.requirements", "email.mime.text", "email.mime.multipart",
           "concurrent.futures.thread", "concurrent.futures.process", "xml.etree.ElementTree", "xml.sax.saxutils",
           "http.cookiejar", "http.cookies", "http.server", "importlib.resources", "logging.handlers",
           "multiprocessing.connection", "unittest.mock", "urllib.robotparser", "html.parser", "html.entities"]

if sys.platform.startswith("linux"):
    hidden += ["webview.platforms.qt", "qtpy", "PyQt6.QtWebEngineCore", "PyQt6.QtWebEngineWidgets", "PyQt6.QtWebChannel", "PyQt6.QtNetwork", "PyQt6.QtPrintSupport"]
# GHSA-rr9w-vmjp-9cg9: Pillow 13.0.0 ImageMath çökme açığı; düzeltilmiş sürüm yok ve program bu modülü kullanmıyor.
UNUSED = ["PIL.ImageMath", "PIL._imagingmath"]
binaries = [b for b in binaries if "_imagingmath" not in b[0]]
datas = [d for d in datas if "ImageMath" not in d[0] and "_imagingmath" not in d[0]]
hidden = [h for h in hidden if h not in UNUSED]

a = Analysis(["app/main.py"], pathex=["app"], datas=datas, binaries=binaries, hiddenimports=sorted(set(hidden)),
             excludes=[*UNUSED, "consensus_osint", "tkinter", "test", "idlelib", "PyInstaller"])
if sys.platform.startswith("linux"):  # Qt'nin kullanılmayan parçaları paketi iki katına çıkarıyordu
    needless = re.compile(r"Qt6/qml/|platformthemes/libqgtk3|libgtk-3|libgdk-3|devtools_resources|(lib)?Qt6?(Quick3D|QuickControls|QuickDialogs|QuickTemplates|QuickTest|QuickTimeline|"
                          r"QuickVector|QuickParticles|QuickShapes|QuickLayouts|QuickEffects|Multimedia|SpatialAudio|ShaderTools|RemoteObjects|Sensors|SerialPort|TextToSpeech|Test\b|"
                          r"StateMachine|WebEngineQuick|PositioningQuick|WebChannelQuick|Pdf|Designer|Help|Bluetooth|Nfc|Sql)|Qt6/translations/(?!qtwebengine_locales/(en-US|en-GB|tr)\.pak)")
    a.binaries = [b for b in a.binaries if not needless.search(b[0])]
    a.datas = [d for d in a.datas if not needless.search(d[0])]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="BeginnerOSINT", console=False, icon="app/icon.ico", upx=False)
COLLECT(exe, a.binaries, a.datas, name="BeginnerOSINT", upx=False)
