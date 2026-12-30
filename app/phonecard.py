"""Telefon numarası için kaynağı belli bilgiler: OpenStreetMap işletme kaydı ve kullanıcının açtığı sayfadaki yayın.

Kişi rehberi, sızdırılmış veri veya giriş kullanmaz. Bulunan her bilgi kaynağıyla birlikte verilir.
"""
import json
import re
from urllib.parse import urlparse

OVERPASS = "https://overpass-api.de/api/interpreter"
TAGS = ("phone", "contact:phone", "contact:mobile", "phone:mobile")
# Yalnızca herkese açık yerler: bunlardan biri olmayan kayıt (örneğin bir ev) gösterilmez.
PLACE = ("amenity", "shop", "office", "craft", "tourism", "healthcare", "leisure", "club", "historic", "public_transport", "aeroway",
         "railway", "man_made", "emergency", "industrial")
SEARCH_HOST = re.compile(r"(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com|yandex\.[a-z.]+|ya\.ru)$", re.I)
# Başkalarının telefon rehberinden toplanan adları gösteren hizmetler.
DIRECTORY_HOST = re.compile(r"(^|\.)(truecaller|getcontact|sync|callapp|eyecon-app|whocalld|numberbook)\.(com|me|app)$", re.I)

# Profil adresinden kullanıcı adı: (site, yol kalıbı)
PROFILE = [(re.compile(r"(^|\.)" + host + "$", re.I), re.compile(path, re.I)) for host, path in (
    (r"instagram\.com", r"^/([\w.]{2,30})/?$"), (r"(facebook|fb)\.com", r"^/([\w.]{4,50})/?$"), (r"(x|twitter)\.com", r"^/(\w{2,15})/?$"),
    (r"(t|telegram)\.me", r"^/(?:s/)?([a-z]\w{3,31})/?$"), (r"tiktok\.com", r"^/@([\w.]{2,24})/?$"), (r"youtube\.com", r"^/(?:@|user/|c/)([\w.\-]{3,40})/?$"),
    (r"linkedin\.com", r"^/(?:in|company)/([\w\-%.]{3,100})/?$"), (r"github\.com", r"^/([a-z\d\-]{1,39})/?$"), (r"threads\.(net|com)", r"^/@([\w.]{2,30})/?$"),
    (r"pinterest\.[a-z.]+", r"^/(\w{3,30})/?$"))]
RESERVED = {"share", "sharer", "sharer.php", "intent", "home", "login", "signup", "explore", "about", "help", "privacy", "terms", "pages", "groups",
            "watch", "search", "hashtag", "settings", "profile.php", "joinchat", "accounts", "marketplace", "features", "tr"}


def accounts(urls):
    """Verilen adreslerden yalnızca profil olanları, yinelenmeden döndürür."""
    out = {}
    for url in urls:
        try:
            parts = urlparse(str(url).strip())
            host = parts.hostname or ""
        except ValueError:
            continue
        for site, path in PROFILE if parts.scheme in ("http", "https") else ():
            found = path.match(parts.path) if site.search(host) else None
            if found and found[1].lower() not in RESERVED:
                out.setdefault(f"https://{host.lower()}{parts.path.rstrip('/')}", None)
    return list(out)[:12]


def parse(query):
    import phonenumbers

    try:
        number = phonenumbers.parse(query, None)
    except phonenumbers.NumberParseException:
        return None
    return number if phonenumbers.is_possible_number(number) else None


def spellings(number):
    """OSM'de sık görülen yazılışlar; tam eşleşme dizinli olduğundan hızlıdır."""
    import phonenumbers as p

    e164 = p.format_number(number, p.PhoneNumberFormat.E164)
    intl = p.format_number(number, p.PhoneNumberFormat.INTERNATIONAL)
    national = p.format_number(number, p.PhoneNumberFormat.NATIONAL)
    digits = re.sub(r"\D", "", national)
    code = f"+{number.country_code}"
    return list(dict.fromkeys([e164, intl, intl.replace(" ", "-"), intl.replace("-", " "), code + " " + e164[len(code):], national, digits,
                               national.replace("(", "").replace(")", "")]))


def digit_pattern(number, gap):
    digits = str(number.national_number)
    return gap.join(digits)


def _ask(session, body):
    response = session.post(OVERPASS, data={"data": body}, timeout=28)
    if response.status_code != 200:
        return None
    data = response.json()
    if "error" in str(data.get("remark", "")):  # sunucuda süre doldu; boş liste "kayıt yok" demek değildir
        return None
    return data.get("elements", [])


def place(element):
    """OSM kaydını rapor alanlarına çevirir; herkese açık bir yer değilse None."""
    tags = element.get("tags", {})
    kind = next((f"{k}: {tags[k]}" for k in PLACE if tags.get(k) and tags[k] != "no"), None)
    name = tags.get("name") or tags.get("operator") or tags.get("brand")
    if not kind or not name:
        return None
    street = " ".join(x for x in (tags.get("addr:street") or tags.get("addr:place"), tags.get("addr:housenumber")) if x)
    address = ", ".join(x for x in (tags.get("addr:full") or street, tags.get("addr:neighbourhood") or tags.get("addr:suburb"), tags.get("addr:postcode"),
                                    tags.get("addr:district"), tags.get("addr:city"), tags.get("addr:province")) if x)
    where = element.get("center") or element
    fields = {"published_name": name, "published_kind": kind, "published_address": address,
              "website": tags.get("website") or tags.get("contact:website"), "opening_hours": tags.get("opening_hours"),
              "map_position": f"{where['lat']:.5f}, {where['lon']:.5f}" if "lat" in where else None,
              "source_note": "© OpenStreetMap katkıda bulunanlar (ODbL)"}
    return {"name": name, "url": f"https://www.openstreetmap.org/{element['type']}/{element['id']}", "fields": {k: v for k, v in fields.items() if v}}


def businesses(query, proxy=None):
    """{"places": [...]} veya {"error": ...}. Önce hızlı tam eşleşme, bulunmazsa ülke içinde biçimden bağımsız arama."""
    import phonenumbers
    from curl_cffi import requests

    number = parse(query)
    if number is None:
        return {"error": "Numara çözümlenemedi"}
    session = requests.Session(headers={"User-Agent": "BeginnerOSINT"}, proxy=proxy, trust_env=False)
    exact = "".join(f'nwr["{tag}"="{text}"];' for tag in TAGS[:2] for text in spellings(number))
    region = phonenumbers.region_code_for_number(number)
    loose = r"(^|[^0-9])" + digit_pattern(number, "[^0-9;]*") + "([^0-9]|$)"
    bodies = [f"[out:json][timeout:12];({exact});out tags center 8;"]
    if region and len(region) == 2 and region.isalpha():
        bodies.append(f'[out:json][timeout:22];area["ISO3166-1"="{region}"][admin_level=2]->.a;('
                      + "".join(f'nwr["{tag}"~"{loose}"](area.a);' for tag in TAGS) + ");out tags center 8;")
    failed = False
    try:
        for body in bodies:
            try:
                elements = _ask(session, body)
            except (OSError, ValueError):  # curl_cffi hataları OSError türündendir
                elements = None
            if elements is None:
                failed = True
                continue
            places = [p for p in map(place, elements) if p]
            if places:
                return {"places": places}
    finally:
        session.close()
    return {"error": "OpenStreetMap yanıt vermedi veya süre doldu"} if failed else {"places": []}


def _walk(node, depth=0):
    if depth > 8:
        return
    if isinstance(node, list):
        for item in node[:200]:
            yield from _walk(item, depth + 1)
    elif isinstance(node, dict):
        yield node
        for value in node.values():
            if isinstance(value, (dict, list)):
                yield from _walk(value, depth + 1)


def _address(value):
    if isinstance(value, list):
        value = value[0] if value else None
    if isinstance(value, dict):
        country = value.get("addressCountry")
        parts = [value.get(k) for k in ("streetAddress", "postalCode", "addressLocality", "addressRegion")]
        parts.append(country.get("name") if isinstance(country, dict) else country)
        value = ", ".join(str(p) for p in parts if p)
    return " ".join(value.split())[:300] if isinstance(value, str) else None


def read_page(html, url, query):
    """Kullanıcının açtığı sayfada numaranın yayımlandığı yeri okur. Numara geçmiyorsa hiçbir şey alınmaz."""
    from bs4 import BeautifulSoup

    host = urlparse(url).hostname or ""
    if SEARCH_HOST.search(host):
        return {"error": "Bu bir arama sayfası. Önce sonuçlardan birini aç, sonra bilgiyi al."}
    if DIRECTORY_HOST.search(host):
        return {"error": "Bu site adları başkalarının telefon rehberinden toplar. Program buradan bilgi almaz."}
    number = parse(query)
    if number is None:
        return {"error": "Numara çözümlenemedi"}
    pattern = re.compile(r"(?<!\d)(?:(?:\+|00)?" + str(number.country_code) + r"[\s().\-/]*)?(?:\(?0\)?[\s().\-/]*)?\(?"
                         + digit_pattern(number, r"[\s().\-/\u00a0\u2011\u2013]*") + r"(?!\d)")
    soup, fields, linked = BeautifulSoup(html, "lxml"), {}, []
    for script in soup.find_all("script", type="application/ld+json")[:20]:
        try:
            data = json.loads(script.string or "")
        except (ValueError, RecursionError):
            continue
        for node in _walk(data):
            phones = node.get("telephone")
            if any(isinstance(x, str) and pattern.search(x) for x in (phones if isinstance(phones, list) else [phones])):
                for key, field in (("name", "published_name"), ("jobTitle", "published_title"), ("@type", "published_kind")):
                    value = node.get(key)
                    if isinstance(value, list):
                        value = ", ".join(map(str, value))
                    if isinstance(value, str) and value.strip():
                        fields.setdefault(field, " ".join(value.split())[:200])
                same = node.get("sameAs")
                linked += same if isinstance(same, list) else [same]
                address = _address(node.get("address"))
                if address:
                    fields.setdefault("published_address", address)
    title = soup.title.get_text(" ", strip=True)[:200] if soup.title else ""
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    spot = next((t.parent for t in soup.find_all(string=pattern)), None) or soup.find(
        "a", href=lambda h: bool(h) and h.lower().startswith("tel:") and bool(pattern.search(h[4:])))
    if spot is None:  # numara birkaç etikete bölünmüş olabilir
        inside = [t for t in soup.find_all(["p", "li", "td", "div", "span", "address"]) if len(t.get_text()) < 400 and pattern.search(t.get_text(" "))]
        spot = min(inside, key=lambda t: len(t.get_text()), default=None)
    if spot is None and not fields:
        return {"error": "Bu sayfada aradığın numara geçmiyor."}
    if spot is not None:
        block = spot
        while block.parent is not None and block.parent.name not in ("body", "html", "[document]") and len(block.get_text(" ", strip=True)) < 120 \
                and len(block.parent.get_text(" ", strip=True)) <= 600:
            block = block.parent
        fields["context"] = " ".join(block.get_text(" ", strip=True).split())[:400]
        linked += [a["href"] for a in block.find_all("a", href=True)]
        heading = block.find(["h1", "h2", "h3", "h4"]) or block.find(attrs={"itemprop": "name"})
        if heading is not None:
            fields.setdefault("published_name", " ".join(heading.get_text(" ", strip=True).split())[:200])
        address = block.find("address") or block.find(attrs={"itemprop": "address"})
        if address is not None:
            fields.setdefault("published_address", " ".join(address.get_text(" ", strip=True).split())[:300])
    fields["linked_accounts"] = accounts(linked)  # yalnızca numarayla aynı bölümde yayımlananlar
    fields = {k: v for k, v in fields.items() if v}
    if title:
        fields["page_title"] = title
    return {"host": host.removeprefix("www."), "fields": fields}
