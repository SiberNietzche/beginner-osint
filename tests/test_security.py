"""Pencere adres kuralları, yerel ağ koruması ve Hakkında bağlantıları. python tests/test_security.py"""
import asyncio
import http.server
import re
import sys
import threading
from pathlib import Path
from unittest import mock

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import shell  # noqa: E402

shell.prepare()  # programdaki gibi ilk iş
import enrich  # noqa: E402
import main  # noqa: E402
import paths  # noqa: E402
import updater  # noqa: E402

assert paths.DEFAULTS["auto"] is False  # yeni kullanıcıda kendiliğinden güncelleme kapalı

HOME = "http://127.0.0.1:4000/"
BAD = ("file:///C:/Windows/win.ini", "file://sunucu/paylasim/x", r"\\sunucu\paylasim", "ms-settings:", "javascript:alert(1)", "data:text/html,x", "")
for url in (*BAD, "https://example.com/", "http://127.0.0.1:40001/", "http://127.0.0.1:4000.example.com/"):
    assert not shell.may_open(url, True, HOME), url
assert shell.may_open(HOME + "index.html", True, HOME) and not shell.may_open(HOME, True, None)
for url in BAD:
    assert not shell.may_open(url, False, HOME), url
assert shell.may_open("https://example.com/a", False, HOME)

with mock.patch.object(main.webbrowser, "open") as opened:
    for url in (*BAD, "https://a b", "https://example.com\n", None, 5):
        main.Api.open_url(None, url)
    assert not opened.called
    links = re.findall(r'data-link="([^"]+)"', (ROOT / "app/ui/index.html").read_text(encoding="utf-8"))
    assert len(links) == 8 and all(u.startswith("https://") for u in links)
    for url in links:
        main.Api.open_url(None, url)
    assert [c.args[0] for c in opened.call_args_list] == links


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"gizli")

    def log_message(self, *_):
        pass


async def rebinding():
    """Denetim adı genel sanıyor, bağlantı ise yerel makineye gidiyor: yanıt okunmamalı."""
    server = http.server.HTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    fetcher = enrich.Fetcher()
    try:
        assert (await fetcher.get(url, 1000))[0] == 0  # olağan denetim
        with mock.patch.object(fetcher, "allowed", mock.AsyncMock(return_value=True)):
            assert await fetcher.get(url, 1000) == (0, url, b"")
            with mock.patch.object(enrich, "_global", lambda address: True):  # korumayı kaldırınca okunuyor: sınama gerçek
                assert (await fetcher.get(url, 1000))[2] == b"gizli"
        status, _, body = await fetcher.get("https://example.com/", 5000)  # gerçek site etkilenmiyor
        assert status == 200 and body, status
    finally:
        await fetcher.close()
        server.shutdown()

asyncio.run(rebinding())
assert updater.latest()["version"]  # güncelleme denetimi sertifikayla bağlanabiliyor
print("BAŞARILI")
