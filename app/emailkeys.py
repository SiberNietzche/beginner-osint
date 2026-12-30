"""E-posta adresini üç açık dizinde arar: keys.openpgp.org, Ubuntu anahtar sunucusu ve ORCID. Hesap ve anahtar istemez.

Adres sahibine bildirim gitmez. Kaynak seçimi ve okuma yöntemi Lattice projesinden (Apache-2.0) uyarlanmıştır.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import quote, unquote

LIMIT = 2_000_000


def read_keys(text, email):
    """HKP dizin yanıtında ("pub:" ve "uid:" satırları) tam olarak bu adresi taşıyan anahtarlar."""
    keys, current, email = [], None, email.lower()
    for line in text.splitlines()[:4000]:
        cells = line.split(":")
        if cells[0] == "pub" and len(cells) > 1:
            created = cells[4] if len(cells) > 4 else ""
            current = {"fingerprint": cells[1].upper() if re.fullmatch(r"[0-9A-Fa-f]{16,64}", cells[1]) else "",
                       "created": datetime.fromtimestamp(int(created), timezone.utc).strftime("%Y-%m-%d") if re.fullmatch(r"\d{6,10}", created) else "",
                       "revoked": len(cells) > 6 and "r" in cells[6], "names": [], "others": [], "match": False}
            keys.append(current)
        elif cells[0] == "uid" and current and len(cells) > 1:
            uid = unquote(cells[1])[:160]
            address = re.search(r"<([^<>\s]+@[^<>\s]+)>", uid)
            address = (address[1] if address else uid.strip()).lower()
            name = uid.split("<")[0].strip()
            if address == email:
                current["match"] = True
                if name:
                    current["names"].append(name)
            elif "@" in address:
                current["others"].append(address)
    return [k for k in keys if k["match"]][:10]


def _get(session, url, accept="*/*"):
    reply = session.get(url, headers={"Accept": accept}, timeout=20)
    if len(reply.content) > LIMIT:
        raise OSError("yanıt çok büyük")
    return reply.status_code, reply.text


def _key_server(session, email, name, address, page, exact):
    status, text = _get(session, f"{address}/pks/lookup?op=index&options=mr{exact}&search={quote(email, safe='')}")
    if status == 404 and re.search(r"not found|no key", text, re.I):
        return {"site": name, "status": "not_found"}
    if status != 200 or not re.search(r"^(info|pub):", text, re.M):
        return {"site": name, "status": "rate_limited" if status == 429 else "error", "error": f"HTTP {status}"}
    keys = read_keys(text, email)
    if not keys:
        return {"site": name, "status": "not_found"}
    unique = lambda values: list(dict.fromkeys(v for v in values if v))  # noqa: E731
    dates = sorted(unique(k["created"] for k in keys))
    fields = {"fullname": ", ".join(unique(n for k in keys for n in k["names"])[:5]), "pgp_created": dates[0] if dates else "",
              "pgp_fingerprint": unique(k["fingerprint"] for k in keys), "other_addresses": unique(a for k in keys for a in k["others"])[:15],
              "pgp_revoked": all(k["revoked"] for k in keys) or None}
    return {"site": name, "status": "found", "url": page + quote(email, safe=""), "fields": {k: v for k, v in fields.items() if v}}


def openpgp(session, email):
    out = _key_server(session, email, "keys.openpgp.org", "https://keys.openpgp.org", "https://keys.openpgp.org/search?q=", "")
    if out["status"] == "found":
        out["fields"]["source_note"] = "Bu sunucu adresi yalnızca sahibi e-postayla onayladıysa listeler."
    return out


def ubuntu(session, email):
    out = _key_server(session, email, "Ubuntu anahtar sunucusu", "https://keyserver.ubuntu.com",
                      "https://keyserver.ubuntu.com/pks/lookup?op=index&search=", "&exact=on")
    if out["status"] == "found":
        out["weak"] = True
        out["fields"]["source_note"] = "Bu sunucu adresi doğrulamaz. Herkes başkasının adıyla ve adresiyle anahtar yükleyebilir."
    return out


def orcid(session, email):
    status, text = _get(session, "https://pub.orcid.org/v3.0/expanded-search/?rows=10&q=" + quote(f'email:"{email}"', safe=""), "application/json")
    data = json.loads(text) if status == 200 else None
    if not isinstance(data, dict) or "num-found" not in data:
        return {"site": "ORCID", "status": "rate_limited" if status == 429 else "error", "error": f"HTTP {status}"}
    rows = [r for r in data.get("expanded-result") or [] if isinstance(r, dict) and re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", str(r.get("orcid-id")))]
    if not rows:
        return {"site": "ORCID", "status": "not_found"}
    first = rows[0]
    fields = {"fullname": " ".join(str(first[k]) for k in ("given-names", "family-names") if first.get(k)),
              "institutions": [str(x) for x in first.get("institution-name") or []][:10],
              "other_records": ["https://orcid.org/" + r["orcid-id"] for r in rows[1:]],
              "source_note": "Araştırmacı bu adresi ORCID kaydında herkese açık yapmış."}
    return {"site": "ORCID", "status": "found", "url": "https://orcid.org/" + first["orcid-id"], "fields": {k: v for k, v in fields.items() if v}}


def search(email, proxy=None):
    """Her kaynak için bir sonuç; yanıt vermeyen kaynak "yok" değil "hata" sayılır."""
    from curl_cffi import requests

    def ask(source):
        try:
            with requests.Session(headers={"User-Agent": "BeginnerOSINT"}, proxy=proxy, trust_env=False) as session:
                return source[1](session, email.strip())
        except (OSError, ValueError) as exc:  # curl_cffi hataları OSError türündendir
            return {"site": source[0], "status": "error", "error": "timeout" if "timed out" in str(exc).lower() else "connection failed"}
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(ask, (("keys.openpgp.org", openpgp), ("Ubuntu anahtar sunucusu", ubuntu), ("ORCID", orcid))))
