#!/usr/bin/env python3
"""Render the promo images from brand.json + templates/ with headless Chrome.

    python3 marketing/render.py              # every variant x format
    python3 marketing/render.py --only A     # one variant
    CHROME=/path/to/chrome python3 marketing/render.py

Writes images/<variant>-<slug>_<format>.png, index.html (a gallery of everything), and
ready/*.md: the copy in copy/*.md with {name}, {jobs}, {as_of}... filled in, ready to paste.
QR codes: a variant with a "url" gets a QR (needs `segno`: uv run --with segno python3 ...);
or drop a PNG at assets/qr/<variant id>.png. Otherwise a dashed placeholder is drawn.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
BRAND = ROOT / "brand.json"
TEMPLATES = ROOT / "templates"
IMAGES = ROOT / "images"
COPY = ROOT / "copy"
READY = ROOT / "ready"
QR_DIR = ROOT / "assets" / "qr"
LOGO = ROOT.parent / "apps" / "desktop" / "src-tauri" / "icons" / "app-icon.svg"

CHROME_CANDIDATES = [
    "google-chrome",
    "chromium",
    "chromium-browser",
    "msedge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_chrome() -> str:
    for c in [os.environ.get("CHROME", ""), *CHROME_CANDIDATES]:
        if c and (shutil.which(c) or Path(c).exists()):
            return shutil.which(c) or c
    sys.exit("Chrome / Edge not found: set CHROME=/path/to/chrome")


def variables(brand: dict) -> dict:
    """What copy may refer to as {key}: the product fields and the live stats."""
    out = {k: v for k, v in brand["product"].items() if not k.startswith("_")}
    out.update({k: v for k, v in brand["stats"].items() if not k.startswith("_")})
    return out


def fill(text: str, values: dict) -> str:
    """Put the live values into copy: '{jobs} 个岗位' -> '611 个岗位'.
    Unknown {x} stay as they are; write {{x}} to print a literal {x}."""

    def one(m: re.Match) -> str:
        if m.group(1):
            return "{" + m.group(1) + "}"
        return str(values.get(m.group(2), m.group(0)))

    return re.sub(r"\{\{(\w+)\}\}|\{(\w+)\}", one, text)


def qr_html(variant: dict) -> str:
    png = QR_DIR / f"{variant['id']}.png"
    if png.exists():
        data = base64.b64encode(png.read_bytes()).decode()
        return f'<div class="qr"><img src="data:image/png;base64,{data}"></div>'
    if variant.get("url"):
        try:
            import segno
        except ImportError:
            sys.exit(
                "variant has a url: run with segno, e.g. uv run --with segno python3 marketing/render.py"
            )
        svg = segno.make(variant["url"], error="m").svg_inline(scale=8, border=0)
        return f'<div class="qr">{svg}</div>'
    return '<div class="qr empty">二维码<br>位置</div>'


def headline_html(text: str) -> str:
    lines = [html.escape(x) for x in text.split("\n")]
    if len(lines) > 1:
        lines[-1] = f"<em>{lines[-1]}</em>"
    return "\n".join(lines)


def body_html(brand: dict, variant: dict, fmt: dict, logo: str) -> str:
    p, cta, stats = brand["product"], brand["cta"], variables(brand)
    brand_row = (
        f'<div class="brand"><div class="logo">{logo}</div>'
        f'<div><div class="brand-name">{html.escape(p["name"])}</div>'
        f'<div class="brand-tag">{html.escape(p["tagline"])} · {html.escape(p["platform"])}</div></div>'
        f'<div class="status">{html.escape(p["status"])}</div></div>'
    )
    headline = f'<div class="headline">{headline_html(fill(variant["headline"], stats))}</div>'
    sub = f'<div class="sub">{html.escape(fill(variant["sub"], stats))}</div>'
    bullets = "".join(f"<li>{html.escape(fill(b, stats))}</li>" for b in variant["bullets"])
    bullets = f'<ul class="bullets">{bullets}</ul>'
    visual_tpl = Template((TEMPLATES / "visuals" / f"{variant['visual']}.html").read_text("utf-8"))
    visual = f'<div class="visual">{visual_tpl.substitute(stats)}</div>'

    if fmt["layout"] == "banner":
        return f'<div class="left">{brand_row}{headline}{sub}</div>{visual}'

    if fmt["qr"]:
        footer = (
            f'<div class="footer"><div class="cta"><div class="big">{html.escape(cta["qr"])}</div>'
            f'<div class="small">{html.escape(cta["note"])}</div></div>{qr_html(variant)}</div>'
        )
    else:
        footer = (
            f'<div class="footer"><div class="cta"><div class="big">{html.escape(cta["xiaohongshu"])}</div>'
            f'<div class="small">{html.escape(cta["note"])}</div></div></div>'
        )
    return brand_row + headline + sub + visual + bullets + footer


def page_html(brand: dict, variant: dict, fmt: dict, logo: str) -> str:
    colors = {f"c_{k}": v for k, v in brand["colors"].items() if not k.startswith("_")}
    return Template((TEMPLATES / "poster.html").read_text("utf-8")).substitute(
        colors,
        product_name=html.escape(brand["product"]["name"]),
        variant_id=variant["id"],
        format_id=fmt["id"],
        w=fmt["w"],
        h=fmt["h"],
        layout=fmt["layout"],
        font_stack=brand["font_stack"],
        disclaimer=html.escape(brand["cta"]["disclaimer"]),
        body=body_html(brand, variant, fmt, logo),
    )


def screenshot(chrome: str, page: Path, out: Path, w: int, h: int) -> None:
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={w},{h}",
            f"--screenshot={out}",
            page.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )


def gallery(brand: dict, rendered: list[tuple[dict, dict, str]]) -> str:
    stats = variables(brand)
    sections = []
    for v in brand["variants"]:
        imgs = [
            f'<figure><img src="images/{name}" loading="lazy"><figcaption>{html.escape(f["label"])} · {f["w"]}×{f["h"]}</figcaption></figure>'
            for vv, f, name in rendered
            if vv["id"] == v["id"]
        ]
        if not imgs:
            continue
        sections.append(
            f"<section><h2>{v['id']} · {html.escape(v['angle'])}</h2>"
            f'<p class="hyp">假设：{html.escape(v["hypothesis"])}</p>'
            f'<p>{html.escape(fill(v["sub"], stats))}</p><div class="grid">{"".join(imgs)}</div></section>'
        )
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{html.escape(brand["product"]["name"])} 推广素材</title>
<style>body{{font-family:{brand["font_stack"]};background:#F7F8FA;color:#111827;margin:0;padding:32px 40px}}
h1{{margin:0 0 4px}} .meta{{color:#6B7280;margin-bottom:24px}} section{{margin:28px 0 40px}}
.hyp{{color:#4F46E5;font-weight:600}} .grid{{display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap}}
figure{{margin:0;background:#fff;border:1px solid #E5E7EB;border-radius:12px;padding:10px}}
figure img{{display:block;max-height:360px;max-width:520px;width:auto;height:auto;border-radius:6px}} figcaption{{font-size:13px;color:#6B7280;margin-top:6px}}</style>
</head><body><h1>{html.escape(brand["product"]["name"])} 推广测试素材</h1>
<div class="meta">数字截至 {stats["as_of"]}：{stats["jobs"]} 个在招岗位 · {stats["companies"]} 家单位 · {stats["sources"]} 个招聘源。由 render.py 从 brand.json 生成。</div>
<p class="meta">文案成品（已填好数字）：{" · ".join(f'<a href="ready/{p.name}">{p.name}</a>' for p in sorted(COPY.glob("*.md")))}</p>
{"".join(sections)}</body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--only", help="variant id(s), comma-separated, e.g. A,C")
    args = ap.parse_args()

    brand = json.loads(BRAND.read_text("utf-8"))
    only = set(args.only.split(",")) if args.only else None
    chrome = find_chrome()
    logo = LOGO.read_text("utf-8").replace('width="1024" height="1024" ', "")
    IMAGES.mkdir(exist_ok=True)

    rendered = []
    with tempfile.TemporaryDirectory() as tmp:
        for v in brand["variants"]:
            for f in brand["formats"]:
                name = f"{v['id']}-{v['slug']}_{f['id']}.png"
                if only and v["id"] not in only:
                    if (IMAGES / name).exists():
                        rendered.append((v, f, name))
                    continue
                page = Path(tmp) / f"{v['id']}_{f['id']}.html"
                page.write_text(page_html(brand, v, f, logo), "utf-8")
                screenshot(chrome, page, IMAGES / name, f["w"], f["h"])
                rendered.append((v, f, name))
                print(f"images/{name}")
    READY.mkdir(exist_ok=True)
    for md in sorted(COPY.glob("*.md")):
        (READY / md.name).write_text(fill(md.read_text("utf-8"), variables(brand)), "utf-8")
        print(f"ready/{md.name}")
    (ROOT / "index.html").write_text(gallery(brand, rendered), "utf-8")
    print("index.html")


if __name__ == "__main__":
    main()
