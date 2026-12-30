"""tools/guide/*.txt ve ekran görüntülerinden kılavuzu üretir: python tools/build_guide.py GORUNTU_KLASORU  (Pillow ister)

Biçim: "## kimlik|başlık", "!ad" görüntü, "*" görüntüdeki numaralar, "-" adımlar, ">" ipucu, "! " uyarı, "=" terim, "?" soru.
"""
import html
import re
import sys
from pathlib import Path

from PIL import Image

HERE, SHOTS = Path(__file__).resolve().parent, Path(sys.argv[1])
OUT = HERE.parent / "app" / "ui" / "guide"
NAMES = {"tr": "Türkçe", "en": "English", "ku": "Kurdî"}
MARKS = {name: marks.count('"') // 2 - 1 for name, marks in re.findall(r'shoot\(page, out, "(\w+)", (\[.*\])\)', (HERE / "guide_shots.py").read_text(encoding="utf-8"))}
MARKS = {k: v + 1 for k, v in MARKS.items()}
LISTS = {"*": ("ol", "marks"), "-": ("ol", "steps"), "=": ("dl", ""), "?": ("div", "faq")}


def build(lang):
    meta, body, toc, opened, image = {}, [], [], None, None
    count = 0

    def close():
        nonlocal opened, count
        if opened:
            if opened == "*" and count != MARKS[image]:
                raise SystemExit(f"{lang} {image}: {count} açıklama, {MARKS[image]} numara")
            body.append(f"</{LISTS[opened][0]}>")
        opened, count = None, 0
    for line in (HERE / "guide" / f"{lang}.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("@"):
            key, value = line[1:].split(" ", 1)
            meta[key] = html.escape(value)
            continue
        text = html.escape(line, quote=False)
        sign = line[:1] if line[1:2] == " " else ""
        if sign not in LISTS or sign != opened:
            close()
        if line.startswith("## "):
            ident, title = text[3:].split("|")
            toc.append((ident, title))
            body.append(f'{"</section>" if len(toc) > 1 else ""}<section id="{ident}"><h2><span>{len(toc)}</span>{title}</h2>')
        elif line.startswith("### "):
            body.append(f"<h3>{text[4:]}</h3>")
        elif sign in LISTS:
            if not opened:
                tag, cls = LISTS[sign]
                if sign == "-" and body[-1].startswith("</ol>"):
                    body.append(f"<h3>{meta['steps']}</h3>")
                body.append(f'<{tag} class="{cls}">' if cls else f"<{tag}>")
                opened = sign
            count += 1
            item = text[2:]
            if sign in "=?":
                a, b = item.split(" | ", 1)
                body.append(f"<dt>{a}</dt><dd>{b}</dd>" if sign == "=" else f"<details open><summary>{a}</summary><p>{b}</p></details>")
            else:
                body.append(f"<li>{item}</li>")
        elif sign == ">":
            body.append(f'<p class="tip">{text[5:]}</p>')
        elif sign == "!":
            body.append(f'<p class="warn">{text[2:]}</p>')
        elif line.startswith("!"):
            image = line[1:]
            target = OUT / "img" / lang / f"{image}.webp"
            target.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(SHOTS / lang / f"{image}.png") as shot:
                shot.convert("RGB").save(target, quality=84, method=4)
                size = shot.size
            body.append(f'<a class="shot" href="img/{lang}/{image}.webp"><img src="img/{lang}/{image}.webp" width="{size[0]}" height="{size[1]}" alt="{toc[-1][1]}"></a>')
        elif line:
            body.append(f"<p>{text}</p>")
    close()
    steps = meta["flow"].split("|")
    icons = ["search", "target", "user", "case"]
    flow = "".join(f'<li><img src="../art/{icons[i]}.svg" alt=""><b>{steps[2 * i]}</b><small>{steps[2 * i + 1]}</small></li>' for i in range(4))
    langs = "".join(f'<a href="{k}.html"{" aria-current=page" if k == lang else ""}>{v}</a>' for k, v in NAMES.items())
    links = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in toc)
    page = f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self' data:">
<title>{meta['title']}</title><link rel="icon" href="data:,"><link rel="stylesheet" href="guide.css"></head><body>
<nav><div class="langs">{langs}</div><h2>{meta['toc']}</h2><ol>{links}</ol></nav>
<main><header><img src="../art/mark.svg" alt=""><h1>{meta['title']}</h1><p>{meta['lead']}</p><p class="note">{meta['note']}</p><ol class="flow">{flow}</ol></header>
{chr(10).join(body)}</section></main></body></html>
"""
    (OUT / f"{lang}.html").write_text(page, encoding="utf-8")
    return [i for i, _ in toc]


OUT.mkdir(parents=True, exist_ok=True)
found = [build(lang) for lang in NAMES]
assert found[0] == found[1] == found[2], "bölümler diller arasında farklı"
print(len(found[0]), "bölüm,", sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) // 1024, "KB")
