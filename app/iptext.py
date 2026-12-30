"""Yapıştırılan e-posta başlığından veya herhangi bir metinden IP adreslerini çıkarır. Hiçbir yere istek göndermez."""
import ipaddress
import re
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

from catalog import base_domain

LIMIT, SHOWN = 3_000_000, 200
V4 = re.compile(r"(?<![\w.])(?<![A-Za-z]/)(?:\d{1,3}\.){3}\d{1,3}(?!\w|\.\d)")  # "Chrome/120.0.0.0" sürüm numarasıdır
V6 = re.compile(r"(?<![\w:.])(?:[0-9a-fA-F]{0,4}:){2,7}(?:(?:\d{1,3}\.){3}\d{1,3}|[0-9a-fA-F]{0,4})(?![\w:])")
HEADER = re.compile(r"([A-Za-z][A-Za-z0-9-]*):(?:\s|$)")
ORIGIN = ("x-originating-ip", "x-sender-ip", "x-client-ip", "x-source-ip", "x-originating-client-ip")
# Gönderenin IP'sini gizleyen büyük posta hizmetleri: buradaki sunucu adresi göndereni göstermez.
SERVICES = set("google.com gmail.com outlook.com hotmail.com office365.com yahoo.com yahoodns.net icloud.com apple.com me.com proton.me protonmail.ch "
               "yandex.net yandex.ru yandex.com zoho.com zoho.eu mail.ru gmx.net gmx.com web.de amazonses.com sendgrid.net mailgun.net mailgun.org "
               "mcsv.net mcdlv.net rsgsv.net mandrillapp.com sparkpostmail.com mailjet.com messagingengine.com tutanota.de tuta.com".split())
AUTH = {"pass": "geçti", "fail": "GEÇMEDİ", "softfail": "geçmedi (zayıf)", "none": "yok", "neutral": "belirsiz", "temperror": "denetlenemedi", "permerror": "denetlenemedi"}


def _ip(text):
    try:
        value = ipaddress.ip_address(re.sub(r"^IPv6:", "", text.strip(), flags=re.I))
    except ValueError:
        return None
    return getattr(value, "ipv4_mapped", None) or value


def clean(text):
    return re.sub(r"\[\.\]|\(\.\)|\[dot\]", ".", str(text), flags=re.I).replace("[:]", ":")


def find_ips(text):
    """{adres: [kaç kez, ilk satır, son satır]}, metindeki sırayla."""
    out = {}
    for number, line in enumerate(text.splitlines(), 1):
        spots = [(m.start(), m[0]) for m in V6.finditer(line) if _ip(m[0])]
        for start, raw in spots:  # "::ffff:8.8.8.8" içindeki IPv4 ikinci kez sayılmasın
            line = line[:start] + " " * len(raw) + line[start + len(raw):]
        for _, raw in sorted(spots + [(m.start(), m[0]) for m in V4.finditer(line)]):
            value = _ip(raw)
            if value is None or value.is_unspecified:
                continue
            row = out.setdefault(value, [0, number, number])
            row[0] += 1
            row[2] = number
    return out


def headers(text):
    """İlk e-posta başlığı bölümü: [(ad, değer)]. Kopyalarken girintisi kaybolan devam satırlarını da birleştirir."""
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        if not re.search(r"^Received:", block, re.M | re.I):
            continue
        rows = []
        for line in block.split("\n"):
            match = HEADER.match(line)
            if match:
                rows.append([match[1].lower(), line[match.end():].strip()])
            elif rows and line.strip():
                rows[-1][1] += " " + line.strip()
        return [(k, v) for k, v in rows]
    return []


def hop(value):
    """Tek bir "Received" satırı: kim bağlandı, hangi sunucu yazdı, ne zaman."""
    body, _, date = value.rpartition(";")
    body = body or value
    try:
        when = parsedate_to_datetime(date.strip())
        when = when.replace(tzinfo=timezone.utc) if when.tzinfo is None else when.astimezone(timezone.utc)
    except (ValueError, TypeError, IndexError, OverflowError):
        when = None
    match = re.match(r"from\s+(.*?)(?:\s+by\s+(\S+)|$)", body, re.I | re.S)
    if not match:
        by = re.match(r"by\s+(\S+)", body, re.I)
        return {"ip": None, "name": "", "checked": False, "by": by[1].strip("();").lower() if by else "", "when": when}
    source = match[1]
    helo, _, rest = source.partition(" ")
    ip = None
    for part in (rest, helo):  # parantez içini alan sunucu yazar; HELO adını bağlanan söyler
        for raw in re.findall(r"\[?((?:IPv6:)?[0-9a-fA-F:.]{3,45})\]?", part, re.I):
            ip = ip or _ip(raw.strip("."))
        if ip:
            break
    known = re.search(r"\((?:[\w-]+@)?([\w-]+(?:\.[\w-]+)*\.[a-z][\w-]+)\.?\s*\[", rest, re.I)
    unknown = bool(re.search(r"\(\s*(?:unknown\s*)?\[", rest, re.I))
    name = known[1] if known else helo.strip("[]();")
    return {"ip": ip, "name": name.lower(), "checked": bool(known) or unknown, "by": (match[2] or "").strip("();").lower(), "when": when,
            "outside": unknown and not known}


def _domain(name):
    return base_domain(name) if re.search(r"[a-z]", name) and "." in name and ":" not in name else ""


def _address(value):
    found = re.findall(r"[^\s<>\"(),;]+@([^\s<>\"(),;]+)", value or "")
    return _domain(found[-1].lower().strip(".")) if found else ""


def _service(name):
    return _domain(name) in SERVICES


def read_mail(rows):
    first = {}
    for key, value in rows:
        first.setdefault(key, value)
    hops = [hop(v) for k, v in rows if k == "received"]  # en üstteki en yenisidir
    public = [h for h in hops if h["ip"] and h["ip"].is_global]

    # Alıcının sunucusuna dışarıdan bağlanan adres: kendi içindeki aktarımlar atlanır.
    delivered = next((h for h in public if h.get("outside") or not _domain(h["by"]) or _domain(h["name"]) != _domain(h["by"])), None)
    sections, order = [], []

    def remember(ip):
        if ip.is_global and str(ip) not in order:
            order.append(str(ip))
    result = []
    claimed = [(k, ip) for k, v in rows if k in ORIGIN for ip in find_ips(clean(v)) if ip.is_global]
    for key, ip in claimed[:3]:
        remember(ip)
        result.append(["Gönderenin IP'si (bildirilen)", f"{ip}, {key} satırından"])
    if delivered:
        remember(delivered["ip"])
        result.append(["Postayı teslim eden adres", f"{delivered['ip']}" + (f", {delivered['name']}" if _domain(delivered["name"]) else "")])
    oldest = public[-1] if public else None
    if oldest and oldest is not delivered:
        remember(oldest["ip"])
        result.append(["Zincirdeki ilk adres", f"{oldest['ip']}" + (f", {oldest['name']}" if _domain(oldest["name"]) else "")])
    if claimed:
        note = "Bildirilen IP, gönderenin postayı yazarken kullandığı bağlantı olabilir. VPN, iş yeri veya mobil ağ çıkışı da olabilir."
    elif not public:
        note = "Başlıkta internete açık bir IP yok. Posta hizmeti gönderenin adresini gizlemiş."
    elif _service(oldest["name"]) or _service(oldest["by"]) and oldest is delivered and _service(delivered["name"]):
        note = "Görünen adres bir posta hizmetinin sunucusudur. Bu hizmet gönderenin IP'sini gizlemiş, bu başlıktan bulunamaz."
    else:
        note = "Zincirdeki ilk adres gönderenin bağlantısı veya kullandığı posta sunucusu olabilir. Hangisi olduğunu kaydına bakarak ayır."
    if delivered or claimed:
        note += " Yalnızca \"teslim eden adres\"i senin posta sunucun yazar. Ondan eski satırları ve bildirilen IP'yi gönderen uydurmuş olabilir."
    sections.append({"title": "Bulunan IP adresleri", "rows": result, "note": note})

    signs = []
    checks = first.get("authentication-results", "")
    rows_ = [[name.upper(), AUTH.get(m[1].lower(), m[1])] for name in ("spf", "dkim", "dmarc") if (m := re.search(rf"\b{name}=(\w+)", checks, re.I))]
    for name, answer in rows_:
        if answer.startswith("GEÇMEDİ") or answer.startswith("geçmedi"):
            signs.append(f"{name} denetimi geçmedi. Gönderen adresi taklit edilmiş olabilir.")
    sender, back, reply = (_address(first.get(k)) for k in ("from", "return-path", "reply-to"))
    if sender and reply and reply != sender:
        signs.append(f"Yanıtlar başka bir alan adına gidiyor: gönderen {sender}, yanıt {reply}.")
    if sender and back and back != sender:
        signs.append(f"Görünen gönderen ({sender}) ile teknik gönderen ({back}) farklı. Bülten hizmetlerinde olağandır, kişisel postada şüphelidir.")
    dated = [h for h in hops if h["when"]]
    if any(old["when"] - new["when"] > timedelta(minutes=10) for new, old in zip(dated, dated[1:])):
        signs.append("Sunucu saatleri geriye gidiyor. Bazı satırlar sonradan eklenmiş veya bir sunucunun saati yanlış olabilir.")
    sections.append({"title": "Güvenlik denetimi", "rows": rows_ + [["Dikkat", s] for s in signs],
                     "note": "" if rows_ else "Başlıkta SPF, DKIM veya DMARC sonucu yok."})
    path = []
    for number, h in enumerate(reversed(hops), 1):
        when = h["when"].strftime("%d.%m.%Y %H:%M UTC") if h["when"] else "tarihsiz"
        place = f"{h['ip']}" + ("" if h["ip"].is_global else " (yerel adres)") if h["ip"] else "IP yazılmamış"
        path.append([f"{number}. {when}", f"{h['name'] or 'bilinmiyor'}, {place} → {h['by'] or 'bilinmiyor'}"[:300]])
        if h["ip"]:
            remember(h["ip"])
    sections.append({"title": "Postanın yolu, eskiden yeniye", "rows": path[:40]})
    return {"title": "E-posta başlığı", "kind": "mail", "sections": sections, "links": [], "ips": order[:20]}


def read(text):
    """Metin e-posta başlığıysa yolunu çözer, değilse içindeki IP adreslerini sayar."""
    text = str(text)
    if not text.strip():
        return {"error": "Önce e-posta başlığını veya metni yapıştır."}
    if len(text) > LIMIT:
        return {"error": "Metin çok uzun. En fazla 3 milyon karakter yapıştırabilirsin, kaydı parçalara böl."}
    rows = headers(text)
    if rows:
        return read_mail(rows)
    found = find_ips(clean(text))
    if not found:
        mail = re.search(r"^(From|Kimden|Gönderen|Subject|Konu)\s*:", text, re.M | re.I)
        return {"error": "Burada IP adresi yok." + (" Postanın kendisini değil, \"Orijinali göster\" veya \"İleti kaynağı\" ekranındaki metnin tamamını yapıştır." if mail else "")}
    public = sorted(((ip, row) for ip, row in found.items() if ip.is_global), key=lambda x: -x[1][0])
    inside = [str(ip) for ip in found if not ip.is_global]
    sections = []
    if public:
        sections.append({"title": "İnternet adresleri", "rows": [[str(ip), f"{n} kez, " + (f"satır {a}" if a == b else f"satır {a} - {b}")] for ip, (n, a, b) in public[:SHOWN]],
                         "note": f"{len(public)} farklı adres" + (f", en sık geçen {SHOWN} tanesi görünüyor." if len(public) > SHOWN else ".")
                         + " Dört bölümlü sürüm numaraları da IP gibi görünebilir."})
    if inside:
        sections.append({"title": "Yerel ve özel adresler", "list": inside[:SHOWN], "note": "Bunlar ev veya iş yeri ağının içindeki adreslerdir, internette kaydı bulunmaz."})
    return {"title": "Yapıştırılan metin", "kind": "text", "sections": sections, "links": [], "ips": [str(ip) for ip, _ in public[:20]]}
