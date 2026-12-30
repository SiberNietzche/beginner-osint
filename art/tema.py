"""Arayüzün simgelerini, kapak görselini ve program simgesini üretir: python art/tema.py"""
import math
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "ui" / "art"
RED, IVORY, SHADE = "#a9060f", "#f7e9b8", "#c4ad72"
ICONS = {
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c.6-4.6 3.6-7 8-7s7.400 2.400 8 7"/>',
    "search": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="m15.500 15.500 5.500 5.500"/>',
    "message": '<path d="M3 5.500h18v13H3z"/><path d="m3.500 6 8.500 7 8.500-7"/>',
    "phone": '<rect x="6.500" y="2.500" width="11" height="19" rx="1.500"/><path d="M10.500 18.500h3"/>',
    "target": '<circle cx="12" cy="12" r="7.500"/><circle cx="12" cy="12" r="2"/><path d="M12 1.500v4M12 18.500v4M1.500 12h4M18.500 12h4"/>',
    "category": '<path d="M3 3h7.500v7.500H3zM13.500 3H21v7.500h-7.500zM3 13.500h7.500V21H3zM13.500 13.500H21V21h-7.500z"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 2.700 4 5.700 4 9s-1 6.300-4 9c-3-2.700-4-5.700-4-9s1-6.300 4-9"/>',
    "case": '<path d="M3 6h6.500l2 2.500H21V20H3z"/><path d="M3 11.500h18"/>',
    "telegram": '<path d="m2.500 11.500 19-8-3.500 17-6.500-5z"/><path d="m21.500 3.500-10 12v5l3-2.700"/>',
    "social": '<circle cx="6" cy="12" r="2.800"/><circle cx="18" cy="5.500" r="2.800"/><circle cx="18" cy="18.500" r="2.800"/><path d="m8.500 10.700 7-3.900M8.500 13.300l7 3.900"/>',
    "code": '<path d="m8 6-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"/>',
    "game": '<path d="M7 7h10c3 0 4.500 3.500 4.500 7.500 0 3.500-3 4-4.500 1.500l-.700-1H7.700L7 16c-1.500 2.500-4.500 2-4.500-1.500C2.500 10.500 4 7 7 7z"/><path d="M8 9.500v3M6.500 11h3M16 11h.010"/>',
    "art": '<path d="M3 4h18v16H3z"/><circle cx="8.500" cy="9" r="1.700"/><path d="m3.500 18 5.500-5 3.500 3 4-4.500 4.500 4.500"/>',
    "forum": '<path d="M2.500 4h13v9h-7L5 16v-3H2.500z"/><path d="M18.500 8.500h3v9H19v3l-3.500-3h-5"/>',
    "music": '<circle cx="6.500" cy="18" r="3"/><circle cx="17.500" cy="16" r="3"/><path d="M9.500 18V5.500l11-2V16"/>',
    "video": '<path d="M2.500 5.500h19v13h-19z"/><path d="m10 9 5 3-5 3z"/>',
    "shop": '<path d="M4 8h16l1 13H3z"/><path d="M8 10.500V7a4 4 0 0 1 8 0v3.500"/>',
    "finance": '<path d="M3 21h18M5 17V11M10 17V6M15 17v-8M20 17V3"/>',
    "learn": '<path d="M12 6c-2.500-2-5.500-2.500-9-2v14.500c3.500-.5 6.500 0 9 2 2.500-2 5.500-2.500 9-2V4c-3.500-.5-6.500 0-9 2zM12 6v14.500"/>',
    "life": '<path d="M12 20.500C5 15.500 2.500 12 2.500 8.500 2.500 5.500 4.700 3.500 7.200 3.500c2 0 3.800 1.200 4.800 3 1-1.800 2.800-3 4.800-3 2.500 0 4.700 2 4.700 5 0 3.500-2.500 7-9.500 12z"/>',
    "adult": '<circle cx="12" cy="12" r="9.500"/><path d="M7.500 9.500 9 8.500v7M14.500 12a1.700 1.700 0 1 0 0-3.500 1.700 1.700 0 0 0 0 3.500zm0 0a1.900 1.900 0 1 0 0 3.800 1.900 1.900 0 0 0 0-3.800z"/>',
    "other": '<circle cx="5" cy="12" r="1.600"/><circle cx="12" cy="12" r="1.600"/><circle cx="19" cy="12" r="1.600"/>',
}
# Hançer dikey çizilir; başlangıç noktası iki hançerin kesiştiği yerdir.
DAGGER = f'''<path d="M0-330C-9-290-19-230-20-150L-23 120H0z" fill="{IVORY}"/><path d="M0-330C9-290 19-230 20-150L23 120H0z" fill="{SHADE}"/>
<path d="M-78 104c4 24 20 34 44 30h68c24 4 40-6 44-30 14 34-8 58-40 54h-76c-32 4-54-20-40-54z" fill="{IVORY}"/><path d="M0 134h34c24 4 40-6 44-30 14 34-8 58-40 54H0z" fill="{SHADE}"/>
<path d="M-15 160h30l5 118h-40z" fill="#2a1512"/><path d="M-17 186l34 12M-18 212l36 12M-19 238l38 12" stroke="{SHADE}" stroke-width="5"/><circle cy="296" r="25" fill="{IVORY}"/><path d="M0 271a25 25 0 0 1 0 50z" fill="{SHADE}"/>'''


def hero():
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1100" preserveAspectRatio="xMidYMid slice"><path fill="{RED}" d="M0 0h900v1100H0z"/>
<path d="M286 268C292 150 306 84 338 76c60-16 164-16 224 0 32 8 46 74 52 192z"/><path d="M70 300C190 232 300 246 450 246s260-14 380 54c-90 76-220 96-380 96S160 376 70 300z"/>
<path d="M300 340h300c0 90 8 150 44 186 110 40 176 130 206 270l60 304H-10l60-304c30-140 96-230 206-270 36-36 44-96 44-186z"/>
<path d="M288 262c100 22 224 22 324 0" fill="none" stroke="{RED}" stroke-width="7"/>
<g transform="translate(450 690) rotate(36)">{DAGGER}</g><g transform="translate(450 690) rotate(-36)">{DAGGER}</g></svg>'''


def mark():
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-300 -330 600 600"><g transform="rotate(42)">{DAGGER}</g><g transform="rotate(-42)">{DAGGER}</g></svg>'


def app_icon():
    size = 1024
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, size - 1, size - 1), 150, fill=RED)
    for angle in (45, -45):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

        def put(points, fill):
            d.polygon([(512 + 1.25 * (x * c - y * s), 512 + 1.25 * (x * s + y * c)) for x, y in points], fill=fill)
        put([(-44, -200), (0, -345), (44, -200), (44, 140), (-44, 140)], "#000000")
        put([(0, -325), (-30, -200), (-30, 130), (0, 130)], IVORY)
        put([(0, -325), (30, -200), (30, 130), (0, 130)], SHADE)
        put([(-105, 130), (105, 130), (105, 172), (-105, 172)], IVORY)
        put([(-26, 172), (26, 172), (26, 310), (-26, 310)], "#000000")
    im.save(ROOT / "app" / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    for name, body in ICONS.items():
        (OUT / f"{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{IVORY}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{body}</svg>', "utf-8")
    (OUT / "hero.svg").write_text(hero(), "utf-8")
    (OUT / "mark.svg").write_text(mark(), "utf-8")
    app_icon()
