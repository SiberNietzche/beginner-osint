"""Maigret'in (MIT) güncel listesinden, motorda olmayan ve sınamayı geçen siteleri app/wide.json dosyasına yazar.

    python tools/build_wide.py check VERI.json KAYIT.jsonl [parça/toplam] [en_fazla]
    python tools/build_wide.py write VERI.json KAYIT.jsonl...

Bir site ancak bilinen bir hesabı "bulundu", iki uydurma adı da "yok" derse listeye girer.
Sınama, programın taramada kullandığı motor koduyla yapılır. Yarıda kalırsa kaldığı yerden sürer.
"""
import asyncio
import json
import os
import random
import re
import string
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
sys.stdout.reconfigure(encoding="utf-8")
import catalog  # noqa: E402
import worker  # noqa: E402
from consensus_osint.core.http import Http  # noqa: E402
from consensus_osint.core.sitesdb import Site, SiteDB  # noqa: E402
from consensus_osint.core.username_checker import check_site  # noqa: E402

LISTS = ("presenseStrs", "absenceStrs")


def convert(name, raw, engines):
    if raw.get("engine") == "phpBB/Search":  # arama sayfası sahibini göstermez; pilotta 67 sitenin hiçbiri geçmedi
        return None
    engine = engines.get(raw.get("engine") or "", {}).get("site", {})
    s = {**raw, **{k: v for k, v in engine.items() if not isinstance(v, (list, dict))}}
    for key in LISTS:
        s[key] = [x for x in [*(raw.get(key) or []), *(engine.get(key) or [])] if isinstance(x, str) and x]
    s["errors"] = {**(engine.get("errors") or {}), **(raw.get("errors") or {})}
    if (raw.get("type", "username") != "username" or raw.get("disabled") or s.get("checkType") not in ("message", "status_code")
            or s.get("requestMethod", "GET").upper() != "GET" or s.get("protocol") or s.get("similarSearch")
            or any(k in s for k in ("requestPayload", "activation", "requestHeadOnly")) or not s.get("url")):
        return None
    main = (s.get("urlMain") or "").rstrip("/")

    def fill(url):
        return url and url.replace("{urlMain}", main).replace("{urlSubpath}", s.get("urlSubpath") or "")
    url, probe = fill(s["url"]), fill(s.get("urlProbe"))
    host = catalog.host_of(url) or catalog.host_of(main)
    if not re.match(r"https?://", url) or "{username}" not in url or not re.search(r"\.[a-z][a-z0-9-]+$", host):
        return None
    tags = [t for t in s.get("tags") or [] if isinstance(t, str)]
    detect = {"type": s["checkType"], "found_status": [200] if s["checkType"] == "status_code" else None,
              "missing_status": [404] if s["checkType"] == "status_code" else None,
              "found_strings": s["presenseStrs"], "missing_strings": s["absenceStrs"]}
    row = {"id": "genis-" + re.sub(r"[^a-z0-9]+", "-", (name + "-" + host).lower()).strip("-"), "name": name, "url": url,
           "url_main": main or "https://" + host, "url_probe": probe, "detect": detect, "tags": tags,
           "category": next((t for t in tags if len(t) > 2), "forum" if raw.get("engine") else "misc"),
           "nsfw": bool({"nsfw", "porn", "adult", "erotic"} & set(tags)), "regex_check": s.get("regexCheck"),
           "headers": {k: v for k, v in (s.get("headers") or {}).items() if isinstance(v, str)},
           "fail_flags": s["errors"], "ignore_403": bool(s.get("ignore403")), "engine": raw.get("engine"),
           "sources": ["maigret"], "detect_source": "maigret"}
    try:
        Site.from_dict(row)
    except TypeError:
        return None
    return row


def candidates(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    known = set()
    for s in SiteDB.load().select(id_type="username", include_nsfw=True, include_disabled=True):
        known |= {catalog.host_of(s.url), catalog.host_of(s.url_main)}  # motorun bilerek kapattıkları da dışarıda
    from consensus_osint.core.modules import all_modules
    known |= {catalog.host_of(m.url_main) for m in all_modules()} | {d for _, _, ds, _ in catalog.FEATURED.values() for d in ds}
    out, hosts = [], set()
    for name, raw in data["sites"].items():
        row = convert(name, raw, data["engines"])
        host = row and catalog.host_of(row["url"])
        if row and raw.get("usernameClaimed") and host not in known and host not in hosts:
            hosts.add(host)
            out.append((row, str(raw["usernameClaimed"])))
    return out


def invented():
    return random.choice(string.ascii_lowercase) + "".join(random.choices(string.ascii_lowercase + string.digits, k=11))


async def check(path, record, part="0/1", most=None):
    index, count = map(int, part.split("/"))
    todo = [x for i, x in enumerate(candidates(path)) if i % count == index]
    record = Path(record)
    done = {json.loads(line)["id"] for line in record.read_text(encoding="utf-8").splitlines()} if record.exists() else set()
    todo = [x for x in todo if x[0]["id"] not in done]
    random.Random(1).shuffle(todo)
    todo = todo[:int(most)] if most else todo
    worker.decoded_responses()
    http, gate = Http(timeout=12, retries=0, per_host=1, max_connections=60), asyncio.Semaphore(45)
    with record.open("a", encoding="utf-8") as log:
        async def one(row, claimed):
            async with gate:
                site, seen = Site.from_dict(row), []
                for name, want in ((claimed, "found"), (invented(), "not_found"), (invented(), "not_found")):
                    try:
                        seen.append((await check_site(site, name, http, extract=False)).status.value)
                    except Exception as exc:  # noqa: BLE001
                        seen.append(type(exc).__name__)
                    if seen[-1] != want:
                        break
                log.write(json.dumps({"id": row["id"], "seen": seen, "ok": seen == ["found", "not_found", "not_found"]}) + "\n")
                log.flush()
        await asyncio.gather(*(one(*x) for x in todo))
    await http.aclose()


def write(path, records):
    good = {r["id"] for f in records for r in map(json.loads, Path(f).read_text(encoding="utf-8").splitlines()) if r["ok"]}
    rows = sorted((row for row, _ in candidates(path) if row["id"] in good), key=lambda r: r["id"])
    target = ROOT / "app" / "wide.json"
    target.write_text(json.dumps({"source": "https://github.com/soxoj/maigret (MIT, Copyright (c) 2020-2026 Soxoj)", "sites": rows},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(rows), "site,", target.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        asyncio.run(check(*sys.argv[2:]))
    else:
        write(sys.argv[2], sys.argv[3:])
