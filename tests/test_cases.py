"""Vaka kaydı, kanıt bütünlüğü ve Telegram sayfası okuma; ağ kullanmaz."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["CGUI_HOME"] = tempfile.mkdtemp()
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "engine")]
import cases  # noqa: E402
import telegram  # noqa: E402
from consensus_osint.core.models import Finding, ScanSummary, Status  # noqa: E402


def sample():
    finding = Finding("ayşe", "username", "Örnek", "ornek", Status.FOUND, url="https://ornek.test/ayşe", extra={"bio": "çğışöü 中文"})
    finding.extra["_analyst_review"] = {"decision": "relevant", "note": "not"}
    summary = ScanSummary(queries=[("ayşe", "username")], started=1.0, finished=2.0, options={"x": 1})
    summary.findings = [finding, Finding("ayşe", "username", "Yok", "yok", Status.NOT_FOUND)]
    return summary


class Cases(unittest.TestCase):
    def test_round_trip(self):
        case, options = cases.new_id(), {"query": "ayşe", "kind": "username", "tor": False}
        meta = cases.save(case, "Deneme", options, sample())
        self.assertEqual((meta["hits"], meta["decided"]), (1, 1))
        again, summary = cases.load(case)
        self.assertEqual(again, options)
        self.assertEqual([f.to_dict() for f in summary.findings], [f.to_dict() for f in sample_like(summary)])
        self.assertEqual(summary.findings[0].extra["bio"], "çğışöü 中文")
        self.assertEqual(summary.findings[0].extra["_analyst_review"]["note"], "not")
        self.assertEqual(summary.queries, [("ayşe", "username")])
        self.assertIn(case, [c["id"] for c in cases.listing()])
        cases.save(case, "Yeni ad", options, summary)
        self.assertEqual((cases.meta(case)["name"], cases.meta(case)["created"]), ("Yeni ad", meta["created"]))
        cases.delete(case)
        self.assertNotIn(case, [c["id"] for c in cases.listing()])

    def test_evidence_detects_change(self):
        case = cases.new_id()
        page = {"requested": "https://a.test", "url": "https://a.test/", "title": "t", "html": "<p>şu an</p>", "png": b"png", "method": "m"}
        first, second = cases.store_evidence(case, page), cases.store_evidence(case, {**page, "png": None})
        self.assertEqual((first["n"], second["n"]), (1, 2))
        self.assertTrue(cases.verify(case, first) and cases.verify(case, second))
        (cases.evidence_path(case, 1, False) / "sayfa.html.txt").write_text("değişti", encoding="utf-8")
        self.assertFalse(cases.verify(case, first))
        (cases.evidence_path(case, 2, False) / "sayfa.html.txt").unlink()
        self.assertFalse(cases.verify(case, second))

    def test_ids_cannot_leave_folder(self):
        for bad in ("", "..", "../x", "20261226-120000-abcdef/..", "C:\\x", None):
            with self.assertRaises(ValueError):
                cases.delete(bad)


def sample_like(summary):
    """Zaman damgaları her nesnede farklıdır; karşılaştırma için aynı zamanı taşır."""
    twin = sample().findings
    for a, b in zip(twin, summary.findings):
        a.ts = b.ts
    return twin


class Telegram(unittest.TestCase):
    def test_channel_names(self):
        for good in ("durov", "@durov", "t.me/durov", "https://t.me/s/durov?q=x", "https://telegram.me/durov/12"):
            self.assertEqual(telegram.channel_name(good), "durov")
        for bad in ("", "t.me/+abcdef", "https://evil.test/durov", "a b", "https://t.me/joinchat/abc", "../etc"):
            self.assertIsNone(telegram.channel_name(bad))

    def test_page(self):
        html = """<div class="tgme_channel_info_header_title"><span>Kanal</span></div><a class="tme_messages_more" data-before="7"></a>
        <div class="tgme_widget_message" data-post="kanal/9"><div class="tgme_widget_message_text js-message_text">bir<br>iki</div>
        <span class="tgme_widget_message_views">1K</span><time datetime="2026-01-02T03:04:05+00:00"></time></div>
        <div class="tgme_widget_message" data-post="javascript:x"></div>"""
        title, messages, before = telegram.read(html)
        self.assertEqual((title, before, len(messages)), ("Kanal", "7", 1))
        self.assertEqual(messages[0], {"id": 9, "url": "https://t.me/kanal/9", "text": "bir\niki", "date": "2026-01-02 03:04", "views": "1K"})


if __name__ == "__main__":
    unittest.main()
