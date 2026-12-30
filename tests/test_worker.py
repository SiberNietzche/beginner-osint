import os, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
import gzip  # noqa: E402
import httpx  # noqa: E402
import worker  # noqa: E402
from consensus_osint.core import username_checker as checker  # noqa: E402

PAGE = ('<title>Telegram: View @{0}</title><meta property="og:title" content="Baska Ad">'
        '<meta property="al:ios:url" content="tg://resolve?domain={0}"><div class="tgme_page_title">Baska Ad</div>')


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with cls.assertRaises(cls(), httpx.DecodingError):  # hata motorda hâlâ var mı
            httpx.Response(200, text="merhaba", headers={"content-encoding": "gzip"}).text
        assert not checker.profile_names_query(PAGE.format("ornek_ad"), "ornek_ad")
        worker.decoded_responses()
        worker.telegram_identity()

    def test_text_is_not_decoded_twice(self):
        r = httpx.Response(200, text="merhaba", headers={"content-encoding": "gzip", "x-a": "1"})
        self.assertEqual((r.text, r.headers["x-a"]), ("merhaba", "1"))

    def test_real_compressed_body_still_decodes(self):
        r = httpx.Response(200, content=gzip.compress(b"merhaba"), headers={"content-encoding": "gzip"})
        self.assertEqual(r.text, "merhaba")

    def test_telegram(self):
        page, names = PAGE.format("Ornek_Ad"), checker.profile_names_query
        self.assertTrue(names(page, "ornek_ad"))
        self.assertFalse(names(page, "ornek"))
        self.assertFalse(names(page, "ornek_ad2"))
        self.assertFalse(names(page.replace("tgme_page_title", "x"), "ornek_ad"))

    def test_pdf_with_missing_glyphs(self):
        from consensus_osint.core import reports
        from consensus_osint.core.models import Finding, ScanSummary
        s = ScanSummary(queries=[("nasa", "username")], findings=[Finding("nasa", "username", "Örnek", "ornek", "found",
                        url="https://example.com/nasa", extra={"bio": "nasa的个人资料 \U0001f680 ğüşİ"})])
        path, original = Path(tempfile.mkdtemp()) / "r.pdf", reports._clean_text
        with self.assertRaises(ValueError):  # hata motorda hâlâ var mı
            reports.save_report(s, path, "pdf")
        _, missing = worker.save_pdf(reports.save_report, s, path, False)
        self.assertGreaterEqual(missing, 1)  # sayı sistemdeki yazı tipine bağlı
        self.assertEqual(path.read_bytes()[:4], b"%PDF")
        self.assertIs(reports._clean_text, original)


if __name__ == "__main__":
    unittest.main()
