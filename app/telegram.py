"""Herkese açık bir Telegram kanalının web önizlemesinde (t.me/s/...) kelime arar. Hesap ve aracı servis kullanmaz."""
import re

CHANNEL = re.compile(r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/(?:s/)?([a-z]\w{3,31})(?:[/?#].*)?|@?([a-z]\w{3,31})", re.I)
PAGES = 3


def channel_name(text):
    match = CHANNEL.fullmatch(str(text).strip())
    name = match and (match[1] or match[2])
    return None if not name or name.lower() in ("joinchat", "addstickers", "share") else name


def read(html):
    """(kanal adı, iletiler, daha eskisi için imleç)"""
    from bs4 import BeautifulSoup

    soup, messages = BeautifulSoup(html, "lxml"), []
    title = soup.select_one(".tgme_channel_info_header_title")
    for box in soup.select(".tgme_widget_message[data-post]"):
        post, body, when, views = str(box["data-post"]), box.select_one(".js-message_text"), box.select_one("time[datetime]"), box.select_one(".tgme_widget_message_views")
        if not re.fullmatch(r"\w+/\d+", post):
            continue
        for br in body.find_all("br") if body else ():
            br.replace_with("\n")
        messages.append({"id": int(post.split("/")[1]), "url": "https://t.me/" + post, "text": body.get_text().strip()[:1500] if body else "",
                         "date": str(when["datetime"])[:16].replace("T", " ") if when else "", "views": views.get_text(strip=True) if views else ""})
    older = soup.select_one("a.tme_messages_more[data-before]")
    return title.get_text(" ", strip=True) if title else None, messages, str(older["data-before"]) if older else None


def search(channel, words, before=None, proxy=None):
    from curl_cffi import requests

    name, words = channel_name(channel), " ".join(str(words).split())[:200]
    if not name:
        return {"error": "Kanal adını @kanal veya t.me/kanal biçiminde yaz. Davet bağlantısı (t.me/+...) olan özel gruplar aranamaz."}
    if not words:
        return {"error": "Aranacak kelimeyi yaz."}
    found, title = {}, None
    session = requests.Session(impersonate="chrome", proxy=proxy, trust_env=False)
    try:
        for _ in range(PAGES):
            params = {"q": words, **({"before": before} if before else {})}
            reply = session.get(f"https://t.me/s/{name}", params=params, timeout=20)
            if reply.status_code != 200:
                raise OSError(reply.status_code)
            if "/s/" not in str(reply.url):  # Telegram, önizlemesi olmayanı iletişim sayfasına yönlendirir
                return {"error": f"@{name} herkese açık bir kanal değil, web önizlemesi kapalı veya böyle bir kanal yok."}
            header, messages, cursor = read(reply.text)
            title = title or header
            for message in messages:
                found.setdefault(message["id"], message)
            before = cursor if cursor and cursor != before else None
            if not before:
                break
    except (OSError, ValueError):
        if not found:
            return {"error": "Tor üzerinden ulaşılamadı. Tor açık mı ve 9050 kapısını kullanıyor mu, denetle." if proxy else "Telegram şu an yanıt vermedi. Biraz sonra yeniden dene."}
    finally:
        session.close()
    return {"channel": name, "title": title or name, "messages": [found[k] for k in sorted(found, reverse=True)], "before": before}
