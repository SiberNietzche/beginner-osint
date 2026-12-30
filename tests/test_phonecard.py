import sys, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "app")]
import phonecard  # noqa: E402

N = "+90 312 555 01 00"  # uydurma örnek


class Tests(unittest.TestCase):
    def test_structured_page(self):
        html = '''<title>İletişim</title><script type="application/ld+json">{"@graph":[{"@type":"Pharmacy","name":"Örnek Eczanesi",
        "telephone":"0312 555 0100","address":{"streetAddress":"Deneme Cd. 5","addressLocality":"Ankara"}},
        {"@type":"Person","name":"Başka Biri","telephone":"0312 555 0199"}]}</script><p>x</p>'''
        f = phonecard.read_page(html, "https://www.ornek.com/i", N)["fields"]
        self.assertEqual((f["published_name"], f["published_address"]), ("Örnek Eczanesi", "Deneme Cd. 5, Ankara"))
        self.assertNotIn("Başka", str(f))

    def test_plain_page_takes_only_the_matching_block(self):
        html = '''<body><div class=k><h3>Bir Kişi</h3><p>Tel: 0312 555 01 99</p></div>
        <div class=k><h3>Örnek Kırtasiye</h3><address>Deneme Sk. 3</address><p>Tel: (0312) 555-01-00</p></div></body>'''
        f = phonecard.read_page(html, "https://ornek.com", N)["fields"]
        self.assertEqual((f["published_name"], f["published_address"]), ("Örnek Kırtasiye", "Deneme Sk. 3"))
        self.assertNotIn("Bir Kişi", str(f))

    def test_split_and_tel_link(self):
        self.assertIn("fields", phonecard.read_page("<p><span>0312</span> <span>555</span> <b>01 00</b></p>", "https://a.com", N))
        self.assertIn("fields", phonecard.read_page('<a href="tel:+903125550100">Ara</a>', "https://a.com", N))

    def test_refusals(self):
        page = "<p>0312 555 01 00 Biri</p>"
        for url in ("https://www.google.com.tr/search?q=1", "https://yandex.com/search", "https://www.truecaller.com/search/tr/1", "https://getcontact.com/x"):
            self.assertIn("error", phonecard.read_page(page, url, N), url)
        self.assertIn("error", phonecard.read_page("<p>90312555010012 1 0312 555 01 001</p>", "https://a.com", N))

    def test_only_public_places(self):
        base = {"type": "node", "id": 1, "lat": 1.0, "lon": 2.0}
        self.assertIsNone(phonecard.place({**base, "tags": {"name": "Ev", "building": "house", "phone": N}}))
        self.assertEqual(phonecard.place({**base, "tags": {"name": "A", "shop": "books", "phone": N}})["name"], "A")

    def test_timeout_is_not_reported_as_missing(self):
        with mock.patch.object(phonecard, "_ask", side_effect=[[], None]):
            self.assertIn("error", phonecard.businesses(N))
        with mock.patch.object(phonecard, "_ask", side_effect=[[], []]):
            self.assertEqual(phonecard.businesses(N), {"places": []})

    def test_accounts_only_from_the_same_block(self):
        html = '''<body><nav><a href="https://instagram.com/sitenin_kendisi">x</a>''' + "<p>dolgu metni</p>" * 60 + '''</nav>
        <div><h3>Örnek Usta</h3><p>0312 555 01 00</p><a href="https://www.instagram.com/ornek.usta/?hl=tr">i</a>
        <a href="https://www.facebook.com/sharer.php?u=1">s</a><a href="https://t.me/ornekusta">t</a><a href="javascript:x">j</a></div></body>'''
        self.assertEqual(phonecard.read_page(html, "https://a.com", N)["fields"]["linked_accounts"],
                         ["https://www.instagram.com/ornek.usta", "https://t.me/ornekusta"])

    def test_dead_proxy_never_goes_direct(self):
        self.assertIn("error", phonecard.businesses(N, "socks5h://127.0.0.1:9"))


if __name__ == "__main__":
    unittest.main()
