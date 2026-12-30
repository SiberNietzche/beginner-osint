"""Python tarafındaki metinlerin çevirisi. Sözlük arayüzle ortaktır: ui/lang.js."""
import json
import re

import paths

LANGS = ("tr", "en", "ku")
_table = None


def _load():
    global _table
    if _table is None:
        text = (paths.UI / "lang.js").read_text(encoding="utf-8")
        rows = json.loads(re.search(r"const LANG_PATTERNS = (\[.*?\n\]);", text, re.S)[1])
        exact = {r[0]: r for r in rows if not re.search(r"\{\d\}", r[0])}
        patterns = [(re.compile("([\\s\\S]*?)".join(map(re.escape, re.split(r"\{\d\}", r[0])))), r) for r in rows if r[0] not in exact]
        _table = exact, patterns
    return _table


def tr(text, lang):
    """Bilinmeyen metni aynen döndürür; sitelerden gelen veri değişmez."""
    if lang not in ("en", "ku") or not isinstance(text, str) or not text:
        return text
    exact, patterns = _load()
    column = LANGS.index(lang)
    if text in exact:
        return exact[text][column]
    if len(text) < 1500:
        for pattern, row in patterns:
            match = pattern.fullmatch(text)
            if match:
                values = [tr(v, lang) for v in match.groups()]
                return re.sub(r"\{(\d)\}", lambda m: values[int(m[1])], row[column])
    return text


def for_report(summary, lang):
    """Rapora giren program notlarını çevirir; özgün bulgular değişmez, kopya döner."""
    if lang not in ("en", "ku"):
        return summary
    import copy

    def turn(value):
        if isinstance(value, list):
            return [turn(v) for v in value]
        return "\n".join(tr(line, lang) for line in value.split("\n")) if isinstance(value, str) else value
    summary = copy.copy(summary)
    findings = []
    for finding in summary.findings:
        finding = copy.copy(finding)
        finding.extra = {k: turn(v) if str(k).endswith("_note") else v for k, v in finding.extra.items()}
        finding.error = tr(finding.error, lang)
        findings.append(finding)
    summary.findings = findings
    return summary
