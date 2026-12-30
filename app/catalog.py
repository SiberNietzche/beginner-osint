"""Motorun binlerce kontrolünü platformlara ve sade kategorilere ayırır.

Öne çıkan platformlar elle tanımlıdır; diğer her site kendi alan adıyla ayrı bir platform olur.
Böylece motor güncellenince eklenen siteler de kendiliğinden seçilebilir hale gelir.
"""
import ipaddress
import json
import re
from pathlib import Path
from urllib.parse import urlparse

import paths

SCHEMA = 2
WIDE_PREFIX = "genis-"  # app/wide.json: Maigret listesinden sınanarak eklenen siteler
CATEGORIES = [
    ("social", "Sosyal medya"), ("message", "Mesajlaşma ve iletişim"), ("video", "Video ve yayın"), ("music", "Müzik"),
    ("game", "Oyun"), ("code", "Yazılım ve teknoloji"), ("art", "Fotoğraf ve tasarım"), ("forum", "Forum ve topluluk"),
    ("shop", "Alışveriş ve iş"), ("learn", "Eğitim ve bilgi"), ("finance", "Finans ve kripto"),
    ("life", "Yaşam, spor ve gezi"), ("other", "Diğer"), ("adult", "Yetişkin"),
]

# id: (ad, kategori, alan adları, ek kontrol kimlikleri)
FEATURED = {
    "telegram": ("Telegram", "message", ["t.me", "telegram.org", "telegram.me", "fragment.com"], []),
    "whatsapp": ("WhatsApp", "message", ["whatsapp.com", "wa.me"], []),
    "discord": ("Discord", "message", ["discord.com", "discordapp.com", "discord.gg", "discord.bio"], []),
    "instagram": ("Instagram", "social", ["instagram.com", "imginn.com"], ["instagram-archives"]),
    "x": ("X (Twitter)", "social", ["x.com", "twitter.com"], ["twitter-archived-profile", "twitter-archived-tweets"]),
    "facebook": ("Facebook", "social", ["facebook.com", "fb.com"], []),
    "tiktok": ("TikTok", "social", ["tiktok.com", "tikbuddy.com"], []),
    "snapchat": ("Snapchat", "social", ["snapchat.com", "bitmoji.com"], []),
    "threads": ("Threads", "social", ["threads.net", "threads.com"], []),
    "linkedin": ("LinkedIn", "social", ["linkedin.com"], []),
    "reddit": ("Reddit", "social", ["reddit.com"], []),
    "pinterest": ("Pinterest", "social", ["pinterest.com"], []),
    "bluesky": ("Bluesky", "social", ["bsky.app", "bsky.social"], []),
    "tumblr": ("Tumblr", "social", ["tumblr.com"], []),
    "vk": ("VK", "social", ["vk.com", "vk.ru"], []),
    "ok": ("OK.ru", "social", ["ok.ru", "odnoklassniki.ru"], []),
    "gravatar": ("Gravatar", "social", ["gravatar.com"], []),
    "linktree": ("Linktree", "social", ["linktr.ee"], []),
    "youtube": ("YouTube", "video", ["youtube.com", "youtu.be"], []),
    "twitch": ("Twitch", "video", ["twitch.tv", "twitch.com", "twitchtracker.com"], []),
    "kick": ("Kick", "video", ["kick.com"], []),
    "vimeo": ("Vimeo", "video", ["vimeo.com"], []),
    "dailymotion": ("Dailymotion", "video", ["dailymotion.com"], []),
    "patreon": ("Patreon", "video", ["patreon.com"], []),
    "spotify": ("Spotify", "music", ["spotify.com"], []),
    "soundcloud": ("SoundCloud", "music", ["soundcloud.com"], []),
    "lastfm": ("Last.fm", "music", ["last.fm", "lastfm.com"], []),
    "bandcamp": ("Bandcamp", "music", ["bandcamp.com"], []),
    "steam": ("Steam", "game", ["steamcommunity.com", "steampowered.com", "steamladder.com", "steamtrades.com"], []),
    "roblox": ("Roblox", "game", ["roblox.com"], []),
    "minecraft": ("Minecraft", "game", ["minecraft.net", "mcuuid.net", "namemc.com", "planetminecraft.com"], ["minecraft"]),
    "xbox": ("Xbox", "game", ["xbox.com", "xboxgamertag.com"], ["xbox-gamertag"]),
    "playstation": ("PlayStation", "game", ["playstation.com", "psnprofiles.com"], ["playstation-network"]),
    "chess": ("Chess.com", "game", ["chess.com"], []),
    "github": ("GitHub", "code", ["github.com", "github.io"], ["github-gists"]),
    "gitlab": ("GitLab", "code", ["gitlab.com"], []),
    "stackoverflow": ("Stack Overflow", "code", ["stackoverflow.com"], []),
    "devto": ("DEV", "code", ["dev.to"], []),
    "behance": ("Behance", "art", ["behance.net"], []),
    "dribbble": ("Dribbble", "art", ["dribbble.com"], []),
    "deviantart": ("DeviantArt", "art", ["deviantart.com"], []),
    "artstation": ("ArtStation", "art", ["artstation.com"], []),
    "flickr": ("Flickr", "art", ["flickr.com"], []),
    "medium": ("Medium", "learn", ["medium.com"], []),
    "duolingo": ("Duolingo", "learn", ["duolingo.com"], []),
    "goodreads": ("Goodreads", "learn", ["goodreads.com"], []),
    "quora": ("Quora", "forum", ["quora.com"], []),
    "amazon": ("Amazon", "shop", ["amazon.com"], []),
    "ebay": ("eBay", "shop", ["ebay.com"], []),
    "etsy": ("Etsy", "shop", ["etsy.com"], []),
    "paypal": ("PayPal", "finance", ["paypal.com", "paypal.me"], []),
    "strava": ("Strava", "life", ["strava.com"], []),
    "tinder": ("Tinder", "life", ["tinder.com"], []),
}
_WORDS = {
    "adult": "nsfw adult porn camming erotic women_health_adult",
    "message": "messaging messenger communication mails email mail chat",
    "code": "coding dev tech programing programming software cybersecurity hacking computers-electronics-and-technology hosting cms it apps git",
    "game": "gaming games gambling chess", "music": "music audio",
    "video": "video streaming movies entertainment creator anime medias media tv cinema",
    "art": "art photo images creative design photography", "finance": "finance crypto donation trading",
    "shop": "shopping business company jobs crm products professional freelance productivity auto e-commerce",
    "learn": "education learning wiki science news blog political books library research history",
    "life": "travel sport sports health fitness medical dating hobby food women_health pets outdoors religion family",
    "social": "social social_media fediverse networking mastodon", "forum": "forum forums community discussion",
}
LOOKUP = {word: cat for cat, words in _WORDS.items() for word in words.split()}
_SECOND = {"co", "com", "org", "net", "gov", "edu", "ac", "gen", "or", "ne", "go", "gob", "nom"}
_SHARED = {"github.io", "gitlab.io", "netlify.app", "vercel.app", "herokuapp.com", "pages.dev", "web.app", "blogspot.com",
           "wordpress.com", "ucoz.ru", "fandom.com", "archive.org", "discourse.group", "proboards.com", "forumotion.com"}


def host_of(url):
    url = re.sub(r"\{[^}]*\}\.?", "", url or "").strip()
    try:
        return (urlparse(url if "://" in url else "https://" + url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def base_domain(host):
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    parts = host.split(".")
    size = 3 if len(parts) > 2 and parts[-2] in _SECOND and len(parts[-1]) == 2 else 2
    base = ".".join(parts[-size:])
    return host if base in _SHARED else base


def category_of(item):
    if getattr(item, "nsfw", False):
        return "adult"
    for word in [item.category, *item.tags]:
        found = LOOKUP.get(str(word).lower())
        if found and found != "forum":
            return found
    return "forum" if any(LOOKUP.get(str(w).lower()) == "forum" for w in [item.category, *item.tags]) else "other"


_DOMAIN = {domain: key for key, (_, _, domains, _) in FEATURED.items() for domain in domains}
_EXTRA = {ident: key for key, (_, _, _, ids) in FEATURED.items() for ident in ids}
_NAME = {re.sub(r"\W", "", name.lower()): key for key, (name, *_) in FEATURED.items()} | {"twitter": "x", "x": "x"}


def platform_of(item):
    """(platform kimliği, görünen ad)"""
    if item.id in _EXTRA:
        key = _EXTRA[item.id]
        return key, FEATURED[key][0]
    hosts = [host_of(getattr(item, "url_main", None)), host_of(getattr(item, "url", None))]
    for host in filter(None, hosts):
        key = _DOMAIN.get(host) or _DOMAIN.get(base_domain(host))
        # Alt alan adındaki forum/viki gibi ayrı topluluklar ana platforma karışmasın.
        if key and (host == base_domain(host) or host.split(".")[0] in ("m", "open", "gist", "old", "api", "mobile", "web", "accounts", "store")
                    or host in _DOMAIN):
            return key, FEATURED[key][0]
    host = next(filter(None, hosts), "")
    named = _NAME.get(re.sub(r"\W", "", item.name.lower().split("(")[0]))
    if named and not host:
        return named, FEATURED[named][0]
    return (host, host) if host else ("ad:" + item.name.lower(), item.name)


def build(sites, modules):
    platforms = {key: {"name": name, "cat": cat, "ids": set(), "username": 0, "email": 0, "phone": 0, "wide": 0}
                 for key, (name, cat, _, _) in FEATURED.items()}
    for item, kind in [(s, "username") for s in sites] + [(m, m.kind) for m in modules]:
        key, name = platform_of(item)
        entry = platforms.setdefault(key, {"name": name, "cat": category_of(item), "ids": set(), "username": 0, "email": 0, "phone": 0, "wide": 0})
        entry["ids"].add(item.id)
        if not getattr(item, "loud", False):
            entry["wide" if item.id.startswith(WIDE_PREFIX) else kind] += 1
        if entry["cat"] == "other" and key not in FEATURED:
            entry["cat"] = category_of(item)
    return platforms


def stamp():
    """Önbellek adı: liste biçimi veya geniş site listesi değişince yenilenir."""
    try:
        return f"{SCHEMA}-{paths.WIDE.stat().st_size}"
    except OSError:
        return str(SCHEMA)


def wide_sites(db):
    """Motorda bulunmayan ek siteler. Motor güncellenip aynı siteyi eklerse motorunki geçerli olur."""
    from consensus_osint.core.sitesdb import Site

    try:
        rows = json.loads(paths.WIDE.read_text(encoding="utf-8"))["sites"]
    except (OSError, ValueError, KeyError):
        return []
    known = {host_of(s.url) for s in db.sites} | {host_of(s.url_main) for s in db.sites}
    out = []
    for row in rows:
        try:
            site = Site.from_dict(row)
        except TypeError:
            continue
        if host_of(site.url) not in known:
            out.append(site)
    return out


def extend(db):
    """Geniş listeyi motorun veritabanına yalnızca bu tarama için ekler."""
    for site in wide_sites(db):
        db.sites.append(site)
        db._by_id[site.id] = site
    return db


def load():
    """Etkin motorun açık olan bütün kontrolleri. Önce use_engine çağrılmış olmalıdır."""
    from consensus_osint.core.modules import all_modules
    from consensus_osint.core.sitesdb import SiteDB

    sites = [s for s in extend(SiteDB.load()).select(id_type="username", include_nsfw=True)]
    return build(sites, [m for m in all_modules() if not m.disabled_reason])


def resolve(platform_ids, category, wide=False):
    """Seçime giren kontrol kimlikleri ve yetişkin içerik gerekip gerekmediği."""
    chosen = [p for key, p in load().items() if key in platform_ids or (category and p["cat"] == category)]
    ids = set().union(*(p["ids"] for p in chosen)) if chosen else set()
    if category and not wide:
        ids = {i for i in ids if not i.startswith(WIDE_PREFIX)}
    return ids, any(p["cat"] == "adult" for p in chosen)


def write(path):
    rows = [[key, p["name"], p["cat"], p["username"], p["email"], p["phone"], int(key in FEATURED), p["wide"]]
            for key, p in load().items() if p["username"] + p["wide"] + p["email"] + p["phone"] or key in FEATURED]
    Path(path).write_text(json.dumps({"schema": SCHEMA, "categories": CATEGORIES, "platforms": rows}, ensure_ascii=False), encoding="utf-8")
