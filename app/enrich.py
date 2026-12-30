"""Bulunan profillerin herkese açık sayfasından ek bilgi okur, GitHub ayrıntılarını alır ve profil görsellerini karşılaştırır.

Giriş yapmaz, anahtar kullanmaz. Tor kipinde bütün istekler verilen vekilden geçer ve ad çözümlemesi yapılmaz.
"""
import asyncio
import io
import ipaddress
import json
import re
import socket
import warnings
from datetime import datetime
from urllib.parse import quote, urljoin, urlparse

PAGE_LIMIT, IMAGE_LIMIT = 3_000_000, 6_000_000
MAX_PROFILES, SAME_IMAGE = 400, 5
SKIP_CATEGORIES = {"analysis", "dorks", "breach"}
DEFAULT_IMAGE = re.compile(r"letter_avatar|default|placeholder|no[-_]?(?:avatar|image|photo)|identicon|ui-avatars|blank|/logo|favicon|opengraph", re.I)
LINK_NOISE = re.compile(r"/(?:privacy|terms|legal|cookies?|help|about|policies|careers|jobs|press|ads|login|signup|download)\b|"
                        r"apps\.apple\.com|play\.google\.com|itunes\.apple|googletagmanager|/share|intent/|sharer", re.I)


def _public(host):
    try:
        return all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in socket.getaddrinfo(host, None))
    except (OSError, ValueError):
        return False


def _global(address):
    try:
        return ipaddress.ip_address(str(address).strip("[]").split("%")[0]).is_global
    except ValueError:
        return False


class Fetcher:
    def __init__(self, proxy=None, parallel=24):
        from curl_cffi.requests import AsyncSession

        self.proxy = proxy
        self.gate = asyncio.Semaphore(parallel)
        self.session = AsyncSession(impersonate="chrome", timeout=12, max_clients=parallel, proxy=proxy, trust_env=False)

    async def allowed(self, url):
        """Yabancı bir sayfanın verdiği adres yerel ağa veya başka bir protokole yönlendiremesin."""
        parts = urlparse(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.port not in (None, 80, 443):
            return False
        host = parts.hostname
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            pass
        if self.proxy:  # adı Tor çözer; yerel adlar yine reddedilir
            return "." in host and not host.endswith((".local", ".localhost", ".internal", ".lan"))
        return await asyncio.get_running_loop().run_in_executor(None, _public, host)

    async def get(self, url, limit, headers=None):
        """Geçici bağlantı hatasında bir kez daha dener."""
        try:
            return await self._get(url, limit, headers)
        except OSError:
            await asyncio.sleep(1)
            return await self._get(url, limit, headers)

    async def _get(self, url, limit, headers):
        """(durum, son adres, gövde). Yönlendirmeler tek tek denetlenir, gövde sınırda kesilir."""
        async with self.gate:
            for _ in range(5):
                if not await self.allowed(url):
                    return 0, url, b""
                response = await self.session.get(url, headers=headers, stream=True, allow_redirects=False)
                try:
                    if not self.proxy and not _global(response.primary_ip):  # ad, denetimden sonra yerel ağa çevrilmiş olabilir
                        return 0, url, b""
                    if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("location"):
                        url = urljoin(url, response.headers["location"])
                        continue
                    body = bytearray()
                    async for chunk in response.aiter_content():
                        body += chunk
                        if len(body) > limit:
                            break
                    return response.status_code, url, bytes(body[:limit])
                finally:
                    await response.aclose()
            return 0, url, b""

    async def close(self):
        await self.session.close()


def _people(node, depth=0):
    if depth > 6:
        return
    if isinstance(node, list):
        for item in node[:50]:
            yield from _people(item, depth + 1)
    elif isinstance(node, dict):
        kinds = node.get("@type")
        if {"Person", "Organization", "ProfilePage"} & set(kinds if isinstance(kinds, list) else [kinds]):
            yield node
        for key in ("mainEntity", "@graph", "author", "about"):
            yield from _people(node.get(key), depth + 1)


def read_page(html, url, query):
    """Sayfanın kendisi hakkında yayımladığı bilgiler. Kimlikle ilgisi kurulamayan sayfadan bir şey alınmaz."""
    from bs4 import BeautifulSoup

    soup, out = BeautifulSoup(html, "lxml"), {}
    handle = query.lower().lstrip("@")
    meta = {}
    for tag in soup.find_all("meta"):
        key = str(tag.get("property") or tag.get("name") or "").lower()
        if key and tag.get("content"):
            meta.setdefault(key, " ".join(str(tag["content"]).split()))
    title = meta.get("og:title") or (soup.title.get_text(" ", strip=True) if soup.title else "")
    if title:
        out["page_title"] = title[:200]
    text = meta.get("og:description") or meta.get("description")
    if text:
        out["page_description"] = text[:400]
    image = meta.get("og:image") or meta.get("twitter:image")
    if image:
        out["_image"] = urljoin(url, image)
    for script in soup.find_all("script", type="application/ld+json")[:12]:
        try:
            data = json.loads(script.string or "")
        except (ValueError, RecursionError):
            continue
        for person in _people(data):
            names = " ".join(str(person.get(k, "")) for k in ("alternateName", "url", "name", "identifier", "@id")).lower()
            if handle not in names:
                continue
            for key, field in (("name", "fullname"), ("description", "bio"), ("jobTitle", "job_title"), ("birthDate", "birthday"),
                               ("foundingDate", "founded")):
                if isinstance(person.get(key), str) and person[key].strip():
                    out.setdefault(field, person[key].strip()[:400])
            same = person.get("sameAs")
            links = [x for x in (same if isinstance(same, list) else [same]) if isinstance(x, str) and x.startswith("http")]
            if links:
                out.setdefault("links", links[:15])
    own = ".".join((urlparse(url).hostname or "").split(".")[-2:])
    mine = [str(t["href"]) for t in soup.find_all(["a", "link"], rel="me", href=True)]
    mine = [x for x in dict.fromkeys(mine) if x.startswith("http") and not LINK_NOISE.search(x)
            and not (urlparse(x).hostname or "").endswith(own)]
    if mine:
        out["links"] = list(dict.fromkeys([*out.get("links", []), *mine]))[:15]
    return out


def dhash(data):
    """64 bitlik fark özeti; bozuk, düz renkli veya aşırı büyük görselde None."""
    from PIL import Image

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF")) as image:
                if image.width * image.height > 25_000_000 or min(image.size) < 24:
                    return None
                image = image.convert("RGBA")
                image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image).convert("L")
                # Tek renk üstüne harf gibi varsayılan avatarlar farklı kişilerde aynıdır; kimlik ipucu olamaz.
                shades = sorted(image.resize((48, 48)).histogram(), reverse=True)
                if sum(shades[:6]) > 48 * 48 * 0.8:
                    return None
                low, high = image.getextrema()
                if high - low < 24:
                    return None
                small = image.resize((9, 8)).tobytes()
    except Exception:  # noqa: BLE001 - yabancı dosya; her hata "karşılaştırılamaz" demektir
        return None
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = bits << 1 | (small[y * 9 + x] > small[y * 9 + x + 1])
    return bits if 6 <= bits.bit_count() <= 58 else None


async def github(fetch, login):
    head = {"Accept": "application/vnd.github+json"}
    base = "https://api.github.com/users/" + quote(login, safe="")
    replies = await asyncio.gather(fetch.get(base, PAGE_LIMIT, head), fetch.get(base + "/repos?per_page=100&sort=pushed", PAGE_LIMIT, head),
                                   fetch.get(base + "/social_accounts", PAGE_LIMIT, head), return_exceptions=True)

    def data(reply, kind):
        try:
            value = json.loads(reply[2]) if not isinstance(reply, BaseException) and reply[0] == 200 else None
        except ValueError:
            value = None
        return value if isinstance(value, kind) else kind()
    user, repos, social = data(replies[0], dict), data(replies[1], list), data(replies[2], list)
    out = {field: user[key] for key, field in (("name", "fullname"), ("bio", "bio"), ("company", "company"), ("location", "location"),
                                               ("blog", "website"), ("email", "email"), ("type", "type"), ("followers", "followers"),
                                               ("following", "following"), ("public_repos", "repositories"), ("created_at", "created_at"),
                                               ("twitter_username", "twitter")) if user.get(key) not in (None, "")}
    own = [r for r in repos if isinstance(r, dict) and not r.get("fork")]
    languages = {}
    for repo in own:
        if repo.get("language"):
            languages[repo["language"]] = languages.get(repo["language"], 0) + 1
    if languages:
        out["languages"] = ", ".join(sorted(languages, key=languages.get, reverse=True)[:6])
    popular = sorted(own, key=lambda r: r.get("stargazers_count") or 0, reverse=True)[:5]
    if popular:
        out["popular_repositories"] = ", ".join(str(r.get("name")) for r in popular)
        out["last_activity"] = max(str(r.get("pushed_at") or "") for r in own)
    links = [s["url"] for s in social if isinstance(s, dict) and str(s.get("url", "")).startswith("http")]
    if links:
        out["links"] = links[:15]
    if user.get("avatar_url"):
        out["_image"] = user["avatar_url"]
    return out


MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def _steam_day(text):
    """'Mar 3, 2011 @ 9:22pm' -> '03.03.2011'; Steam içinde bulunulan yılı yazmaz."""
    match = re.match(r"([A-Za-z]{3})[a-z]* (\d{1,2})(?:, (\d{4}))? @", str(text))
    if not match or match[1].lower() not in MONTHS:
        return ""
    return f"{int(match[2]):02}.{MONTHS.index(match[1].lower()) + 1:02}.{match[3] or datetime.now().year}"


def _dated(rows, current):
    """Şimdiki adı ve yinelenenleri atar; en yeni ad önce gelir."""
    out, seen = [], {current.lower()}
    for name, day in rows:
        name = " ".join(str(name or "").split())[:100]
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append(f"{name} ({day})" if day else name)
    return out[:30]


async def _json(fetch, url, kind):
    """İstek sınırında bir kez bekleyip yeniden dener; okunamazsa OSError verir, çünkü boş yanıtla karışmamalı."""
    for wait in (4, 0):
        status, _, body = await fetch.get(url, PAGE_LIMIT, {"Accept": "application/json"})
        if status != 429 or not wait:
            break
        await asyncio.sleep(wait)
    try:
        value = json.loads(body) if status == 200 else None
    except ValueError:
        value = None
    if not isinstance(value, kind):
        raise OSError(f"yanıt okunamadı: {status}")
    return value


async def _bluesky_names(fetch, actor):
    did = actor
    if not actor.startswith("did:"):
        found = await _json(fetch, "https://public.api.bsky.app/xrpc/com.atproto.identity.resolveHandle?handle=" + quote(actor, safe=""), dict)
        did = str(found.get("did"))
    if not re.fullmatch(r"did:plc:[a-z2-7]{24}", did):
        return []  # did:web hesaplarının ortak kaydı yoktur
    rows = []
    for entry in await _json(fetch, f"https://plc.directory/{did}/log/audit", list):
        operation = entry.get("operation") or {}
        known = operation.get("alsoKnownAs") or ["at://" + str(operation.get("handle") or "")]
        name = next((str(k)[5:] for k in known if str(k).startswith("at://")), "")
        if name and not entry.get("nullified") and (not rows or rows[-1][0] != name):
            day = str(entry.get("createdAt"))[:10].split("-")
            rows.append((name, ".".join(reversed(day))))
    return _dated(reversed(rows), rows[-1][0]) if rows else []


async def _steam_names(fetch, path, current):
    rows = [(r.get("newname"), _steam_day(r.get("timechanged"))) for r in
            await _json(fetch, f"https://steamcommunity.com/{path}/ajaxaliases/", list) if isinstance(r, dict)]
    return _dated(rows if current else rows[1:], current or str(rows[0][0]) if rows else "")


def former_names(fetch, url, title):
    """(hesap anahtarı, iş) döndürür; geçmişini kendisi yayımlamayan sitelerde None."""
    match = re.match(r"https?://bsky\.app/profile/([A-Za-z0-9.:-]+)/?$", url)
    if match:
        return "bsky:" + match[1].lower(), lambda: _bluesky_names(fetch, match[1])
    match = re.match(r"https?://steamcommunity\.com/((?:id|profiles)/[\w-]+)/?$", url)
    if match:
        current = title.split("::", 1)[1].strip() if title.startswith("Steam Community ::") else ""
        return "steam:" + match[1].lower(), lambda: _steam_names(fetch, match[1], current)
    return None


def _add(extra, found):
    """Motorun bulduğu bilginin üzerine yazmaz; eklenen alan sayısını döndürür."""
    known = {str(k).lower() for k in extra}
    values = {" ".join(str(v).lower().split()) for v in extra.values() if isinstance(v, str)}
    aliases = {"fullname": {"name", "display_name", "full_name"}, "bio": {"description", "about"}, "website": {"url", "blog"}}
    count = 0
    for key, value in found.items():
        if key.startswith("_") or key in known or aliases.get(key, set()) & known:
            continue
        if isinstance(value, str) and " ".join(value.lower().split()) in values:
            continue
        extra[key] = value
        count += 1
    return count


async def deepen(findings, proxy=None, progress=lambda done, total: None):
    """Bulguları yerinde zenginleştirir; {"added", "read", "pairs"} döndürür."""
    chosen = [f for f in findings if f.effective_status.value == "found" and f.category not in SKIP_CATEGORIES
              and f.query_type == "username" and re.match(r"https?://", f.url or "")]
    found_total = len(chosen)
    chosen = sorted(chosen, key=lambda f: -(getattr(f, "confidence", 0) or 0))[:MAX_PROFILES]  # güçlü bulgular önce
    fetch, done, added, read, images = Fetcher(proxy), 0, 0, 0, []
    accounts, histories = {}, {}

    async def one(finding):
        nonlocal done, added, read
        try:
            match = re.fullmatch(r"https?://(?:www\.)?github\.com/([A-Za-z0-9-]{1,39})/?", finding.url)
            if match:
                login = match[1].lower()
                accounts.setdefault(login, asyncio.ensure_future(github(fetch, login)))
                found = dict(await accounts[login])
            else:
                found = {}
                try:
                    status, final, body = await fetch.get(finding.url, PAGE_LIMIT)
                    if status == 200 and body:
                        found = await asyncio.get_running_loop().run_in_executor(None, read_page, body, final, finding.query)
                except Exception:  # noqa: BLE001 - sayfa okunmasa da ad geçmişi ayrı adresten gelir
                    pass
                history = former_names(fetch, finding.url, found.get("page_title", ""))
                if history:
                    key, job = history
                    if key not in histories:
                        histories[key] = asyncio.ensure_future(job())
                    try:
                        names = await histories[key]
                        if names:
                            found["former_names"] = names
                    except Exception:  # noqa: BLE001 - "geçmişi yok" sanılmasın
                        finding.extra["former_names_note"] = "Okunamadı. Site yanıt vermedi veya istek sınırı koydu."
            if found:
                read += 1
                added += _add(finding.extra, found)
            image = found.get("_image")
            if image and not DEFAULT_IMAGE.search(image):
                _, _, data = await fetch.get(image, IMAGE_LIMIT)
                value = await asyncio.get_running_loop().run_in_executor(None, dhash, data)
                if value is not None:
                    images.append((finding, value))
        except Exception:  # noqa: BLE001 - tek sayfa bütün taramayı durdurmasın
            pass
        finally:
            done += 1
            progress(done, len(chosen))
    try:
        await asyncio.gather(*(one(f) for f in chosen))
    finally:
        await fetch.close()

    def site(finding):
        return ".".join((urlparse(finding.url).hostname or "").split(".")[-2:])
    pairs = 0
    for i, (left, a) in enumerate(images):
        for right, b in images[i + 1:]:
            if site(left) != site(right) and (a ^ b).bit_count() <= SAME_IMAGE:
                pairs += 1
                for one_, other in ((left, right), (right, left)):
                    names = one_.extra.setdefault("similar_image_on", [])
                    if other.site not in names:
                        names.append(other.site)
    return {"added": added, "read": read, "pairs": pairs, "total": len(chosen), "found": found_total}


def _snapshots(session, url):
    """Ayrıntılı liste kapalıysa: birkaç tarihe en yakın kayıtları hafif servisten sorar."""
    found, unsure = set(), False
    for year in ("1996", "2012", "2016", "2020", str(datetime.now().year + 1)):
        for _ in range(2):
            reply = session.get("https://archive.org/wayback/available", params={"url": url, "timestamp": year}, timeout=12)
            data = json.loads(reply.text) if reply.status_code == 200 else {"error": reply.status_code}
            if not data.get("error"):
                break
        if data.get("error"):
            unsure = True  # servisin kendi zaman aşımı "kayıt yok" demek değildir
            continue
        closest = (data.get("archived_snapshots") or {}).get("closest") or {}
        if closest.get("available") and str(closest.get("status")) == "200" and re.fullmatch(r"\d{14}", str(closest.get("timestamp"))):
            found.add(closest["timestamp"])
    if unsure and not found:
        raise OSError("arşiv zaman aşımı")
    return sorted(found)


def archive(url, proxy=None):
    """Wayback Machine'deki kayıtların özeti; yalnızca kullanıcı istediğinde çağrılır."""
    from curl_cffi import requests

    if not re.match(r"https?://\S+$", url or ""):
        return {"error": "Bu bulgunun arşivde aranacak bir adresi yok."}
    partial = False
    session = requests.Session(headers={"User-Agent": "BeginnerOSINT"}, proxy=proxy, trust_env=False)
    try:
        reply = session.get("https://web.archive.org/cdx/search/cdx", params={
            "url": url, "output": "json", "fl": "timestamp", "filter": "statuscode:200", "collapse": "timestamp:6", "limit": "600"},
            timeout=20)
        if reply.status_code != 200:
            raise OSError(reply.status_code)
        stamps = [r[0] for r in (json.loads(reply.text) if reply.text.strip() else [])[1:] if re.fullmatch(r"\d{14}", r[0])]
    except (OSError, ValueError, IndexError, TypeError):  # bu servis sık sık istek sınırı koyar
        partial = True
        try:
            stamps = _snapshots(session, url)
        except (OSError, ValueError):
            return {"error": "İnternet arşivi şu an yanıt vermiyor veya istek sınırı koydu. Birkaç dakika sonra yeniden dene."}
    years = {}
    for stamp in stamps:
        years.setdefault(stamp[:4], stamp)
    chosen = dict(years)
    if stamps and stamps[-1] not in years.values():
        chosen["son"] = stamps[-1]

    def day(stamp):
        return f"{stamp[6:8]}.{stamp[4:6]}.{stamp[:4]}"
    return {"count": len(stamps), "partial": partial, "first": day(stamps[0]) if stamps else "", "last": day(stamps[-1]) if stamps else "",
            "links": [["En yeni" if k == "son" else k, f"https://web.archive.org/web/{s}/{url}"] for k, s in chosen.items()][-14:]}
