"""Vaka klasörleri: tarama sonuçları, kararlar, notlar ve saklanan kanıtlar yalnızca bu bilgisayarda durur.

vakalar/<kimlik>/vaka.json   bulguların tamamı
vakalar/<kimlik>/ozet.json   listede görünen kısa bilgi
vakalar/<kimlik>/kanit/<n>/  sayfa kopyası, ekran görüntüsü ve bilgi.json (SHA-256 özetleriyle)
"""
import hashlib
import json
import re
import secrets
import shutil
import time
from datetime import datetime

import paths

FORMAT = 1
ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}")


def folder(case_id):
    if not isinstance(case_id, str) or not ID.fullmatch(case_id):
        raise ValueError("Vaka bulunamadı")
    return paths.HOME / "vakalar" / case_id


def new_id():
    return time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def _write(path, data):
    """Yarım kalan yazma eski kaydı bozmasın."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def save(case_id, name, options, summary):
    from consensus_osint.core.models import as_json_safe

    place, now = folder(case_id), datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        created = json.loads((place / "ozet.json").read_text(encoding="utf-8"))["created"]
    except (OSError, ValueError, KeyError):
        created = now
    hits = [f for f in summary.findings if f.found and f.category not in ("analysis", "dorks")]
    decided = sum((f.extra.get("_analyst_review") or {}).get("decision", "unreviewed") != "unreviewed" for f in hits)
    _write(place / "vaka.json", {"format": FORMAT, "options": options, "queries": as_json_safe(summary.queries), "started": summary.started,
                                 "finished": summary.finished, "scan_options": as_json_safe(summary.options),
                                 "findings": [as_json_safe(f) for f in summary.findings]})
    meta = {"id": case_id, "name": name, "query": options["query"], "kind": options["kind"], "tor": bool(options.get("tor")), "created": created,
            "updated": now, "hits": len(hits), "decided": decided, "evidence": sum(len(f.extra.get("_evidence") or ()) for f in summary.findings)}
    _write(place / "ozet.json", meta)
    return meta


def load(case_id):
    """(seçenekler, özet) döndürür."""
    from consensus_osint.core.models import Finding, ScanSummary

    data = json.loads((folder(case_id) / "vaka.json").read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError("Bu vaka programın başka bir sürümüyle kaydedilmiş")
    summary = ScanSummary(queries=[tuple(q) if isinstance(q, list) else q for q in data["queries"]], started=data["started"],
                          finished=data["finished"], options=data["scan_options"])
    summary.findings = [Finding.from_dict(f) for f in data["findings"]]
    return data["options"], summary


def meta(case_id):
    return json.loads((folder(case_id) / "ozet.json").read_text(encoding="utf-8"))


def listing():
    out = []
    for file in (paths.HOME / "vakalar").glob("*/ozet.json"):
        try:
            if ID.fullmatch(file.parent.name) and (file.parent / "vaka.json").is_file():
                out.append({**json.loads(file.read_text(encoding="utf-8")), "id": file.parent.name})
        except (OSError, ValueError, TypeError):
            continue
    return sorted(out, key=lambda m: str(m.get("updated", "")), reverse=True)


def delete(case_id):
    shutil.rmtree(folder(case_id))


# ---- kanıt
def store_evidence(case_id, page):
    """page: requested, url, title, html, png (bayt veya None), method. Dosyaları yazar, kaydı döndürür."""
    root = folder(case_id) / "kanit"
    root.mkdir(parents=True, exist_ok=True)
    number = 1 + max((int(p.name) for p in root.iterdir() if p.name.isdigit()), default=0)
    place = root / str(number)
    place.mkdir()
    # .txt uzantısı: kopyaya çift tıklanınca yabancı sayfanın betikleri çalışmasın.
    files = {"sayfa.html.txt": page["html"].encode("utf-8", "replace")}
    if page.get("png"):
        files["ekran.png"] = page["png"]
    for name, data in files.items():
        (place / name).write_bytes(data)
    record = {"n": number, "requested": page["requested"], "url": page["url"], "title": page.get("title", "")[:300], "method": page["method"],
              "captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    (place / "bilgi.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def verify(case_id, record):
    """Dosyalar saklandığı andaki özetle aynı mı: True, False."""
    try:
        place = folder(case_id) / "kanit" / str(int(record["n"]))
        return all(hashlib.sha256((place / name).read_bytes()).hexdigest() == digest
                   for name, digest in record["sha256"].items() if name in ("sayfa.html.txt", "ekran.png"))
    except (OSError, KeyError, ValueError, TypeError):
        return False


def evidence_path(case_id, number, screenshot):
    place = folder(case_id) / "kanit" / str(int(number))
    return place / "ekran.png" if screenshot else place


def report_line(record):
    """Raporlarda görünen kanıt satırı."""
    return f"{record['captured_at']} | {record['url']} | " + ", ".join(f"{name} SHA-256 {digest}" for name, digest in record["sha256"].items())
