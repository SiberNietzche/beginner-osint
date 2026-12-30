"""Kılavuzun PDF halini üretir: python tools/guide_pdf.py DIL   (Playwright ister)

PDF, dosya bağlantılarını tam yoluyla yazar; bu yol bilgisayardaki kullanıcı adını içerir. Bu yüzden bağlantılar önce kaldırılır.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root, lang = Path(__file__).resolve().parent.parent, sys.argv[1]
target = root / "kilavuz" / f"Beginner-OSINT-{lang}.pdf"
target.parent.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page()
    page.goto((root / "app/ui/guide" / f"{lang}.html").as_uri())
    page.evaluate("document.querySelectorAll('a:not([href^=\"#\"])').forEach(a => a.removeAttribute('href'))")
    page.pdf(path=str(target), prefer_css_page_size=True, print_background=True)
    browser.close()
if b"file:" in target.read_bytes() or str(Path.home().name).encode() in target.read_bytes():
    target.unlink()
    raise SystemExit("PDF yerel yol içeriyor, silindi")
