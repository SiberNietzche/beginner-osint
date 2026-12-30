import asyncio, io, os, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
import enrich  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

PAGE = """<title>x</title><meta property="og:title" content="Ada (@ada)"><meta property="og:description" content="12 takipçi">
<meta property="og:image" content="/a.png"><a rel="me" href="https://ornek.org/ada">b</a><a rel="me" href="https://site.com/baska">c</a>
<a href="https://baska.net/reklam">d</a><script type="application/ld+json">{"@type":"ProfilePage","mainEntity":{"@type":"Person",
"name":"Ada L","alternateName":"ada","sameAs":["https://a.dev/ada"]}}</script>
<script type="application/ld+json">{"@type":"Organization","name":"Site AŞ","sameAs":["https://x.com/site"]}</script>
<script type="application/ld+json">{bozuk</script>"""


def picture(seed, size=(200, 200), fmt="PNG"):
    im = Image.new("RGB", (200, 200), "white")
    d = ImageDraw.Draw(im)
    for i in range(9):
        x, y = (seed * 37 + i * 61) % 170, (seed * 53 + i * 29) % 170
        d.ellipse((x, y, x + 60, y + 45), fill=((i * 27) % 255,) * 3)
    b = io.BytesIO()
    im.resize(size).save(b, fmt)
    return b.getvalue()


class Tests(unittest.TestCase):
    def test_page(self):
        r = enrich.read_page(PAGE.encode(), "https://www.site.com/ada", "@Ada")
        self.assertEqual((r["page_title"], r["page_description"], r["_image"]), ("Ada (@ada)", "12 takipçi", "https://www.site.com/a.png"))
        self.assertEqual((r["fullname"], r["links"]), ("Ada L", ["https://a.dev/ada", "https://ornek.org/ada"]))

    def test_images(self):
        a, b, c = enrich.dhash(picture(1)), enrich.dhash(picture(1, (90, 90), "JPEG")), enrich.dhash(picture(5))
        self.assertLessEqual((a ^ b).bit_count(), enrich.SAME_IMAGE)
        self.assertGreater((a ^ c).bit_count(), enrich.SAME_IMAGE)
        flat = io.BytesIO()
        Image.new("RGB", (100, 100), "red").save(flat, "PNG")
        for bad in (flat.getvalue(), b"<svg/>", b"", picture(1)[:200]):
            self.assertIsNone(enrich.dhash(bad))

    def test_letter_avatars_are_ignored(self):
        from PIL import ImageFont
        for color in ("#c23b22", "#3ab0a2"):
            im = Image.new("RGB", (240, 240), color)
            ImageDraw.Draw(im).text((70, 20), "N", fill="white", font=ImageFont.load_default(170))
            b = io.BytesIO()
            im.save(b, "PNG")
            self.assertIsNone(enrich.dhash(b.getvalue()))
        self.assertTrue(enrich.DEFAULT_IMAGE.search("https://a.b/letter_avatar_proxy/v4/letter/n/df788c/288.png"))

    def test_private_addresses_are_refused(self):
        async def go():
            plain, tor = enrich.Fetcher(), enrich.Fetcher("socks5h://127.0.0.1:9")
            bad = ["http://127.0.0.1/", "http://localhost/", "http://[::1]/", "http://192.168.1.1/", "http://169.254.169.254/x",
                   "file:///C:/x", "ftp://example.com/", "http://example.com:8080/", "http://user@10.0.0.1/"]
            out = [(u, await f.allowed(u)) for u in bad for f in (plain, tor)]
            await plain.close(); await tor.close()
            return [u for u, ok in out if ok]
        self.assertEqual(asyncio.run(go()), [])

    def test_existing_values_are_kept(self):
        extra = {"name": "Ada", "bio": "merhaba"}
        n = enrich._add(extra, {"fullname": "Başka", "bio": "yeni", "page_description": "Merhaba", "links": ["u"], "_image": "z"})
        self.assertEqual((n, extra), (1, {"name": "Ada", "bio": "merhaba", "links": ["u"]}))

    def test_tor_failure_never_falls_back(self):
        f = NS(effective_status=NS(value="found"), category="social", query_type="username", query="nasa", site="g",
               url="https://github.com/nasa", extra={})
        r = asyncio.run(enrich.deepen([f], "socks5h://127.0.0.1:9"))
        self.assertEqual((r["added"], f.extra), (0, {}))
        self.assertIn("error", enrich.archive("https://github.com/nasa", "socks5h://127.0.0.1:9"))

    def test_former_names(self):
        import json
        did = "did:plc:" + "a" * 24
        op = lambda name, day, **kw: {"operation": {"alsoKnownAs": ["at://" + name]}, "createdAt": day + "T00:00:00Z", **kw}  # noqa: E731
        pages = {
            "resolveHandle": {"did": did},
            "/log/audit": [op("ilk.bsky.social", "2023-04-12"), op("iptal.com", "2023-05-01", nullified=True), op("orta.com", "2024-01-02"),
                           op("orta.com", "2024-02-02"), op("ada.com", "2025-03-04")],
            "id/ada/ajaxaliases": [{"newname": "Ada", "timechanged": "May 7, 2019 @ 11:04pm"}, {"newname": "vipz", "timechanged": "Mar 3, 2011 @ 9:22pm"}]}

        class Fake:
            async def get(self, url, limit, headers=None):
                body = next((v for k, v in pages.items() if k in url), None)
                return (200, url, json.dumps(body).encode()) if body is not None else (500, url, b"")

        def names(url, title=""):
            return asyncio.run(enrich.former_names(Fake(), url, title)[1]())
        self.assertEqual(names("https://bsky.app/profile/ada.com"), ["orta.com (02.01.2024)", "ilk.bsky.social (12.04.2023)"])
        self.assertEqual(names("https://steamcommunity.com/id/ada/", title="Steam Community :: Ada"), ["vipz (03.03.2011)"])
        self.assertEqual(names("https://steamcommunity.com/id/ada"), ["vipz (03.03.2011)"])
        with self.assertRaises(OSError):  # okunamayan geçmiş boş geçmiş sayılmaz
            names("https://steamcommunity.com/id/yok")
        for url in ("https://github.com/ada", "https://bsky.app.kotu.com/profile/a", "https://steamcommunity.com/id/a/../../x"):
            self.assertIsNone(enrich.former_names(Fake(), url, ""))

    def test_archive_fallback(self):
        class Reply(NS):
            pass

        class Session:
            def __init__(self, answers, **kw):
                self.answers = answers

            def get(self, url, params, timeout):
                if "cdx" in url:
                    return Reply(status_code=429, text="")
                return Reply(status_code=200, text=self.answers(params["timestamp"]))
        import json
        from curl_cffi import requests
        real = requests.Session
        hit = lambda t: json.dumps({"archived_snapshots": {"closest": {"available": True, "status": "200", "timestamp": t + "0101000000"}}})  # noqa: E731
        try:
            requests.Session = lambda **kw: Session(lambda y: hit("2013" if y < "2014" else "2020"))
            r = enrich.archive("https://a.com/b")
            self.assertEqual((r["partial"], r["count"], r["first"], r["last"]), (True, 2, "01.01.2013", "01.01.2020"))
            requests.Session = lambda **kw: Session(lambda y: json.dumps({"archived_snapshots": {}, "error": {"code": "timeout"}}))
            self.assertIn("error", enrich.archive("https://a.com/b"))
            requests.Session = lambda **kw: Session(lambda y: json.dumps({"archived_snapshots": {}}))
            self.assertEqual(enrich.archive("https://a.com/b")["count"], 0)
        finally:
            requests.Session = real


if __name__ == "__main__":
    unittest.main()
