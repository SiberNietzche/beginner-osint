"""Kılavuzun ekran görüntülerini üç dilde üretir: python tools/guide_shots.py KATALOG.json CIKTI_KLASORU [dil]

Arayüzü sahte bir Api ile Edge'de açar; ağa istek gitmez, bütün kişi, hesap ve adresler uydurmadır.
Playwright ister (pip install playwright). KATALOG: programın ürettiği catalog-*.json.
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

UI = Path(__file__).resolve().parent.parent / "app" / "ui"
MOCK = """
window.__ev = []; window.__cat = CATALOG; window.__state = STATE; const no = async () => true;
const meta = {id:'x', name:'DEMO', query:'demo_gezgin', kind:'username', hits:9, decided:3, evidence:1, updated:'2026-01-15T14:20:00'};
window.pywebview = {api:{info:async () => window.__state, catalog:async () => window.__cat, poll:async () => ({events:window.__ev.splice(0), update:{state:'current', text:'Motor güncel'}}),
  set_lang:no, set_unsaved:no, accept_terms:no, start:async () => ({ok:true}), stop:no, pause:no, resume:no, review:no, archive:no, open_guide:no, set_auto:no,
  cases:async () => [{...meta, name:window.__caseName}, {...meta, id:'y', name:'demo@example.com', query:'demo@example.com', kind:'email', hits:4, decided:4, evidence:2, updated:'2026-01-12T10:05:00'}],
  preview:async () => ({ok:true}), telegram:async () => window.__tg, network:async () => window.__net, ip_text:async () => window.__mail}};
"""
SITES = [("GitHub", "Found", {"name": "Demo Gezgin", "location": "Ankara", "website": "https://example.com/blog", "created_at": "2016-04-11", "followers": "42", "bio": "Travel notes, maps, open data"}),
         ("Bluesky", "Found", {"name": "Demo Gezgin", "bio": "Travel notes, maps, open data", "former_names": "demo.gezgin.example (03.05.2024)\ndemo_g.example (11.09.2023)", "followers": "118"}),
         ("Reddit", "Found", {"created_at": "2018-09-02", "verified": "true"}), ("Mastodon", "Found", {"name": "D. Gezgin", "location": "Ankara"}),
         ("Telegram", "Channel found", {"page_title": "Demo Gezgin"}), ("Steam", "Found", {"name": "gezgin42", "location": "Oslo"}),
         ("SoundCloud", "Needs review", {}), ("Chess.com", "Needs review", {}), ("Wayback Machine", "Archived URL found", {})]


def rows(partial=False):
    out = []
    for i, (site, label, fields) in enumerate(SITES):
        out.append({"t": "row", "i": None if partial else i, "site": site, "status": "found", "label": label, "explain": "", "url": f"https://example.com/{site.split('.')[0].lower().replace(' ', '-')}/demo_gezgin",
                    "cat": "social", "conf": .9, "err": "", "src": "demo", "fields": fields, "decision": {0: "relevant", 1: "relevant", 5: "unrelated"}.get(i) if not partial else None,
                    "note": "", "evidence": [], "query": "demo_gezgin", "info": False})
    kinds = [("blocked", "Blocked", "HTTP 403"), ("rate_limited", "Rate limited", "HTTP 429"), ("error", "Error", "timeout"), ("unknown", "Inconclusive", "HTTP 302")] + [("not_found", "No match", "")] * 16
    for i in range(170 if partial else 291):
        status, label, err = kinds[i * 7 % len(kinds)]
        out.append({**out[0], "i": None if partial else i + 9, "site": f"site-{i + 1:03}.example", "url": f"https://site-{i + 1:03}.example/demo_gezgin", "status": status, "label": label, "err": err, "fields": {}, "decision": None})
    return out


INSIGHT = {"pairs": [{"kind": "mutual", "a": 0, "b": 1}, {"kind": "image", "a": 0, "b": 3}, {"kind": "claim", "a": 4, "b": 0}],
           "leads": [{"url": "https://example.com/video/demo_gezgin_tv", "host": "example.com", "handle": "demo_gezgin_tv", "from": [0, 1]}],
           "conflicts": [{"field": "location", "severity": "major", "a": 0, "b": 5, "left": "Ankara", "right": "Oslo"}], "flags": [],
           "events": [{"i": 0, "kind": "created", "date": "2016-04-11", "subject": "GitHub"}, {"i": 2, "kind": "created", "date": "2018-09-02", "subject": "Reddit"}]}
PHONE = [{"t": "row", "i": 0, "site": "Phone analysis", "status": "found", "label": "Phone number analysis", "explain": "", "url": None, "cat": "analysis", "conf": None, "err": "", "src": "demo", "query": "+447700900123",
          "fields": {"e164": "+447700900123", "valid": "true", "international": "+44 7700 900123", "national": "07700 900123", "nsn": "7700900123", "region": "GB", "country_name": "United Kingdom", "number_type": "MOBILE"}, "decision": None, "note": "", "evidence": [], "info": True},
         {"t": "row", "i": 1, "site": "OpenStreetMap", "status": "not_found", "label": "No match", "explain": "", "url": None, "cat": "phone-listing", "conf": None, "err": "", "src": "osm", "query": "+447700900123", "fields": {}, "decision": None, "note": "", "evidence": [], "info": False}]
TG = {"title": "Demo Kanal", "channel": "demo_kanal", "before": "10", "messages": [
    {"id": 31, "url": "https://example.com/demo_kanal/31", "date": "2026-01-14 09:30", "views": "1.2K", "text": "Demo: yeni harita verisi yayımlandı. / New map data released. / Daneyên nexşeyê hatin weşandin."},
    {"id": 27, "url": "https://example.com/demo_kanal/27", "date": "2026-01-09 17:05", "views": "980", "text": "Demo: harita atölyesi, map workshop, atolyeya nexşeyê."}]}
NET = {"title": "8.8.8.8", "kind": "ip", "ips": [], "links": [["Shodan", "https://example.com"], ["VirusTotal", "https://example.com"]], "sections": [
    {"title": "Kayıt bilgisi (RDAP)", "rows": [["Adres aralığı", "8.8.8.0 - 8.8.8.255"], ["Kayıtlı kurum", "Google LLC"], ["Kötüye kullanım adresi", "network-abuse@google.com"]]},
    {"title": "Ağ", "rows": [["Duyurulan ağ", "8.8.8.0/24"], ["Ağı işleten", "AS15169 GOOGLE"]]},
    {"title": "Yaklaşık konum", "rows": [["Ülke", "United States"], ["İnternet sağlayıcısı", "Google LLC"]], "note": "Yaklaşık ağ konumudur. Kişinin veya cihazın yerini göstermez, başka bir şehri gösterebilir."},
    {"title": "Ters DNS", "rows": [["Ters DNS adı", "dns.google"]]}]}
MAIL = {"title": "E-posta başlığı", "kind": "mail", "links": [], "ips": ["203.0.113.25"], "sections": [
    {"title": "Bulunan IP adresleri", "rows": [["Postayı teslim eden adres", "203.0.113.25, mail.example.com"]], "note": "Zincirdeki ilk adres gönderenin bağlantısı veya kullandığı posta sunucusu olabilir. Hangisi olduğunu kaydına bakarak ayır. Yalnızca \"teslim eden adres\"i senin posta sunucun yazar. Ondan eski satırları ve bildirilen IP'yi gönderen uydurmuş olabilir."},
    {"title": "Güvenlik denetimi", "rows": [["SPF", "geçti"], ["DKIM", "geçti"], ["DMARC", "GEÇMEDİ"], ["Dikkat", "DMARC denetimi geçmedi. Gönderen adresi taklit edilmiş olabilir."]], "note": ""},
    {"title": "Postanın yolu, eskiden yeniye", "rows": [["1. 14.01.2026 09:12 UTC", "bilinmiyor, 10.0.0.5 (yerel adres) → mail.example.com"], ["2. 14.01.2026 09:12 UTC", "mail.example.com, 203.0.113.25 → mx.example.net"]]}]}
CASE = {"tr": "Demo inceleme", "en": "Demo review", "ku": "Nirxandina demo"}
MARK = """marks => { document.querySelectorAll('.gmark').forEach(e => e.remove()); const host = document.querySelector('dialog[open]') || document.body;
  marks.forEach((sel, i) => { const e = typeof sel === 'string' ? document.querySelector(sel) : null; if (!e) throw Error('yok: '+sel); const r = e.getBoundingClientRect(); if (!r.width || r.top > innerHeight || r.bottom < 0) throw Error('görünmüyor: '+sel);
    const box = document.createElement('div'), n = document.createElement('div'); box.className = n.className = 'gmark'; const top = Math.max(2, r.top-3), bottom = Math.min(innerHeight-2, r.bottom+3);
    box.style.cssText = `position:fixed;z-index:98;pointer-events:none;margin:0;left:${Math.max(2,r.left-3)}px;top:${top}px;width:${Math.min(innerWidth-4,r.width+6)}px;height:${bottom-top}px;border:2px solid #35c4ff;border-radius:5px`;
    n.textContent = i+1; n.style.cssText = `position:fixed;z-index:99;pointer-events:none;margin:0;left:${Math.min(innerWidth-32,Math.max(2,r.right-13))}px;top:${Math.max(2,top-13)}px;width:28px;height:28px;border-radius:50%;background:#35c4ff;color:#001018;font:700 16px/28px "Segoe UI";text-align:center;box-shadow:0 0 0 2px #001018`;
    host.append(box, n); }); }"""


def shoot(page, out, name, marks=()):
    page.wait_for_timeout(350)
    page.evaluate(MARK, list(marks))
    page.screenshot(path=str(out / f"{name}.png"))
    page.evaluate("document.querySelectorAll('.gmark').forEach(e => e.remove())")


def run(page, base, lang, catalog, out):
    def fresh(terms=True):
        state = {"engine": "0.4.16", "auto": False, "terms": terms, "lang": lang, "previous": None}
        page.goto("about:blank")
        page.goto(base)
        page.evaluate(MOCK.replace("CATALOG", json.dumps(catalog)).replace("STATE", json.dumps(state)) + f"window.__caseName = {json.dumps(CASE[lang])}; window.dispatchEvent(new Event('pywebviewready'))")
        page.wait_for_timeout(500)
    kind = lambda v: page.locator(f"input[name=kind][value={v}]").check(force=True)  # noqa: E731
    scope = lambda v: page.locator(f"input[name=scope][value={v}]").check(force=True)  # noqa: E731
    send = lambda events: (page.evaluate("e => window.__ev.push(...e)", events), page.wait_for_timeout(450))  # noqa: E731

    fresh(False)
    shoot(page, out, "terms", ["#termsLang", "#agree", "#accept"])
    fresh()
    page.fill("#query", "demo_gezgin")
    shoot(page, out, "home", [".keys", ".engine", ".kinds", "#query", ".scopes", "#platforms", "#start"])
    page.fill("#platformFilter", "git")
    shoot(page, out, "platform", ["#platformFilter", "#platformCategory", "#picked", "#platforms"])
    page.fill("#platformFilter", "")
    scope("category")
    shoot(page, out, "category", [".scopes label:nth-child(2)", "#categoryPick"])
    scope("all")
    page.evaluate("document.querySelector('.scopes').scrollIntoView()")
    shoot(page, out, "all", ["#fastDepth", "#depthPick label:nth-child(2)", "#wideDepth", ".brief"])
    page.evaluate("document.querySelector('.steps').scrollTop = 1e5")
    shoot(page, out, "options", ["#pace", "#deep", "#verify", "#recursive", "#tor", "#nsfw"])
    fresh()
    kind("name")
    page.fill("#query", {"tr": "Ayşe Yılmaz", "en": "Jane Smith", "ku": "Azad Yıldız"}[lang] + " 1990")
    shoot(page, out, "name", [".kinds label:nth-child(2)", "#query", "#aliases .chips", "#briefTitle"])

    fresh()
    page.fill("#query", "demo_gezgin")
    scope("all")
    page.click("#start")
    send([{"t": "started"}, {"t": "total", "n": 300}, *rows(True)])
    shoot(page, out, "running", ["#state", "#counts", "#canvas", "#stop", ".tabs"])
    send([{"t": "reset"}, *rows(), {"t": "insight", "data": INSIGHT}, {"t": "done", "stopped": False}])
    shoot(page, out, "results", [".tabs", "#filter", "#list", "#insightOpen", "#counts", ".export.case", ".export:not(.case)"])
    page.click("[data-tab=problem]")
    shoot(page, out, "problem", ["[data-tab=problem]", "#tabHelp", "#list"])
    page.click("[data-tab=found]")
    page.locator(".row", has_text="GitHub").first.click()
    shoot(page, out, "detail", [".head .tag", ".head nav", "#detail section:nth-of-type(1) .actions"])
    page.evaluate("document.querySelector('.verdict').scrollIntoView({block:'end'})")
    page.evaluate("document.querySelector('#detail').scrollTop += 170")
    shoot(page, out, "verdict", [".verdict .actions", ".verdict textarea", "#detail section:last-of-type .actions"])
    page.click("#insightOpen")
    shoot(page, out, "compare", ["#insightList .entry:nth-of-type(1)", "#insightList .entry:nth-of-type(2)"])
    page.click("#insightBox [data-close]")
    page.click("#saveCase")
    page.fill("#caseTitle", CASE[lang])
    shoot(page, out, "savecase", ["#caseTitle", "#caseForm .primary"])
    page.click("#caseName [data-close]")
    page.click("#casesOpen")
    shoot(page, out, "cases", ["#caseList .entry:nth-of-type(1) .primary", "#caseList .entry:nth-of-type(1) .actions button:nth-child(2)"])
    page.click("#casesBox [data-close]")

    fresh()
    kind("email")
    page.fill("#query", "demo@example.com")
    scope("all")
    shoot(page, out, "email", [".kinds label:nth-child(3)", "#query", "#kindHelp", ".brief"])
    kind("phone")
    page.fill("#query", "+447700900123")
    page.click("#start")
    send([{"t": "started"}, {"t": "total", "n": 1}, {"t": "reset"}, *PHONE, {"t": "insight", "data": None}, {"t": "done", "stopped": False}])
    page.evaluate("document.querySelector('#detail').scrollTop = 80")
    shoot(page, out, "phone", ["#detail .card:nth-of-type(2) dl", "#detail .card:nth-of-type(3) ol", "#detail .card:nth-of-type(3) .actions"])

    fresh()
    page.evaluate("([a,b,c]) => { window.__tg = a; window.__net = b; window.__mail = c; }", [TG, NET, MAIL])
    page.click("#tgOpen")
    page.fill("#tgChannel", "@demo_kanal")
    page.fill("#tgWords", "demo")
    page.click("#tgGo")
    shoot(page, out, "telegram", ["#tgChannel", "#tgWords", "#tgGo", "#tgList", "#tgMore"])
    page.click("#tgBox [data-close]")
    page.click("#netOpen")
    page.fill("#netQuery", "8.8.8.8")
    page.click("#netGo")
    shoot(page, out, "net", ["#netQuery", "#netGo", "#netCopy", "#netNote"])
    page.click("#ipText summary")
    page.fill("#ipPaste", "Received: from mail.example.com (mail.example.com [203.0.113.25])\n  by mx.example.net; Wed, 14 Jan 2026 09:12:40 +0000\nFrom: demo@example.com\nSubject: Demo")
    page.click("#ipFind")
    page.wait_for_timeout(300)
    page.evaluate("document.querySelector('#ipText').scrollIntoView()")
    shoot(page, out, "mail", ["#ipPaste", "#ipFind", "#netList .entry"])
    page.click("#netForm [data-close]")
    page.click("#engine")
    shoot(page, out, "engine", ["#lang", "#check", "#auto", "#guide"])
    page.click("#guide")
    shoot(page, out, "quick", ["#fullGuide"])


def main():
    catalog, out = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2])
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(UI))
    handler.log_message = lambda *a: None
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        for lang in sys.argv[3:] or ["tr", "en", "ku"]:
            (out / lang).mkdir(parents=True, exist_ok=True)
            page = browser.new_page(viewport={"width": 1360, "height": 860}, locale="en-GB")
            page.on("pageerror", lambda e: errors.append(f"{lang}: {e}"))
            page.on("console", lambda m: m.type == "error" and errors.append(f"{lang}: {m.text}"))
            run(page, f"http://127.0.0.1:{server.server_port}/index.html", lang, catalog, out / lang)
            page.close()
        browser.close()
    print("hatalar:", errors)


main()
