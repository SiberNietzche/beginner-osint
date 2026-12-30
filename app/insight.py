"""Bulguları birbiriyle karşılaştırır: karşılıklı bağlantılar, yeni ipuçları, çelişen bilgiler ve tarih sırası.

Hiçbir yere istek göndermez; yalnızca bulguların içindeki bilgiyi okur. Kullanıcının "İlgisiz" dediği bulgular katılmaz.
Yöntem Lattice projesinden (Apache-2.0) Python'a uyarlanmıştır: server/profile-backlinks.cjs, shared/contradictions.js,
shared/timeline.js. Ayrıntı THIRD_PARTY_NOTICES.txt içindedir.
"""
import json
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

from catalog import base_domain

MAX_LEADS, MAX_PAIRS, MAX_CONFLICTS, MAX_EVENTS, MAX_LINKS = 30, 200, 40, 120, 15
REPORT_KEYS = ("mutual_links", "linked_from", "conflict_note", "date_note")  # rapora giren özet alanları

# ---- adresler
ALIASES = {"x.com": "twitter.com", "mobile.twitter.com": "twitter.com", "mobile.x.com": "twitter.com", "old.reddit.com": "reddit.com",
           "new.reddit.com": "reddit.com", "np.reddit.com": "reddit.com", "sh.reddit.com": "reddit.com", "instagr.am": "instagram.com",
           "fb.com": "facebook.com", "web.facebook.com": "facebook.com", "fb.me": "facebook.com", "music.youtube.com": "youtube.com",
           "bsky.social": "bsky.app", "telegram.me": "t.me"}
FEDIVERSE = {"mastodon.social", "mastodon.online", "mstdn.social", "fosstodon.org", "hachyderm.io", "infosec.exchange", "mas.to",
             "mastodon.world", "techhub.social", "universeodon.com", "ioc.exchange", "social.vivaldi.net"}
RESERVED = set("home about share sharer intent search explore login signin signup join register watch hashtag status settings help privacy "
               "terms tos legal contact jobs careers blog news features pricing download downloads docs support policies policy i p r s tag "
               "tags topics trending notifications messages feed index en en-us wiki shop store events groups pages marketplace discover".split())
HANDLE = re.compile(r"[a-z0-9_][a-z0-9_.-]{1,39}")
WRAPPERS = [  # sitenin, kullanıcının bağlantısının çevresine koyduğu yönlendirme adresleri: (alan adı, yol, değişkenler)
    (r"lm?\.facebook\.com", "/l.php", ("u",)), (r"l\.messenger\.com", "/l.php", ("u",)), (r"l\.instagram\.com", "", ("u",)),
    (r"l\.threads\.(?:net|com)", "", ("u",)), (r"(?:www\.|m\.)?youtube\.com", "/redirect", ("q",)),
    (r"(?:www\.)?google\.[a-z.]{2,6}", "/url", ("q", "url")), (r"steamcommunity\.com", "/linkfilter", ("url", "u")),
    (r"(?:www\.)?linkedin\.com", "/redir/redirect", ("url",)), (r"(?:m\.)?vk\.com", "/away.php", ("to",)),
    (r"t\.umblr\.com", "/redirect", ("z",)), (r"out\.reddit\.com", None, ("url",))]
SHORTENERS = set("t.co bit.ly bitly.com tinyurl.com goo.gl ow.ly buff.ly is.gd v.gd lnkd.in rebrand.ly cutt.ly shorturl.at tiny.cc rb.gy s.id "
                 "dlvr.it trib.al shorte.st adf.ly bl.ink soo.gd clck.ru amzn.to g.co t.ly surl.li".split())
TRACKING = re.compile(r"utm_\w+|fbclid|gclid|dclid|msclkid|igshid|igsh|si|ref|ref_src|ref_url|source|feature|mc_cid|mc_eid|_hs\w+|s|t", re.I)
LINK_KEYS = {"links", "link", "website", "websites", "blog", "external_url", "bio_links", "social_links", "sameas", "homepage", "socials",
             "linked_accounts", "bio_link"}
URL = re.compile(r"https?://[^\s\"'<>\\,|]+", re.I)


def _split(url):
    try:
        parts = urlsplit(str(url or "").strip())
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            return None
        parts.port  # noqa: B018 - bozuk kapı numarası ValueError verir
        return parts
    except ValueError:
        return None


def _unwrap(url):
    parts = _split(url)
    for _ in range(3):
        if not parts:
            return None
        host, path, target = parts.hostname.lower(), parts.path.rstrip("/"), None
        for pattern, wanted, names in WRAPPERS:
            if re.fullmatch(pattern, host) and wanted in (None, path):
                query = dict(parse_qsl(parts.query))
                target = next((query[n] for n in names if query.get(n)), None)
                break
        if not target:
            return parts
        parts = _split(target)
    return parts


def canonical(url):
    """{"key", "url", "host", "site", "handle", "opaque"} veya None. Aynı sayfanın değişik yazılışları aynı anahtarı verir."""
    parts = _unwrap(url)
    if not parts:
        return None
    host = parts.hostname.lower().rstrip(".")
    labels = host.split(".")
    if len(labels) > 2 and re.fullmatch(r"www\d*|m|mobile", labels[0]):
        host = ".".join(labels[1:])
    if re.fullmatch(r"[a-z]{2}(-[a-z]{2})?\.linkedin\.com", host):
        host = "linkedin.com"
    host = ALIASES.get(host, host)
    path = parts.path
    if host == "twitter.com" and parts.fragment.startswith("!/"):
        path = parts.fragment[1:]
    path = re.sub(r"/{2,}", "/", unquote(path)).rstrip("/")
    opaque = host in SHORTENERS
    if not opaque and not (host == "youtube.com" and path.lower().startswith("/channel/")):
        path = path.lower()
    if host == "reddit.com":
        path = re.sub(r"^/u/", "/user/", path)
    if host in FEDIVERSE:
        path = re.sub(r"^/users/", "/@", path)
    if host in ("twitter.com", "instagram.com"):
        path = re.sub(r"^/@", "/", path)
    if host == "t.me":
        path = re.sub(r"^/s/", "/", path)
    handle = None if opaque else _handle(host, path)
    pairs = parse_qsl(parts.query)
    if host == "facebook.com" and path == "/profile.php":
        pairs = [(k, v) for k, v in pairs if k == "id" and v.isdigit()]
    else:
        pairs = sorted((k, v) for k, v in pairs if not TRACKING.fullmatch(k))
        if handle and not any(re.match(r"(https?:)?//", v) for _, v in pairs):
            pairs = []
    query = "?" + urlencode(pairs)[:200] if pairs else ""
    return {"key": host + path + query, "url": parts.geturl(), "host": host, "site": base_domain(host), "handle": handle, "opaque": opaque}


def _handle(host, path):
    if host.endswith((".github.io", ".tumblr.com", ".wordpress.com", ".blogspot.com")) and not path:
        label = host.rsplit(".", 2)[0]
        return label if HANDLE.fullmatch(label) and "." not in label else None
    match = re.fullmatch(r"/@?([^/]+)", path) or re.fullmatch(r"/(?:u|user|users|in|profile|id|people|c)/@?([^/]+)", path)
    if not match:
        return None
    name = match[1].removesuffix(".bsky.social") if host == "bsky.app" else match[1]
    if name in RESERVED or not HANDLE.fullmatch(name) or re.search(r"\.(php|html?|aspx?|jsp|cgi)$", name):
        return None
    return None if name.isdigit() and host != "steamcommunity.com" else name


def _keys(place):
    """Adresin yerine geçebilecek anahtarlar. ad.github.io sayfasını aynı adlı GitHub hesabı yayımlar."""
    keys = [place["key"]]
    if re.fullmatch(r"[a-z0-9-]{1,39}\.github\.io", place["key"]):
        keys.append("github.com/" + place["key"].removesuffix(".github.io"))
    elif match := re.fullmatch(r"github\.com/([a-z0-9-]{1,39})", place["key"]):
        keys.append(match[1] + ".github.io")
    return keys


def declared(finding):
    """Profilin yayımladığı bağlantılar."""
    out = []
    for key, value in finding.extra.items():
        name = str(key).lower()
        if name in LINK_KEYS and value:
            text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            found = URL.findall(text)
            if not found and isinstance(value, str) and re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", value.strip()):
                found = ["https://" + value.strip()]  # GitHub'daki "ornek.com" gibi yazımlar
            out += found
        elif name in ("twitter", "twitter_username") and isinstance(value, str) and re.fullmatch(r"@?\w{1,15}", value.strip()):
            out.append("https://twitter.com/" + value.strip().lstrip("@"))
    return list(dict.fromkeys(out))[:MAX_LINKS]


# ---- ad ve konum karşılaştırması
def fold(text):
    text = unicodedata.normalize("NFKD", str(text)).lower()
    return "".join(c for c in text if not unicodedata.combining(c)).translate(str.maketrans({"ı": "i", "ß": "ss", "ø": "o", "ł": "l", "æ": "ae", "đ": "d"}))


HONORIFIC = set("mr mrs ms miss dr prof sir jr sr ii iii phd md bay bayan av".split())
_NICK = ("bob robert,rob robert,bill william,will william,jim james,jimmy james,mike michael,dick richard,rick richard,ted edward,chuck charles,"
         "jack john,johnny john,tony anthony,dave david,steve stephen,sasha alexander,sasha alexandra,alex alexandra,liz elizabeth,beth elizabeth,"
         "kate katherine,kate catherine,peggy margaret,maggie margaret,jenny jennifer,becky rebecca,molly mary,"
         "memo mehmet,ibo ibrahim,mami muhammed,mehmet muhammed,muhammet muhammed,memis mehmet,suleyman sulo,fatos fatma,zeyno zeynep,apo abdullah")
NICK = {frozenset(pair.split()) for pair in _NICK.split(",")}


def _tokens(name):
    text = re.sub(r"['’`´]", "", fold(name))
    return [t for t in re.sub(r"[\W_]+", " ", text).split() if t not in HONORIFIC]


def _near(a, b):
    """En çok bir harf farkı."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def _same_token(a, b):
    if a == b or frozenset((a, b)) in NICK:
        return True
    if len(a) == 1 or len(b) == 1:
        return a[0] == b[0]
    short, long = sorted((a, b), key=len)
    return (len(short) >= 3 and long.startswith(short)) or (len(short) >= 5 and _near(a, b))


def compare_names(a, b):
    """None: uyuyor ya da anlaşılamıyor. "major": hiç ortak ad yok. "minor": yalnızca bir bölümü uyuyor."""
    a, b = _tokens(a), _tokens(b)
    joined = "".join(a) + "".join(b)
    if not a or not b or not re.fullmatch(r"[a-z]+", joined) or "".join(a) == "".join(b):
        return None  # rakamlı, takma ad gibi veya farklı alfabedeki adlar karşılaştırılmaz
    short, rest = (a, list(b)) if len(a) <= len(b) else (b, list(a))
    single, matched = len(rest) == 1, 0
    for token in short:
        other = next((x for x in rest if _same_token(token, x)), None)
        if other:
            rest.remove(other)
            matched += 1
    if matched == len(short) or single:
        return None
    return "major" if len(short) >= 2 and not matched else "minor"


_COUNTRY = ("AF:afghanistan,afganistan|AL:albania,arnavutluk|DZ:algeria,cezayir|AR:argentina,arjantin|AM:armenia,ermenistan|AU:australia,avustralya|"
            "AT:austria,osterreich,avusturya|AZ:azerbaijan,azerbaycan|BD:bangladesh,banglades|BY:belarus|BE:belgium,belcika,belgique,belgie|"
            "BA:bosnia and herzegovina,bosnia,bosna hersek|BR:brazil,brasil,brezilya|BG:bulgaria,bulgaristan|CA:canada,kanada|CL:chile,sili|CN:china,cin|"
            "CO:colombia,kolombiya|HR:croatia,hrvatska,hirvatistan|CU:cuba,kuba|CY:cyprus,kibris|CZ:czechia,czech republic,cesko,cekya|DK:denmark,danmark,danimarka|"
            "EG:egypt,misir|EE:estonia,eesti,estonya|FI:finland,suomi,finlandiya|FR:france,fransa|GE:sakartvelo,gurcistan|DE:germany,deutschland,almanya|"
            "GR:greece,hellas,yunanistan|HU:hungary,macaristan|IS:iceland,izlanda|IN:india,bharat,hindistan|ID:indonesia,endonezya|IR:iran|IQ:iraq,irak|"
            "IE:ireland,irlanda|IL:israel,israil|IT:italy,italia,italya|JP:japan,nippon,japonya|JO:jordan,urdun|KZ:kazakhstan,kazakistan|KE:kenya|"
            "KR:south korea,korea,guney kore|KW:kuwait,kuveyt|KG:kyrgyzstan,kirgizistan|LV:latvia,letonya|LB:lebanon,lubnan|LT:lithuania,litvanya|"
            "LU:luxembourg,luksemburg|MY:malaysia,malezya|MX:mexico,meksika|MD:moldova|MA:morocco,fas|NP:nepal|NL:netherlands,the netherlands,holland,nederland,hollanda|"
            "NZ:new zealand,yeni zelanda|NG:nigeria,nijerya|MK:north macedonia,kuzey makedonya|NO:norway,norge,norvec|PK:pakistan|PE:peru|PH:philippines,filipinler|"
            "PL:poland,polska,polonya|PT:portugal,portekiz|QA:qatar,katar|RO:romania,romanya|RU:russia,russian federation,rusya|SA:saudi arabia,suudi arabistan|"
            "RS:serbia,srbija,sirbistan|SG:singapore,singapur|SK:slovakia,slovakya|SI:slovenia,slovenya|ZA:south africa,guney afrika|ES:spain,espana,ispanya|"
            "SE:sweden,sverige,isvec|CH:switzerland,schweiz,suisse,isvicre|SY:syria,suriye|TW:taiwan,tayvan|TH:thailand,tayland|TN:tunisia,tunus|"
            "TR:turkey,turkiye|TM:turkmenistan|UA:ukraine,ukrayna|AE:united arab emirates,uae,birlesik arap emirlikleri,bae|"
            "GB:united kingdom,uk,great britain,britain,england,scotland,wales,northern ireland,ingiltere,birlesik krallik,iskocya|"
            "US:united states,united states of america,usa,america,abd,amerika|UZ:uzbekistan,ozbekistan|VE:venezuela|VN:vietnam")
_CITY = ("DE:berlin,munich,munchen,munih,hamburg,cologne,koln,frankfurt,stuttgart,dusseldorf|JP:tokyo,osaka,kyoto|FR:paris,lyon,marseille|"
         "GB:london,londra,manchester,edinburgh,glasgow,liverpool|ES:madrid,barcelona,valencia,seville|IT:rome,roma,milan,milano|NL:amsterdam,rotterdam,utrecht|"
         "BE:brussels,bruxelles,bruksel|AT:vienna,wien,viyana|CH:zurich,geneva,cenevre,basel|SE:stockholm,gothenburg|NO:oslo|DK:copenhagen,kopenhag|FI:helsinki|"
         "PL:warsaw,warszawa,krakow|CZ:prague,praha,prag|HU:budapest|PT:lisbon,lisboa,porto|GR:athens,atina|RU:moscow,moskva,moskova|UA:kyiv,kiev|"
         "TR:istanbul,ankara,izmir,bursa,antalya,adana,konya,gaziantep,kayseri,mersin,eskisehir,diyarbakir,samsun,trabzon,denizli,sanliurfa,malatya,erzurum,kocaeli,"
         "sakarya,mugla,balikesir,manisa,hatay,van|AZ:baku,baki|IN:mumbai,delhi,new delhi,bangalore,bengaluru|CN:beijing,shanghai,shenzhen|KR:seoul,seul|ID:jakarta|"
         "TH:bangkok|AU:sydney,melbourne,brisbane|CA:toronto,montreal,vancouver|BR:sao paulo,rio de janeiro|AR:buenos aires|EG:cairo,kahire|AE:dubai,abu dhabi|"
         "US:new york,new york city,nyc,los angeles,san francisco,seattle,boston")


def _places(text):
    return {name: row[:2] for row in text.split("|") for name in row[3:].split(",")}


COUNTRY, CITY = _places(_COUNTRY), _places(_CITY)
_CODES = set(COUNTRY.values())
# Tek başına yazılınca ABD eyaleti veya Kanada ili de olabilen kodlar ülke sayılmaz (CA, IN, IL...).
_AMBIGUOUS = set("AL AR AZ CA CO GA ID IL IN MA MD PA SC SD NE PE SK MT".split())


def countries(text):
    """Metnin adını verdiği ülkeler; emin olunamıyorsa boş küme."""
    raw = str(text)
    out = {"".join(chr(ord(c) - 0x1F1E6 + 65) for c in flag) for flag in re.findall("[\U0001F1E6-\U0001F1FF]{2}", raw)} & _CODES
    parts = [p.strip(" .") for p in re.split(r"[,;/|·•()\n]|\s[-–—]\s|\s&\s|\band\b|\bve\b", re.sub("[\U0001F000-\U0001FAFF☀-➿]", " ", fold(raw)))]
    parts = [" ".join(p.split()) for p in parts if p.strip()]
    out |= {COUNTRY[p] for p in parts if p in COUNTRY}
    if len(parts) == 1 and parts[0].upper() in _CODES - _AMBIGUOUS:
        out.add(parts[0].upper())
    if out:
        return out
    cities = [CITY.get(p) for p in parts]  # "Paris, TX" gibi okunamayan bir parça varsa hiçbiri sayılmaz
    return set(cities) if cities and all(cities) else set()


def _text(finding, *names):
    fields = {str(k).lower(): v for k, v in finding.extra.items() if not str(k).startswith("_")}
    for name in names:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            return " ".join(value.split())[:140]
    return ""


def _name(finding):
    plain = lambda s: re.sub(r"[\W_]+", "", fold(s))  # noqa: E731
    value = _text(finding, "fullname", "full_name", "display_name", "displayname", "name")
    return "" if plain(value) == plain(finding.query) else value


# ---- tarihler
FOUNDED = {"linkedin.com": 2002, "myspace.com": 2003, "facebook.com": 2004, "gravatar.com": 2004, "flickr.com": 2004, "reddit.com": 2005,
           "youtube.com": 2005, "twitter.com": 2006, "tumblr.com": 2007, "github.com": 2007, "twitch.tv": 2007, "pinterest.com": 2009,
           "instagram.com": 2010, "lichess.org": 2010, "gitlab.com": 2011, "snapchat.com": 2011, "canva.com": 2012, "t.me": 2013, "keybase.io": 2014,
           "tiktok.com": 2014, "discord.com": 2015, "dev.to": 2015, "mastodon.social": 2016, "bsky.app": 2019, "threads.net": 2023}
CREATED = ("created_at", "created", "created_on", "created_time", "joined", "joined_at", "registered", "registered_at", "registration_date",
           "signup_date", "member_since", "pgp_created")
SEEN = ("last_activity", "last_seen", "last_seen_at", "last_online", "last_online_time", "last_active", "last_login")
DAY = timedelta(days=1)


def parse_date(value):
    """(en erken, en geç, yazılış) UTC olarak; tarih değilse None. Yalnızca yıl veya ay verilmişse aralık geniş tutulur."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    try:
        if re.fullmatch(r"\d{9,10}(\.\d+)?|\d{12,13}", text):
            stamp = float(text)
            low = high = datetime.fromtimestamp(stamp / 1000 if stamp > 1e11 else stamp, timezone.utc)
        elif re.fullmatch(r"\d{4}", text):
            low = datetime(int(text), 1, 1, tzinfo=timezone.utc)
            high = datetime(int(text), 12, 31, tzinfo=timezone.utc) + DAY
        elif match := re.fullmatch(r"(\d{4})-(\d\d)", text):
            low = datetime(int(match[1]), int(match[2]), 1, tzinfo=timezone.utc)
            high = low + 31 * DAY
        elif re.match(r"\d{4}-\d\d-\d\d($|[T ])", text):
            low = datetime.fromisoformat(re.sub(r"\s*UTC$", "+00:00", text))
            low = low.replace(tzinfo=timezone.utc) if low.tzinfo is None else low.astimezone(timezone.utc)
            high = low + DAY if len(text) == 10 else low
        else:
            return None
    except (ValueError, OverflowError, OSError):
        return None
    if not 1990 <= low.year <= 2100:
        return None
    shown = text if len(text) in (4, 7) else low.strftime("%Y-%m-%d")
    return low, high, shown


def _events(hits):
    out, seen = [], set()

    def add(index, finding, kind, value, subject):
        date = parse_date(value)
        if not date or (kind, subject, date[2]) in seen:
            return
        seen.add((kind, subject, date[2]))
        place = canonical(finding.url)
        out.append({"i": index, "kind": kind, "date": date[2], "subject": subject, "_low": date[0], "_high": date[1],
                    "_site": place["site"] if place else "", "_host": place["host"] if place else ""})
    for index, finding in hits:
        fields = {str(k).lower(): v for k, v in finding.extra.items()}
        subject = finding.site if finding.query_type != "username" else f"{finding.site}, {finding.query}"
        if finding.category == "breach":
            for source in fields.get("sources") or []:
                if isinstance(source, dict) and source.get("name"):
                    add(index, finding, "breach", source.get("date"), str(source["name"])[:80])
            continue
        for names, kind in ((CREATED, "created"), (SEEN, "seen")):
            for name in names:
                if parse_date(fields.get(name)):
                    add(index, finding, kind, fields[name], subject)
                    break
    return sorted(out, key=lambda e: e["_low"])[:MAX_EVENTS]


def _date_flags(events, now):
    flags = []
    for event in events:
        site, who = event["_host"] if event["_host"] in FOUNDED else event["_site"], event["subject"]
        if event["_low"] > now + DAY:
            flags.append(([event["i"]], f"{who}: {event['date']} tarihi gelecekte."))
        if event["kind"] == "created" and site in FOUNDED and event["_high"] + DAY < datetime(FOUNDED[site], 1, 1, tzinfo=timezone.utc):
            flags.append(([event["i"]], f"{who}: hesap {event['date']} tarihli görünüyor, ama site {FOUNDED[site]} yılından önce yoktu."))
        if event["kind"] == "created":
            for other in events:
                if other["i"] == event["i"] and other["kind"] == "seen" and other["_high"] + DAY < event["_low"]:
                    flags.append(([event["i"]], f"{who}: açılış ({event['date']}) son etkinlikten ({other['date']}) sonra."))
                name = event["_site"].split(".")[0]
                if (other["kind"] == "breach" and len(name) > 2 and re.match(re.escape(name) + r"(\W|\d|$)", other["subject"].lower())
                        and other["_high"] + DAY < event["_low"]):
                    flags.append(([event["i"], other["i"]], f"{other['subject']} sızıntısı ({other['date']}) hesabın açılışından ({event['date']}) önce. "
                                                            "Sızıntı daha eski veya yeniden açılmış bir hesaba ait olabilir."))
    return [{"i": indexes, "text": text} for indexes, text in flags][:MAX_CONFLICTS]


# ---- bir araya getirme
def _decision(finding):
    return (finding.extra.get("_analyst_review") or {}).get("decision")


def analyze(findings, now=None):
    """Sonuç arayüze gider; kısa özeti ayrıca bulguların REPORT_KEYS alanlarına yazılır ki rapora girsin."""
    for finding in findings:
        for key in REPORT_KEYS:
            finding.extra.pop(key, None)
    hits = [(i, f) for i, f in enumerate(findings) if f.effective_status.value == "found" and f.category not in ("analysis", "dorks")
            and _decision(f) != "unrelated"]
    known, sites = {}, set()
    for index, finding in hits:
        place = canonical(finding.url)
        if place and finding.category != "breach":
            sites.add(place["host"])
            for key in _keys(place):
                known.setdefault(key, index)
    claims, leads = {}, {}
    for index, finding in hits:
        own = canonical(finding.url)
        if not own or finding.category == "breach":
            continue
        source = known.get(own["key"], index)
        for link in declared(finding):
            place = canonical(link)
            if not place or place["opaque"] or place["key"] == own["key"]:
                continue
            target = next((known[k] for k in _keys(place) if k in known), None)
            if target is not None:
                if target != source:
                    claims.setdefault((source, target), link)
            elif place["host"] != own["host"] and place["host"] not in sites:
                lead = leads.setdefault(place["key"], {"url": place["url"], "handle": place["handle"], "host": place["host"], "from": []})
                if source not in lead["from"]:
                    lead["from"].append(source)
    pairs = []
    for (a, b) in claims:
        if (b, a) not in claims:
            pairs.append({"kind": "claim", "a": a, "b": b})
        elif a < b:
            pairs.append({"kind": "mutual", "a": a, "b": b})
    names = {}
    for index, finding in hits:
        names.setdefault(finding.site, []).append(index)
    for index, finding in hits:
        for site in finding.extra.get("similar_image_on") or []:
            for other in names.get(site, []):
                if index < other and finding.site in (findings[other].extra.get("similar_image_on") or []):
                    pairs.append({"kind": "image", "a": index, "b": other})
    order = {"mutual": 0, "image": 1, "claim": 2}
    pairs = sorted(pairs, key=lambda p: order[p["kind"]])[:MAX_PAIRS]

    # Çelişki yalnızca zaten birbirine bağlanan ya da kullanıcının "Eşleşiyor" dediği hesaplar arasında aranır.
    linked = {tuple(sorted((p["a"], p["b"]))) for p in pairs}
    agreed = [i for i, f in hits if _decision(f) == "relevant"][:40]
    linked |= {(a, b) for n, a in enumerate(agreed) for b in agreed[n + 1:]}
    conflicts, told = [], set()
    for a, b in sorted(linked):
        left, right = findings[a], findings[b]
        rows = []
        if severity := compare_names(_name(left), _name(right)):
            rows.append(("name", severity, _name(left), _name(right)))
        where = [_text(f, "location", "country", "city") for f in (left, right)]
        lands = [countries(w) for w in where]
        if all(lands) and not lands[0] & lands[1]:
            rows.append(("location", "minor", *where))
        for field, severity, one, two in rows:
            mark = (field, *sorted((fold(one), fold(two))))
            if mark not in told:
                told.add(mark)
                conflicts.append({"field": field, "severity": severity, "a": a, "b": b, "left": one, "right": two})
    conflicts = sorted(conflicts, key=lambda c: c["severity"] != "major")[:MAX_CONFLICTS]
    events = _events(hits)
    flags = _date_flags(events, now or datetime.fromtimestamp(time.time(), timezone.utc))

    def note(index, key, text):
        rows = findings[index].extra.setdefault(key, [])
        if text not in rows:
            rows.append(text)
    for pair in pairs:
        a, b = findings[pair["a"]], findings[pair["b"]]
        if pair["kind"] == "mutual":
            note(pair["a"], "mutual_links", b.url)
            note(pair["b"], "mutual_links", a.url)
        elif pair["kind"] == "claim":
            note(pair["b"], "linked_from", a.url)
    for row in conflicts:
        text = f"{findings[row['a']].site}: {row['left']} | {findings[row['b']].site}: {row['right']}"
        note(row["a"], "conflict_note", text)
        note(row["b"], "conflict_note", text)
    for flag in flags:
        note(flag["i"][0], "date_note", flag["text"])
    return {"pairs": pairs, "leads": sorted(leads.values(), key=lambda x: -len(x["from"]))[:MAX_LEADS], "conflicts": conflicts,
            "events": [{k: v for k, v in e.items() if not k.startswith("_")} for e in events], "flags": flags}
