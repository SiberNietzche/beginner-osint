import os, sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
import insight  # noqa: E402
from consensus_osint.core.models import Finding  # noqa: E402

NOW = datetime(2026, 12, 28, tzinfo=timezone.utc)


def hit(site, url, status="found", category="social", **extra):
    return Finding("ada", "username", site, site.lower(), status, url=url, category=category, extra=extra)


class Tests(unittest.TestCase):
    def test_canonical(self):
        same = [("https://www.x.com/@Ada/", "http://twitter.com/ada?ref=1"), ("https://m.youtube.com/@ada", "https://youtube.com/@Ada/"),
                ("https://l.instagram.com/?u=https%3A%2F%2Fgithub.com%2FAda", "https://github.com/ada?tab=repositories"),
                ("https://mastodon.social/users/ada", "https://mastodon.social/@ada"), ("https://tr.linkedin.com/in/ada", "https://www.linkedin.com/in/ada/"),
                ("https://reddit.com/u/ada", "https://old.reddit.com/user/Ada"), ("https://t.me/s/ada", "https://telegram.me/ada")]
        for a, b in same:
            self.assertEqual(insight.canonical(a)["key"], insight.canonical(b)["key"], (a, b))
        for a, b in (("https://youtube.com/watch?v=a", "https://youtube.com/watch?v=b"), ("https://youtube.com/channel/UCa", "https://youtube.com/channel/UCA"),
                     ("https://facebook.com/profile.php?id=1", "https://facebook.com/profile.php?id=2")):
            self.assertNotEqual(insight.canonical(a)["key"], insight.canonical(b)["key"])
        for bad in ("javascript:alert(1)", "https://u:p@site.com/", "https://site.com:abc/", "http://[bozuk", "", None, "ftp://a.b/c"):
            self.assertIsNone(insight.canonical(bad), bad)
        self.assertTrue(insight.canonical("https://bit.ly/AbC")["opaque"])
        self.assertIsNone(insight.canonical("https://site.com/login")["handle"])

    def test_links_and_leads(self):
        rows = [hit("GitHub", "https://github.com/ada", links=["https://x.com/ada", "https://bit.ly/zz"], website="ada.dev"),
                hit("X", "https://x.com/ada", website="https://ada.github.io"), hit("Steam", "https://steamcommunity.com/id/ada", links=["https://github.com/ada/"]),
                hit("Yok", "https://yok.com/ada", status="not_found", links=["https://github.com/ada"])]
        r = insight.analyze(rows, NOW)
        self.assertEqual([(p["kind"], p["a"], p["b"]) for p in r["pairs"]], [("mutual", 0, 1), ("claim", 2, 0)])
        self.assertEqual([(x["url"], x["from"]) for x in r["leads"]], [("https://ada.dev", [0])])
        self.assertEqual(rows[0].extra["mutual_links"], ["https://x.com/ada"])
        before = {k: list(v) for k, v in rows[0].extra.items() if k in insight.REPORT_KEYS}
        insight.analyze(rows, NOW)  # yinelenince birikmez
        self.assertEqual(before, {k: v for k, v in rows[0].extra.items() if k in insight.REPORT_KEYS})
        rows[1].extra["_analyst_review"] = {"decision": "unrelated"}
        self.assertEqual([p["kind"] for p in insight.analyze(rows, NOW)["pairs"]], ["claim"])
        self.assertNotIn("mutual_links", rows[0].extra)

    def test_names(self):
        for a, b in (("Ayşe Yılmaz", "ayse yilmaz"), ("Mehmet Kaya", "Memo Kaya"), ("A. Yılmaz", "Ayşe Yılmaz"), ("Ada", "Ece"), ("Ada", "Ada Lovelace"),
                     ("ada99 x", "Ece Kaya"), ("Ада Л", "Ece Kaya"), ("Dr. Ada Kaya", "Ada Kaya"), ("", "Ada Kaya")):
            self.assertIsNone(insight.compare_names(a, b), (a, b))
        self.assertEqual(insight.compare_names("Ayşe Yılmaz", "Can Demir"), "major")
        self.assertEqual(insight.compare_names("Ayşe Yılmaz", "Can Yılmaz"), "minor")

    def test_countries(self):
        for text, want in (("İstanbul", {"TR"}), ("Türkiye", {"TR"}), ("Berlin, Almanya", {"DE"}), ("🇹🇷", {"TR"}), ("TR", {"TR"}), ("CA", set()),
                           ("Paris, TX", set()), ("Londra", {"GB"}), ("internet", set()), ("Ankara / Berlin", {"TR", "DE"})):
            self.assertEqual(insight.countries(text), want, text)

    def test_conflicts_need_a_link(self):
        rows = [hit("A", "https://a.com/ada", fullname="Ayşe Yılmaz", location="İzmir"), hit("B", "https://b.com/ada", name="Can Demir", location="Berlin")]
        self.assertEqual(insight.analyze(rows, NOW)["conflicts"], [])  # yalnızca aynı kullanıcı adı bağ sayılmaz
        for f in rows:
            f.extra["_analyst_review"] = {"decision": "relevant"}
        self.assertEqual([(c["field"], c["severity"]) for c in insight.analyze(rows, NOW)["conflicts"]], [("name", "major"), ("location", "minor")])

    def test_dates(self):
        self.assertEqual(insight.parse_date("1700000000")[2], "2023-11-14")
        self.assertEqual(insight.parse_date(1700000000000)[2], "2023-11-14")
        self.assertEqual(insight.parse_date("2020-05-01T23:30:00-05:00")[2], "2020-05-02")
        for bad in ("dün", "", None, True, "2020-13-01", "12", {"a": 1}, "9" * 13):
            self.assertIsNone(insight.parse_date(bad), bad)
        rows = [hit("GitHub", "https://github.com/ada", created_at="2001-01-01T00:00:00Z"), hit("X", "https://x.com/ada", created_at="2030-01-01"),
                hit("Reddit", "https://reddit.com/user/ada", created_at="2020", last_seen="2019-01-01"), hit("LinkedIn", "https://linkedin.com/in/ada", created_at="2018-01-01"),
                hit("LeakCheck", "https://leakcheck.io", category="breach", sources=[{"name": "LinkedIn.com", "date": "2012-05"}, {"name": "Z", "date": None}])]
        r = insight.analyze(rows, NOW)
        self.assertEqual(sorted(f["i"][0] for f in r["flags"]), [0, 1, 2, 3])
        self.assertEqual(r["events"][0]["date"], "2001-01-01")
        fine = [hit("GitHub", "https://github.com/ada", created_at="2015-01-01", last_activity="2015-01-01T05:00:00Z")]
        self.assertEqual(insight.analyze(fine, NOW)["flags"], [])

    def test_strange_values_do_not_break(self):
        rows = [hit("A", None, links=5, website={"a": ["https://b.com/ada"]}, similar_image_on=["B"]), hit("B", "https://b.com/ada", links=None, name=["x"], created_at=[1])]
        insight.analyze(rows, NOW)
        insight.analyze([], NOW)


if __name__ == "__main__":
    unittest.main()
