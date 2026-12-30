"""Gerçek pencereyi açıp sürer (Windows, macOS, Linux): python tests/live_window.py [GORUNTU_KLASORU]"""
import json
import os
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
os.environ["CGUI_HOME"] = tempfile.mkdtemp(prefix="cgui-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import main  # noqa: E402
import shell  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
box, failed = [], []


class Api(main.Api):
    def __init__(self):
        super().__init__()
        box.append(self)


main.Api = Api


def check(name, ok, detail=""):
    print("TAMAM" if ok else "HATA ", name, detail, flush=True)
    if not ok:
        failed.append(name)


def until(test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if value := test():
                return value
        except Exception:  # noqa: BLE001 - sayfa henüz hazır değil
            pass
        time.sleep(.3)
    return None


def save(name, window):
    png = shell.screenshot(window)
    check(f"ekran görüntüsü: {name}", bool(png) and png[:4] == b"\x89PNG", len(png or b""))
    if OUT and png:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}.png").write_bytes(png)


def drive():
    api = until(lambda: box and box[0], 20)
    window = until(lambda: api._window, 20)
    js = window.run_js
    check("arayüz açıldı", until(lambda: js("!!(window.pywebview && pywebview.api.poll && document.querySelector('#terms').open)"), 60))
    home = js("location.href")
    check("otomatik güncelleme kapalı", js("document.querySelector('#auto').checked") is False)
    save("ilk-acilis", window)
    js("document.querySelector('#agree').click();document.querySelector('#accept').click();1")
    check("platform listesi", until(lambda: js("document.querySelectorAll('#platforms button').length"), 90))
    js("(()=>{const q=document.querySelector('#query');q.value='telegram';q.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#start').click();return 1})()")
    done = until(lambda: api._events is not None and js("/finished|bitti|qediya/i.test(document.querySelector('#state').textContent)"), 60)
    check("tarama", done, js("document.querySelector('#state').textContent"))
    save("sonuc", window)

    def stays(target):
        return js("location.href") == home and js("typeof pywebview.api.poll") == "function", target
    for url in ("https://example.com/", "file:///etc/hosts"):
        js(f"location.href={json.dumps(url)};1")
        time.sleep(1.5)
        check("ana pencere yerinde kaldı", *stays(url))
    js("window.open('https://example.com/');1")
    time.sleep(1)
    check("ana pencere yeni sekme açmadı", *stays(""))

    api._loaded.clear()
    check("inceleme penceresi", "error" not in api.preview("https://example.com/", "x") and api._loaded.wait(30))
    page = api._preview
    see = page.run_js
    check("yabancı sayfada program işlevi yok", see("Object.keys((window.pywebview||{}).api||{}).length") in (0, None))
    called = []
    api.accept_terms = lambda: called.append(1)
    see("""(()=>{try{webkit.messageHandlers.jsBridge.postMessage(JSON.stringify({funcName:'accept_terms',params:[],id:'1'}))}catch(e){}
           try{chrome.webview.postMessage(['accept_terms','[]','1'])}catch(e){} return 1})()""")
    time.sleep(1)
    check("yabancı sayfanın iletisi işlenmedi", not called)
    link = "(()=>{const a=document.createElement('a');a.href=%s;a.target=%s;document.body.append(a);a.click();window.open(a.href);return 1})()"
    for url in ("file:///etc/hosts", "smb://127.0.0.1/x"):
        for target in ("_blank", "_self"):
            see(link % (json.dumps(url), json.dumps(target)))
            time.sleep(1)
        check("inceleme penceresi yerel dosya açmadı", str(see("location.href")).startswith("https://example.com"), url)
    save("inceleme", page)
    answer = api.read_preview()
    check("sayfa okuma", answer == {"ok": True}, answer)
    see("location.href='https://www.iana.org/';1")
    check("olağan gezinme", until(lambda: "iana.org" in see("location.href"), 20))

    api.set_lang("ku")
    api.open_guide()
    guide = until(lambda: api._guide, 10)
    check("kılavuz", until(lambda: guide.run_js("document.querySelectorAll('section').length") == 24, 30), guide.run_js("document.title"))
    folder = Path(os.environ["CGUI_HOME"])
    for kind, ending in main.FORMATS.items():
        target = folder / ("rapor" + ending)
        api._command(c="export", fmt=kind, path=str(target), all=True, lang="ku")
        check("rapor " + kind, until(lambda: target.exists() and target.stat().st_size > 1000, 40))


def run():
    try:
        drive()
    except BaseException:  # noqa: BLE001
        traceback.print_exc()
        failed.append("beklenmedik hata")
    print("BAŞARILI" if not failed else f"BAŞARISIZ: {failed}", flush=True)
    if box:
        box[0]._end_worker()
    os._exit(1 if failed else 0)


shell.prepare()
threading.Thread(target=run, daemon=True).start()
main.gui()
print("Pencere beklenmedik biçimde kapandı", flush=True)
os._exit(1)
