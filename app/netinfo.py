"""IP adresi ve alan adı için herkese açık kayıtlar. Hedefe bağlanmaz, kapı taramaz, anahtar istemez.

Kaynaklar: RDAP (IANA'nın yönlendirdiği resmî kayıt kurumu), dns.google, RIPEstat, ipwho.is, urlscan.io, AlienVault OTX, crt.sh.
Kaynak seçimi Lattice projesinin (Apache-2.0) ip-domain modülünden uyarlanmıştır.
"""
import ipaddress
import json
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

from catalog import base_domain

LIMIT = 12_000_000
EVENTS = {"registration": "Kayıt tarihi", "last changed": "Son değişiklik", "expiration": "Bitiş tarihi"}


def parse(text):
    """("ip" | "net" | "domain", değer) veya None. Bağlantı, e-posta ve ornek[.]com yazılışlarını da anlar."""
    text = re.sub(r"\[\.\]|\(\.\)|\[dot\]", ".", str(text).strip(), flags=re.I)
    text = re.sub(r"^hxxp", "http", text, flags=re.I)
    try:
        if "://" in text:
            text = urlsplit(text).hostname or ""
        elif re.fullmatch(r"[^\s@/]+@[^\s@/]+", text):
            text = text.split("@")[1]
        elif re.fullmatch(r"[0-9a-fA-F:.]+/\d{1,3}", text):
            return "net", ipaddress.ip_network(text, strict=False)
    except ValueError:
        return None
    text = text.split("/")[0] if text.count(":") < 2 else text
    text = re.sub(r"^([^:]+):\d+$", r"\1", text).strip("[].").lower()
    try:
        return "ip", ipaddress.ip_address(text)
    except ValueError:
        pass
    try:
        name = text.encode("idna").decode("ascii")
    except UnicodeError:
        return None
    if len(name) > 253 or not re.fullmatch(r"([a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9])?\.)+(?!\d+$)[a-z0-9-]{2,63}", name):
        return None
    return "domain", name


class Source:
    def __init__(self, proxy):
        self.proxy = proxy

    def json(self, url, accept="application/json", missing=()):
        """missing: "kayıt yok" anlamına gelen durum kodları; o zaman None döner."""
        from curl_cffi import requests

        with requests.Session(headers={"User-Agent": "BeginnerOSINT", "Accept": accept}, proxy=self.proxy, trust_env=False) as session:
            reply = session.get(url, timeout=20, max_redirects=4)
        if reply.status_code in missing:
            return None
        if reply.status_code != 200 or len(reply.content) > LIMIT:
            raise OSError("istek sınırı" if reply.status_code == 429 else f"HTTP {reply.status_code}")
        return json.loads(reply.content)

    def dns(self, name, kind):
        data = self.json(f"https://dns.google/resolve?name={quote(name, safe='')}&type={kind}")
        if data.get("Status") not in (0, 3):
            raise OSError("DNS yanıt vermedi")
        number = {"A": 1, "NS": 2, "PTR": 12, "MX": 15, "TXT": 16, "AAAA": 28}[kind]
        return [str(a["data"]).strip('"').rstrip(".") for a in data.get("Answer") or [] if a.get("type") == number]


# ---- RDAP
def service(bootstrap, matches):
    """IANA listesinden bu kaynağın resmî RDAP adresi; en dar eşleşme kazanır."""
    best = (-1, None)
    for keys, urls in bootstrap["services"]:
        for key in keys:
            size = matches(key)
            if size is not None and size > best[0]:
                best = (size, next((u for u in urls if u.startswith("https://")), None))
    return best[1]


def _card(entity):
    values = {}
    for row in (entity.get("vcardArray") or [None, []])[1]:
        if len(row) > 3 and isinstance(row[3], str) and row[3]:
            values.setdefault(row[0], row[3])
    return values


def _entities(node, depth=0):
    for entity in (node.get("entities") or [])[:40] if depth < 4 else ():
        yield entity
        yield from _entities(entity, depth + 1)


def read_rdap(data):
    """Kurum bilgisi. Kişi iletişim bilgisi alınmaz; yalnızca kayıtlı kurum ve kötüye kullanım bildirimi adresi."""
    rows, entities = [], list(_entities(data))

    def of(role):
        return [e for e in entities if role in (e.get("roles") or [])]
    if data.get("startAddress"):
        rows.append(["Adres aralığı", f"{data['startAddress']} - {data.get('endAddress', '')}"])
    rows += [["Ağ adı", data.get("name") if data.get("startAddress") else None], ["Kayıtlı ülke", data.get("country")]]
    owners = [_card(e).get("fn") for e in of("registrant") if _card(e).get("kind", "org") != "individual"]
    rows.append(["Kayıtlı kurum", ", ".join(dict.fromkeys(o for o in owners if o))])
    rows.append(["Kayıt şirketi", ", ".join(dict.fromkeys(_card(e)["fn"] for e in of("registrar") if _card(e).get("fn")))])
    for event in data.get("events") or []:
        if event.get("eventAction") in EVENTS:
            rows.append([EVENTS[event["eventAction"]], str(event.get("eventDate"))[:10]])
    rows.append(["Kötüye kullanım adresi", ", ".join(dict.fromkeys(_card(e)["email"] for e in of("abuse") if _card(e).get("email")))])
    rows.append(["Ad sunucuları", ", ".join(str(n.get("ldhName", "")).lower() for n in data.get("nameservers") or [])])
    return [r for r in rows if r[1]]


def rdap(source, kind, value):
    if kind == "domain":
        name = base_domain(value)
        tld = name.rsplit(".", 1)[-1]
        address = service(source.json("https://data.iana.org/rdap/dns.json"), lambda k: 1 if k.lower() == tld else None)
        path = "domain/" + name
    else:
        network = ipaddress.ip_network(value)

        def matches(key):
            block = ipaddress.ip_network(key)
            return block.prefixlen if network.subnet_of(block) else None
        address = service(source.json(f"https://data.iana.org/rdap/ipv{network.version}.json"), matches)
        path = "ip/" + (str(value) if kind == "net" else str(network.network_address))
    if not address:
        return {"note": "Bu uzantının kayıt kurumu açık RDAP hizmeti sunmuyor." if kind == "domain" else "Bu aralığın kayıt kurumu bulunamadı."}
    data = source.json(address.rstrip("/") + "/" + path, "application/rdap+json, application/json", missing=(404,))
    return {"rows": read_rdap(data)} if data else {"note": "Kayıt kurumunda bu ad kayıtlı değil."}


# ---- IP
def routing(source, ip):
    data = source.json("https://stat.ripe.net/data/network-info/data.json?resource=" + quote(str(ip), safe=""))["data"]
    rows = [["Duyurulan ağ", data.get("prefix")]]
    for number in (data.get("asns") or [])[:3]:
        holder = source.json(f"https://stat.ripe.net/data/as-overview/data.json?resource=AS{int(number)}")["data"].get("holder")
        rows.append(["Ağı işleten", f"AS{number} {holder or ''}".strip()])
    rows = [r for r in rows if r[1]]
    return {"rows": rows} if rows else {"note": "Bu adres şu an internette duyurulmuyor."}


def location(source, ip):
    data = source.json("https://ipwho.is/" + quote(str(ip), safe=":"))
    if not data.get("success"):
        raise OSError("yanıt vermedi")
    link = data.get("connection") or {}
    rows = [["Ülke", data.get("country")], ["Bölge", data.get("region")], ["Şehir", data.get("city")], ["İnternet sağlayıcısı", link.get("isp")],
            ["Kurum", link.get("org")], ["Saat dilimi", (data.get("timezone") or {}).get("id")]]
    return {"rows": [r for r in rows if r[1]], "note": "Yaklaşık ağ konumudur. Kişinin veya cihazın yerini göstermez, başka bir şehri gösterebilir."}


def reverse(source, ip):
    names = source.dns(ip.reverse_pointer, "PTR")
    return {"rows": [["Ters DNS adı", n] for n in names[:10]]} if names else {"note": "Ters DNS kaydı yok."}


# ---- alan adı
def records(source, name):
    apex = base_domain(name)
    asks = [("IPv4 adresi", name, "A"), ("IPv6 adresi", name, "AAAA"), ("E-posta sunucusu", apex, "MX"), ("Ad sunucusu", apex, "NS"),
            ("SPF", apex, "TXT"), ("DMARC", "_dmarc." + apex, "TXT")]
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda a: source.dns(a[1], a[2]), asks))
    rows = []
    for (title, _, _), values in zip(asks, answers):
        if title in ("SPF", "DMARC"):
            values = [v for v in values if v.lower().startswith("v=" + ("spf1" if title == "SPF" else "dmarc1"))]
        if title == "E-posta sunucusu":  # "0 ." alan adının e-posta almadığını bildirir
            values = ["Bu alan adı e-posta kabul etmiyor" if re.fullmatch(r"0\s*\.?\s*", v) else v for v in values]
        rows += [[title, v[:300]] for v in sorted(values)[:10]]
    return {"rows": rows, "ips": answers[0][:4]} if rows else {"note": "Bu ad için DNS kaydı yok."}


def certificates(source, name):
    apex = base_domain(name)
    rows = source.json("https://crt.sh/?output=json&q=" + quote("%." + apex, safe=""))
    names = {n.strip().lower().removeprefix("*.") for r in rows for n in str(r.get("name_value", "")).splitlines()}
    names = sorted(n for n in names if n == apex or n.endswith("." + apex))
    if not names:
        return {"note": "Yayımlanmış sertifika kaydı yok."}
    return {"list": names[:200], "note": f"Sertifikalarda geçen {len(names)} ad" + (", ilk 200 tanesi" if len(names) > 200 else "") + ". Bazıları artık kullanılmıyor olabilir."}


# ---- ortak
def scans(source, kind, value):
    query = f'page.ip:"{value}"' if kind == "ip" else f"domain:{value}"
    data = source.json("https://urlscan.io/api/v1/search/?size=10&q=" + quote(query, safe=""))
    rows = [[str(r["task"].get("time"))[:10], str((r.get("page") or {}).get("url") or r["task"].get("url"))[:200]] for r in data.get("results") or [] if r.get("task")]
    rows = [list(r) for r in dict.fromkeys(map(tuple, rows))]
    return {"rows": rows, "note": "Başkalarının daha önce yaptığı herkese açık taramalar."} if rows else {"note": "Herkese açık tarama kaydı yok."}


def threats(source, kind, value):
    section = "domain" if kind == "domain" else f"IPv{value.version}"
    data = source.json(f"https://otx.alienvault.com/api/v1/indicators/{section}/{quote(str(value), safe=':')}/general")
    info = data.get("pulse_info") or {}
    count = info.get("count") or 0
    if not count:
        return {"note": "Tehdit listelerinde kayıt yok. Bu, güvenli olduğunu kanıtlamaz."}
    # Liste adları gösterilmez: kullanıcılar yazar ve gerçek kişilere yönelik doğrulanmamış suçlamalar içerebilir.
    return {"rows": [["Geçtiği liste sayısı", f"{count} veya daha fazla" if count >= 50 else str(count)]],
            "note": "Listeleri kullanıcılar hazırlar ve doğrulanmaz. Bilinen büyük hizmetler de yanlışlıkla girebilir."}


def lookup(text, proxy=None, source=None):
    """{"title", "kind", "sections": [{"title", "rows" | "list" | "note" | "error"}], "links"} veya {"error"}."""
    found = parse(text)
    if not found:
        return {"error": "Bir IP adresi, ağ aralığı veya alan adı yaz. Örnek: 8.8.8.8, 8.8.8.0/24 veya ornek.com"}
    kind, value = found
    if kind != "domain" and not (value.is_global if kind == "ip" else value.network_address.is_global):
        return {"error": f"{value} yerel veya özel amaçlı bir adres. İnternette kaydı bulunmaz."}
    source = source or Source(proxy)
    if kind == "ip":
        jobs = [("Kayıt bilgisi (RDAP)", lambda: rdap(source, kind, value)), ("Ağ", lambda: routing(source, value)),
                ("Yaklaşık konum", lambda: location(source, value)), ("Ters DNS", lambda: reverse(source, value)),
                ("Tehdit kayıtları (OTX)", lambda: threats(source, kind, value)), ("Tarama kayıtları (urlscan)", lambda: scans(source, kind, value))]
    elif kind == "net":
        jobs = [("Kayıt bilgisi (RDAP)", lambda: rdap(source, kind, value))]
    else:
        jobs = [("DNS kayıtları", lambda: records(source, value)), ("Kayıt bilgisi (RDAP)", lambda: rdap(source, kind, value)),
                ("Alt alan adları (sertifika kayıtları)", lambda: certificates(source, value)),
                ("Tehdit kayıtları (OTX)", lambda: threats(source, kind, value)), ("Tarama kayıtları (urlscan)", lambda: scans(source, kind, value))]

    def run(job):
        title, call = job
        try:
            return {"title": title, **call()}
        except Exception as exc:  # noqa: BLE001 - tek kaynak bütün sonucu durdurmasın; "yok" sanılmaması için hata yazılır
            reason = str(exc) if re.match(r"HTTP \d|istek sınırı|DNS yanıt", str(exc)) else "bağlantı kurulamadı veya yanıt okunamadı"
            return {"title": title, "error": f"Bu kaynaktan yanıt alınamadı ({reason}). Kayıt yok anlamına gelmez."}
    with ThreadPoolExecutor(6) as pool:
        sections = list(pool.map(run, jobs))
    shown = quote(str(value), safe=":")
    links = [["Shodan", "https://www.shodan.io/" + ("host/" + shown if kind == "ip" else "search?query=" + quote(str(value), safe=""))],
             ["VirusTotal", "https://www.virustotal.com/gui/" + ("ip-address/" if kind == "ip" else "domain/") + shown]] if kind != "net" else []
    ips = next((s.pop("ips") for s in sections if "ips" in s), [])
    return {"title": str(value), "kind": kind, "sections": sections, "links": links, "ips": ips}
