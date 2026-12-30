import os, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
sys.stdout.reconfigure(encoding="utf-8")
import catalog  # noqa: E402

P = catalog.load()


class Tests(unittest.TestCase):
    def test_every_check_has_one_platform(self):
        ids = [(k, i) for k, p in P.items() for i in p["ids"]]
        self.assertGreater(len(ids), 12000)
        self.assertEqual(len(ids), len({i for _, i in ids}), "bir kontrol iki platformda")

    def test_telegram_only(self):
        ids, adult = catalog.resolve({"telegram"}, None)
        self.assertEqual(ids, {"telegram", "fragment", "us-user-finance-fragment"})
        self.assertFalse(adult)

    def test_lookalikes_stay_out(self):
        for key, bad in (("x", "1x"), ("steam", "gipsysteam"), ("discord", "community-mediawiki-wiki-discorddungeons-me"),
                         ("twitch", "community-discourse-discuss-dev-twitch-com"), ("kick", "songkick")):
            self.assertNotIn(bad, P[key]["ids"])

    def test_categories(self):
        self.assertLessEqual({p["cat"] for p in P.values()}, {c for c, _ in catalog.CATEGORIES})
        ids, adult = catalog.resolve(set(), "adult")
        self.assertTrue(adult and ids)
        self.assertEqual(catalog.resolve({"yok"}, None)[0], set())

    def test_wide_sites_only_when_asked(self):
        wide = {i for p in P.values() for i in p["ids"] if i.startswith(catalog.WIDE_PREFIX)}
        self.assertTrue(wide)
        cat = max(dict(catalog.CATEGORIES), key=lambda c: sum(p["wide"] for p in P.values() if p["cat"] == c))
        self.assertFalse(catalog.resolve(set(), cat)[0] & wide)
        self.assertTrue(catalog.resolve(set(), cat, True)[0] & wide)
        self.assertFalse(wide & P["telegram"]["ids"])


if __name__ == "__main__":
    from collections import Counter
    for k in catalog.FEATURED:
        print(k, P[k]["username"], P[k]["email"], P[k]["phone"], sorted(P[k]["ids"])[:7])
    print(len(P), Counter(p["cat"] for p in P.values()))
    unittest.main()
