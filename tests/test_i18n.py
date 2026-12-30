"""Çeviri sözlüğü: eksik anahtar, yer tutucu uyuşmazlığı ve Python kalıpları. python tests/test_i18n.py"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import catalog  # noqa: E402
import i18n  # noqa: E402

source = (ROOT / "app/ui/lang.js").read_text(encoding="utf-8")
rows, back = (json.loads(re.search(rf"const {n} = (\[.*?\n\]);", source, re.S)[1]) for n in ("LANG_ROWS", "LANG_PATTERNS"))
known, holes = {r[0] for r in rows}, lambda t: sorted(set(re.findall(r"\{\d\}", t)))
for row in rows + back:
    assert len(row) == 3 and all(row), row
    assert holes(row[0]) == holes(row[1]) == holes(row[2]), row
assert len(known) == len(rows), "yinelenen anahtar"

script = (ROOT / "app/ui/app.js").read_text(encoding="utf-8")
used = {m.replace("\\'", "'") for m in re.findall(r"\bT\('((?:[^'\\]|\\.)*)'\)", script)}
for text in re.findall(r"\bT`((?:[^`$]|\$\{(?:[^{}`]|\{[^{}]*\}|`[^`]*`)*\})*)`", script):
    parts, n = re.split(r"\$\{(?:[^{}`]|\{[^{}]*\}|`[^`]*`)*\}", text), 0
    used.add("".join(p if i == 0 else f"{{{i - 1}}}{p}" for i, p in enumerate(parts)))
used |= {name for _, name in catalog.CATEGORIES}
missing = {u for u in used if u not in known and u not in ("{0} UTC",)}
assert not missing, f"çevrilmemiş: {missing}"
assert len(used) > 230

# Python'daki kullanıcıya görünen hata metinleri sözlükte olmalı.
for name in ("main", "netinfo", "iptext", "phonecard", "telegram", "enrich", "cases", "updater"):
    code = (ROOT / f"app/{name}.py").read_text(encoding="utf-8")
    for text in re.findall(r'(?:"error": |UpdateError\(|ValueError\()"((?:[^"\\]|\\.)*)"', code):
        text = text.replace('\\"', '"')
        assert i18n.tr(text, "en") != text, f"{name}: {text}"

assert i18n.tr("Vaka kaydedilemedi: Vaka bulunamadı", "en") == "The case could not be saved: Case not found"
assert i18n.tr("5 kez, satır 3 - 9", "ku") == "5 caran, rêz 3 - 9"
for text in ("Diğer", "Oyun", "bir site metni", "", None):  # sitelerden gelen veri değişmez
    assert i18n.tr(text, "en") == text
assert i18n.tr("Vaka bulunamadı", "tr") == "Vaka bulunamadı"


class Item:
    def __init__(self, **values):
        self.__dict__.update(values)


note = "A: 2031-01-01 tarihi gelecekte."
one = Item(extra={"date_note": note, "bio": "yok"}, error=None)
changed = i18n.for_report(Item(findings=[one]), "en").findings[0]
assert changed.extra == {"date_note": "A: the date 2031-01-01 is in the future.", "bio": "yok"} and one.extra["date_note"] == note
print("BAŞARILI", len(rows), len(back), len(used))
