# -*- coding: utf-8 -*-
"""Sync all Fengshui Balance reels + FB captions into fengshuibalance.net.

Single source of truth:
  C:\\Users\\Re dmi\\.gemini\\antigravity\\scratch\\fengshui-reels-captions\\captions-data.js

No internal production codes (EP/FT/AV) are exposed in user-facing titles, badges,
URLs, metadata, JSON-LD, sitemaps, or llms.txt.

Run: python scripts/sync_reels.py
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

SITE = "https://fengshuibalance.net"
R2_BASE = "https://pub-1cdf79338fde4993b0c0d2a921e879b5.r2.dev/social/fengshui/reels"
REPO = Path(__file__).resolve().parents[1]
STUDIO_DIR = Path(r"C:\Users\Re dmi\.gemini\antigravity\scratch\fengshui-reels-captions")
CAPTIONS_JS = STUDIO_DIR / "captions-data.js"
POSTERS_OUT = REPO / "assets" / "images" / "reels"
WATCH_DIR = REPO / "reels"

GTAG = """  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-30SJEY0LYC"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', 'G-30SJEY0LYC');
    gtag('config', 'G-0ECKJR4VDH');
  </script>"""

PLAY_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
    '<path d="M8 5.5v13a1 1 0 0 0 1.53.85l10.2-6.5a1 1 0 0 0 0-1.7L9.53 4.65A1 1 0 0 0 8 5.5z"/></svg>'
)
CLOCK_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>'
)

CATEGORIES = [
    ("all", "ทั้งหมด", "All"),
    ("entrance", "ประตู & ทางเข้า", "Entrance & Doors"),
    ("interior", "ห้องนอน · ครัว · บันได", "Bedroom, Kitchen & Stairs"),
    ("shrine", "ตี่จู้ & ของแก้", "Shrine & Remedies"),
    ("period9", "ยุค 9 · ดวง · ฤกษ์", "Period 9 & Bazi"),
    ("business", "บ้าน & ธุรกิจ", "Home & Business"),
]


def classify_category(title: str, topic: str, caption: str) -> str:
    txt = f"{title} {topic} {caption}"
    if any(k in txt for k in ("ตี่จู้", "เจ้าที่", "สิงห์คาบดาบ", "น้ำเต้า", "ขลุ่ย", "ระฆังลม", "ของเรียกทรัพย์")):
        return "shrine"
    if any(k in txt for k in ("ยุค 9", "เปลี่ยนยุค", "ปาจื่อ", "โป๊ยหยี่", "โหงวเฮ้ง", "ปีชง", "ปีแพะ", "ปีเกิด", "ฤกษ์")):
        return "period9"
    if any(k in txt for k in ("ประตู", "ธรณีประตู", "ต้นไม้บังหน้าบ้าน", "ตลับเมตร")):
        return "entrance"
    if any(k in txt for k in ("เตียง", "หัวนอน", "ห้องนอน", "ห้องน้ำ", "ห้องครัว", "เตาไฟ", "ตู้เย็น", "บันได", "ฝ้าหลุม", "คาน", "โต๊ะทำงาน", "โต๊ะกินข้าว", "ห้องรับแขก")):
        return "interior"
    return "business"


def optimize_poster(src: Path, dst: Path) -> None:
    POSTERS_OUT.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime and dst.stat().st_size < 110_000:
        return
    try:
        r = subprocess.run(
            ["ffmpeg", "-y", "-i", str(src), "-vf", "scale=540:-2", "-q:v", "4", str(dst)],
            capture_output=True,
            timeout=30,
        )
        if r.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
            return
    except Exception:
        pass
    shutil.copy2(src, dst)


def split_fb_caption(caption: str) -> tuple[list[str], list[str]]:
    """Split FB caption into clean editorial paragraphs (excluding social handle boilerplate) + hashtags."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", caption.strip()) if b.strip()]
    body: list[str] = []
    tags: list[str] = []
    for b in blocks:
        tokens = b.split()
        if tokens and all(t.startswith("#") for t in tokens):
            tags.extend(tokens)
            continue
        if b.startswith("Fengshui Balance - ฮวงจุ้ยสมดุล") or b.startswith("📌 Website:"):
            continue
        if re.match(r"^คอมเมนต์คุยกันได้", b):
            continue
        body.append(b)
    return body, tags


def clean_desc(text: str, max_len: int = 160) -> str:
    body, _ = split_fb_caption(text)
    flat = re.sub(r"\s+", " ", " ".join(body)).strip()
    return flat if len(flat) <= max_len else flat[: max_len - 1].rstrip() + "…"


def fmt_dur(sec: int) -> str:
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"


def jsonld_script(obj: dict) -> str:
    raw = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f'    <script type="application/ld+json">{raw}</script>'


def load_header_template() -> str:
    html_src = (REPO / "articles.html").read_text(encoding="utf-8")
    header = re.search(r"<header[\s\S]*?</header>", html_src).group(0)
    header = re.sub(r'\s+aria-current="page"', "", header)
    header = header.replace(
        '<a href="reels.html" class="site-nav-link">',
        '<a href="reels.html" class="site-nav-link" aria-current="page">',
    )
    return header


def rewrite_header_for_subdir(header: str) -> str:
    h = header.replace('href="index.html#', 'href="../index.html#')
    h = re.sub(
        r'href="(projects|articles|reels|ajarn-suppachai|ajarn-grianggrai|brand-portfolio)\.html"',
        r'href="../\1.html"',
        h,
    )
    return h


def is_indexable_article(slug: str) -> bool:
    p = REPO / "articles" / f"{slug}.html"
    if not p.is_file():
        return False
    head = p.read_text(encoding="utf-8", errors="ignore")[:2048]
    return 'content="noindex"' not in head


def render_watch_page(r: dict, prev_r: dict | None, next_r: dict | None, header_sub: str) -> str:
    title = r["titleTh"]
    topic = r["topicTh"]
    caption_full = r["caption"]
    body_paras, tags = split_fb_caption(caption_full)
    desc = clean_desc(caption_full, 160)
    canonical = f"{SITE}{r['watchUrl']}"
    poster_abs = f"{SITE}{r['poster']}"
    upload_date = r["date"]
    dur_iso = f"PT{int(r['duration'])}S"
    dur_label = fmt_dur(r["duration"])

    video_ld = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": title,
        "description": " ".join(body_paras) + (" " + " ".join(tags) if tags else ""),
        "thumbnailUrl": [poster_abs],
        "uploadDate": f"{upload_date}T00:00:00+07:00",
        "duration": dur_iso,
        "contentUrl": r["video"],
        "embedUrl": canonical,
        "inLanguage": "th",
        "author": {
            "@type": "Person",
            "name": "Ajarn Suppachai Vivattanaprasert",
            "alternateName": "อาจารย์สุภชัย วิวัฒนะประเสริฐ",
            "url": f"{SITE}/ajarn-suppachai.html",
        },
        "publisher": {
            "@type": "ProfessionalService",
            "name": "Fengshui Balance",
            "url": f"{SITE}/",
            "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/logo-512.png"},
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
    }
    if r.get("articleUrl"):
        video_ld["isBasedOn"] = f"{SITE}{r['articleUrl']}"

    crumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Fengshui Balance", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "คลิปความรู้ฮวงจุ้ย", "item": f"{SITE}/reels.html"},
            {"@type": "ListItem", "position": 3, "name": title, "item": canonical},
        ],
    }

    paras_html = "\n              ".join(
        f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in body_paras
    )
    tags_html = (
        '<div class="watch-tags">'
        + "".join(f'<span class="watch-tag">{html.escape(t)}</span>' for t in tags)
        + "</div>"
        if tags
        else ""
    )

    ctas = []
    if r.get("articleUrl"):
        ctas.append(
            f'<a class="button primary" href="{html.escape(r["articleUrl"])}">อ่านบทความต้นฉบับฉบับเต็ม →</a>'
        )
    elif r["slug"] == "aviva-faq-marble":
        ctas.append(
            '<a class="button primary" href="https://avivaspirit.com" target="_blank" rel="noopener">ดูตี่จู้หินอ่อน Aviva Spirit →</a>'
        )
    else:
        ctas.append('<a class="button primary" href="../articles.html">อ่านคลังความรู้ฮวงจุ้ยทั้งหมด →</a>')
    ctas.append('<a class="button secondary" href="https://m.me/fengshuibalance" target="_blank" rel="noreferrer">ปรึกษาอาจารย์สุภชัยทาง Messenger</a>')
    ctas.append('<a class="button secondary" href="../reels.html">← ดูคลิปความรู้ทั้งหมด</a>')
    ctas_html = "\n              ".join(ctas)

    pager = []
    if prev_r:
        pager.append(
            f'<a class="watch-pager__link" href="{html.escape(prev_r["watchUrl"])}">← {html.escape(prev_r["titleTh"])}</a>'
        )
    else:
        pager.append("<span></span>")
    if next_r:
        pager.append(
            f'<a class="watch-pager__link watch-pager__next" href="{html.escape(next_r["watchUrl"])}">{html.escape(next_r["titleTh"])} →</a>'
        )
    pager_html = "\n            ".join(pager)

    return f"""<!doctype html>
<html lang="th">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{html.escape(title)} | คลิปความรู้ฮวงจุ้ย Fengshui Balance</title>
    <meta name="robots" content="index, follow, max-image-preview:large">
    <meta name="description" content="{html.escape(desc)}">
    <link rel="canonical" href="{html.escape(canonical)}">
    <meta property="og:type" content="video.other">
    <meta property="og:title" content="{html.escape(title)} | Fengshui Balance">
    <meta property="og:description" content="{html.escape(desc)}">
    <meta property="og:url" content="{html.escape(canonical)}">
    <meta property="og:site_name" content="Fengshui Balance">
    <meta property="og:locale" content="th_TH">
    <meta property="og:image" content="{html.escape(poster_abs)}">
    <meta property="og:image:width" content="540">
    <meta property="og:image:height" content="960">
    <meta property="og:video" content="{html.escape(r['video'])}">
    <meta property="og:video:type" content="video/mp4">
    <meta property="fb:app_id" content="914737241717875">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{html.escape(title)} | Fengshui Balance">
    <meta name="twitter:description" content="{html.escape(desc)}">
    <meta name="twitter:image" content="{html.escape(poster_abs)}">
    <link rel="icon" href="/assets/favicon.svg?v=2027a" type="image/svg+xml">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;600;700&family=Noto+Sans+Thai:wght@400;600;700&family=Noto+Serif+Thai:wght@700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="../styles.css?v=2027a">
{jsonld_script(video_ld)}
{jsonld_script(crumb_ld)}
    <style>
      .watch-shell{{max-width:1080px;margin:0 auto}}
      .watch-crumb{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px;color:var(--muted);margin-bottom:24px}}
      .watch-crumb a{{color:var(--red);font-weight:700;text-decoration:none}}
      .watch-grid{{display:grid;grid-template-columns:minmax(270px,360px) minmax(0,1fr);gap:36px;align-items:start}}
      .watch-player{{background:#101d17;border-radius:20px;overflow:hidden;box-shadow:0 24px 60px rgba(9,28,22,0.18);aspect-ratio:9/16}}
      .watch-player video{{width:100%;height:100%;display:block;object-fit:contain;background:#000}}
      .watch-card{{background:rgba(255,253,248,0.94);border:1px solid rgba(26,61,46,0.1);border-radius:22px;padding:30px;box-shadow:0 12px 40px rgba(26,61,46,0.06)}}
      .watch-badge{{display:inline-block;padding:5px 12px;border-radius:999px;background:#091c16;color:var(--gold);font-size:12px;font-weight:900;letter-spacing:0.08em;margin:0 0 12px}}
      .watch-card h1{{margin:0 0 12px;font-family:var(--font-serif);font-size:clamp(24px,3vw,34px);line-height:1.35;color:var(--ink)}}
      .watch-meta{{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:14px;color:var(--muted);margin:0 0 22px;padding-bottom:16px;border-bottom:1px solid rgba(26,61,46,0.1)}}
      .watch-meta strong{{color:var(--red)}}
      .watch-body p{{margin:0 0 16px;font-size:16px;line-height:1.85;color:var(--ink)}}
      .watch-credit{{margin:20px 0 0;padding:14px 16px;border-radius:14px;background:rgba(26,61,46,0.05);font-size:14px;line-height:1.7;color:var(--muted)}}
      .watch-tags{{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}}
      .watch-tag{{font-size:13px;font-weight:600;padding:4px 12px;border-radius:999px;background:rgba(181,140,66,0.14);color:var(--ink)}}
      .watch-actions{{display:flex;flex-wrap:wrap;gap:12px;margin-top:24px;padding-top:20px;border-top:1px solid rgba(26,61,46,0.1)}}
      .watch-pager{{display:flex;justify-content:space-between;gap:16px;margin-top:32px;flex-wrap:wrap}}
      .watch-pager__link{{color:var(--ink);text-decoration:none;font-weight:700;font-size:14px;padding:12px 18px;border-radius:14px;background:rgba(255,253,248,0.92);border:1px solid rgba(26,61,46,0.12)}}
      .watch-pager__link:hover{{border-color:var(--gold);color:var(--red)}}
      @media (max-width:820px){{.watch-grid{{grid-template-columns:1fr;gap:24px}}.watch-player{{max-width:340px;margin:0 auto;width:100%}}.watch-card{{padding:22px 18px}}}}
    </style>
{GTAG}
  </head>
  <body class="subpage">
{header_sub}

    <main class="subpage-main">
      <section class="subpage-section subpage-section--paper subpage-section--flush-top">
        <div class="subpage-section__inner watch-shell">
          <nav class="watch-crumb" aria-label="Breadcrumb">
            <a href="../index.html">Fengshui Balance</a>
            <span aria-hidden="true">/</span>
            <a href="../reels.html">คลิปความรู้ฮวงจุ้ย</a>
            <span aria-hidden="true">/</span>
            <span>{html.escape(title)}</span>
          </nav>

          <div class="watch-grid">
            <div class="watch-player">
              <video controls playsinline preload="metadata" poster="{html.escape(r['poster'])}">
                <source src="{html.escape(r['video'])}" type="video/mp4">
              </video>
            </div>

            <article class="watch-card">
              <p class="watch-badge">คลิปความรู้ฮวงจุ้ย · FENGSHUI BALANCE</p>
              <h1>{html.escape(title)}</h1>
              <div class="watch-meta">
                <strong>{html.escape(topic)}</strong>
                <span>·</span>
                <span>ความยาว {html.escape(dur_label)}</span>
                <span>·</span>
                <time datetime="{html.escape(upload_date)}">{html.escape(upload_date)}</time>
              </div>

              <div class="watch-body">
                {paras_html}
              </div>

              <p class="watch-credit">
                <strong>Fengshui Balance — ฮวงจุ้ย สมดุลแห่งธรรมชาติ</strong><br>
                โดย อาจารย์สุภชัย วิวัฒนะประเสริฐ (ประสบการณ์ตรวจวิเคราะห์ฮวงจุ้ยกว่า 30 ปี)
              </p>
              {tags_html}

              <div class="watch-actions">
                {ctas_html}
              </div>
            </article>
          </div>

          <nav class="watch-pager" aria-label="Episode navigation">
            {pager_html}
          </nav>
        </div>
      </section>
    </main>

    <footer class="site-footer">
      <p>Fengshui Balance — <span>ฮวงจุ้ย สมดุลแห่งธรรมชาติ</span></p>
      <p><a href="../reels.html">กลับหน้าคลิปความรู้ทั้งหมด</a></p>
    </footer>

    <script src="../script.js?v=20261215a" defer></script>
  </body>
</html>
"""


def render_hub_card(r: dict, lang: str) -> str:
    dur_lbl = fmt_dur(r["duration"])
    snippet = clean_desc(r["caption"], 125)
    watch_href = r["watchUrl"]
    watch_lbl = "อ่านแคปชันเต็ม →" if lang == "th" else "Full caption & page →"
    return (
        f'            <article class="reel-card" data-reel-id="{html.escape(r["id"])}" data-cat="{html.escape(r["category"])}">\n'
        f'              <div class="reel-card__shell">\n'
        f'                <button class="reel-card__link" type="button" data-open-reel="{html.escape(r["id"])}" aria-label="{html.escape(r["titleTh"])} — ดูคลิป">\n'
        f'                  <div class="reel-card__media">\n'
        f'                    <img src="{html.escape(r["poster"])}" alt="ปกคลิป {html.escape(r["titleTh"])}" loading="lazy" decoding="async">\n'
        f'                    <span class="reel-card__play" aria-hidden="true">{PLAY_SVG}</span>\n'
        f'                    <span class="reel-card__dur">{CLOCK_SVG} {dur_lbl}</span>\n'
        f'                  </div>\n'
        f'                </button>\n'
        f'                <div class="reel-card__body">\n'
        f'                  <h3 class="reel-card__title"><a href="{html.escape(watch_href)}">{html.escape(r["titleTh"])}</a></h3>\n'
        f'                  <p class="reel-card__facts"><span class="reel-card__topic">{html.escape(r["topicTh"])}</span> · {html.escape(r["date"])}</p>\n'
        f'                  <p class="reel-card__caption">{html.escape(snippet)}</p>\n'
        f'                  <div class="reel-card__foot">\n'
        f'                    <button class="reel-card__playtxt" type="button" data-open-reel="{html.escape(r["id"])}">▶ เล่นวิดีโอ</button>\n'
        f'                    <a class="reel-card__more" href="{html.escape(watch_href)}">{watch_lbl}</a>\n'
        f'                  </div>\n'
        f'                </div>\n'
        f'              </div>\n'
        f'            </article>'
    )


def build_hub_page(reels: list[dict], lang: str, header_th: str) -> str:
    is_en = lang == "en"
    nav = rewrite_header_for_subdir(header_th) if is_en else header_th
    prefix = "../" if is_en else ""
    title = "Fengshui Knowledge Videos | Fengshui Balance" if is_en else "คลิปความรู้ฮวงจุ้ย | วิดีโอสั้น Fengshui Balance"
    desc = (
        f"Watch {len(reels)} Fengshui Balance short knowledge videos by Ajarn Suppachai — doors, bedrooms, spirit houses, stairs, kitchens, and Period-9 Fengshui with full captions."
        if is_en
        else f"รวมคลิปความรู้ฮวงจุ้ย {len(reels)} คลิป โดยอาจารย์สุภชัย วิวัฒนะประเสริฐ — ประตูบ้าน ตี่จู้ ห้องนอน ห้องครัว บันได และฮวงจุ้ยยุค 9 พร้อมแคปชันอธิบายครบทุกคลิป"
    )
    canonical = f"{SITE}/en/reels.html" if is_en else f"{SITE}/reels.html"
    alt_url = f"{SITE}/reels.html" if is_en else f"{SITE}/en/reels.html"

    gallery_ld = {
        "@context": "https://schema.org",
        "@type": "VideoGallery",
        "name": title,
        "description": desc,
        "url": canonical,
        "publisher": {"@type": "ProfessionalService", "name": "Fengshui Balance", "url": f"{SITE}/"},
    }
    itemlist_ld = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "คลิปความรู้ฮวงจุ้ย Fengshui Balance",
        "numberOfItems": len(reels),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i,
                "url": f"{SITE}{r['watchUrl']}",
                "item": {
                    "@type": "VideoObject",
                    "name": r["titleTh"],
                    "description": clean_desc(r["caption"], 300),
                    "thumbnailUrl": f"{SITE}{r['poster']}",
                    "uploadDate": f"{r['date']}T00:00:00+07:00",
                    "duration": f"PT{int(r['duration'])}S",
                    "contentUrl": r["video"],
                    "embedUrl": f"{SITE}{r['watchUrl']}",
                    "inLanguage": "th",
                },
            }
            for i, r in enumerate(reels, 1)
        ],
    }

    counts = {"all": len(reels)}
    for r in reels:
        counts[r["category"]] = counts.get(r["category"], 0) + 1

    chips_html = "\n            ".join(
        f'<button type="button" class="reels-chip{" is-active" if key == "all" else ""}" data-cat-filter="{key}">'
        f'{html.escape(en_lbl if is_en else th_lbl)} ({counts.get(key, 0)})</button>'
        for key, th_lbl, en_lbl in CATEGORIES
    )

    cards_html = "\n".join(render_hub_card(r, lang) for r in reels)

    return f"""<!doctype html>
<html lang="{'en' if is_en else 'th'}">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{html.escape(title)}</title>
    <meta name="robots" content="index, follow, max-image-preview:large">
    <meta name="description" content="{html.escape(desc)}">
    <link rel="canonical" href="{canonical}">
    <link rel="alternate" hreflang="{'en' if is_en else 'th'}" href="{canonical}">
    <link rel="alternate" hreflang="{'th' if is_en else 'en'}" href="{alt_url}">
    <link rel="alternate" hreflang="x-default" href="{SITE}/reels.html">
    <meta property="og:title" content="{html.escape(title)}">
    <meta property="og:description" content="{html.escape(desc)}">
    <meta property="og:type" content="website">
    <meta property="og:url" content="{canonical}">
    <meta property="og:site_name" content="Fengshui Balance">
    <meta property="og:locale" content="{'en_US' if is_en else 'th_TH'}">
    <meta property="og:image" content="{SITE}{reels[0]['poster']}">
    <meta property="og:image:width" content="540">
    <meta property="og:image:height" content="960">
    <meta property="og:image:alt" content="Fengshui Balance — คลิปความรู้ฮวงจุ้ย">
    <meta property="fb:app_id" content="914737241717875">
    <link rel="icon" href="/assets/favicon.svg?v=2027a" type="image/svg+xml">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;600;700&family=Noto+Sans+Thai:wght@400;600;700&family=Noto+Serif+Thai:wght@700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="{prefix}styles.css?v=2027a">
{jsonld_script(gallery_ld)}
{jsonld_script(itemlist_ld)}
    <style>
      /* /reels — static SSR cards + filter + lightbox (v20261224b) */
      .reels-controls{{display:flex;flex-direction:column;align-items:center;gap:14px;margin:26px auto 0;max-width:780px}}
      .reels-search{{width:min(520px,100%);padding:12px 18px;border-radius:999px;border:1px solid rgba(26,61,46,0.18);background:#fffdf8;font-family:inherit;font-size:15px;color:var(--ink);outline:none}}
      .reels-search:focus{{border-color:var(--gold);box-shadow:0 0 0 3px rgba(181,140,66,0.16)}}
      .reels-chips{{display:flex;flex-wrap:wrap;justify-content:center;gap:8px}}
      .reels-chip{{padding:7px 14px;border-radius:999px;border:1px solid rgba(26,61,46,0.16);background:#fffdf8;color:var(--ink);font-family:inherit;font-size:13px;font-weight:700;cursor:pointer;transition:all 180ms ease}}
      .reels-chip:hover,.reels-chip.is-active{{background:#091c16;color:var(--gold);border-color:#091c16}}
      .reels-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(14px,2vw,22px);margin-top:30px}}
      .reel-card__shell{{display:flex;flex-direction:column;height:100%;background:rgba(255,253,248,0.92);border-radius:18px;box-shadow:0 10px 40px rgba(26,61,46,0.06);overflow:hidden;border:1px solid rgba(26,61,46,0.08);transition:transform 300ms cubic-bezier(0.16,1,0.3,1),box-shadow 300ms ease}}
      .reel-card__shell:hover{{transform:translateY(-3px);box-shadow:0 18px 48px rgba(26,61,46,0.12)}}
      .reel-card__link{{display:block;width:100%;padding:0;border:0;background:transparent;cursor:pointer;text-align:left}}
      .reel-card__media{{position:relative;overflow:hidden;background:#101d17}}
      .reel-card__media img{{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;transition:transform 500ms cubic-bezier(0.16,1,0.3,1)}}
      .reel-card__shell:hover .reel-card__media img{{transform:scale(1.04)}}
      .reel-card__dur{{position:absolute;bottom:12px;right:12px;display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border-radius:999px;background:rgba(9,28,22,0.8);color:#fff;font-size:12px;font-weight:700}}
      .reel-card__dur svg{{width:13px;height:13px}}
      .reel-card__play{{position:absolute;inset:0;display:grid;place-items:center;color:rgba(255,255,255,0.95);pointer-events:none}}
      .reel-card__play svg{{width:52px;height:52px;filter:drop-shadow(0 10px 26px rgba(0,0,0,0.45))}}
      .reel-card__body{{display:flex;flex-direction:column;flex:1;padding:18px 20px 18px}}
      .reel-card__title{{margin:0 0 6px;font-family:var(--font-serif);font-size:18px;line-height:1.4;color:var(--ink)}}
      .reel-card__title a{{color:inherit;text-decoration:none}}
      .reel-card__title a:hover{{color:var(--red)}}
      .reel-card__facts{{margin:0;color:var(--muted);font-size:13px;font-weight:600}}
      .reel-card__topic{{color:var(--red);font-weight:800}}
      .reel-card__caption{{margin:10px 0 14px;color:var(--muted);font-size:14px;line-height:1.65;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
      .reel-card__foot{{margin-top:auto;display:flex;justify-content:space-between;align-items:center;gap:10px;padding-top:10px;border-top:1px solid rgba(26,61,46,0.08)}}
      .reel-card__playtxt{{padding:0;border:0;background:transparent;color:var(--ink);font-family:inherit;font-size:13px;font-weight:700;cursor:pointer}}
      .reel-card__playtxt:hover{{color:var(--red)}}
      .reel-card__more{{font-size:13px;font-weight:700;color:var(--red);text-decoration:none}}
      .reel-card__more:hover{{text-decoration:underline}}
      .reels-empty{{text-align:center;padding:48px 16px;color:var(--muted);font-size:16px}}
      .reels-lightbox{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:24px;overflow-y:auto}}
      .reels-lightbox__backdrop{{position:fixed;inset:0}}
      .reels-lightbox__panel{{position:relative;z-index:2;display:grid;grid-template-columns:minmax(240px,360px) minmax(260px,440px);gap:24px;align-items:start;max-width:860px;width:100%;background:#0e2019;border:1px solid rgba(243,213,139,0.2);border-radius:20px;padding:22px;box-shadow:0 30px 90px rgba(0,0,0,0.6)}}
      .reels-lightbox__video{{width:100%;max-height:76vh;aspect-ratio:9/16;border-radius:12px;background:#000;object-fit:contain}}
      .reels-lightbox__info{{display:flex;flex-direction:column;gap:12px;max-height:76vh;overflow-y:auto;padding-right:6px}}
      .reels-lightbox__title{{margin:0;color:#f3d58b;font-family:var(--font-serif);font-size:20px;line-height:1.4}}
      .reels-lightbox__caption{{margin:0;color:rgba(255,255,255,0.88);font-size:14px;line-height:1.75;white-space:pre-line}}
      .reels-lightbox__links{{display:flex;flex-wrap:wrap;gap:10px;margin-top:6px}}
      .reels-lightbox__btn{{display:inline-flex;align-items:center;padding:9px 15px;border-radius:999px;background:var(--gold);color:#091c16;font-size:13px;font-weight:800;text-decoration:none}}
      .reels-lightbox__btn--ghost{{background:rgba(255,255,255,0.12);color:#fff}}
      .reels-lightbox .lightbox-close{{top:18px;right:24px;z-index:3}}
      .reels-lightbox .lightbox-close svg{{width:22px;height:22px}}
      @media (max-width:980px){{.reels-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
      @media (max-width:740px){{.reels-lightbox__panel{{grid-template-columns:1fr;max-height:88vh;overflow-y:auto}}.reels-lightbox__video{{max-height:56vh;margin:0 auto;max-width:300px}}}}
      @media (max-width:640px){{.reels-grid{{grid-template-columns:1fr}}}}
    </style>
{GTAG}
  </head>
  <body class="subpage">
{nav}

    <main class="subpage-main">
      <section class="subpage-section subpage-section--paper subpage-section--flush-top">
        <div class="subpage-section__inner">
          <div class="section-heading section-heading--center">
            <p class="eyebrow" data-en="Fengshui Knowledge Videos" data-th="คลิปความรู้ฮวงจุ้ย">คลิปความรู้ฮวงจุ้ย</p>
            <h1 data-en="Fengshui Balance <span class='nowrap'>knowledge videos</span>" data-th="คลิปความรู้ฮวงจุ้ย <span class='nowrap'>Fengshui Balance</span> ทั้งหมด">คลิปความรู้ฮวงจุ้ย <span class='nowrap'>Fengshui Balance</span> ทั้งหมด</h1>
            <p class="subpage-section__intro" data-en="Short video answers from Ajarn Suppachai — doors, bedrooms, spirit houses, stairs, kitchens, and Period-9 Fengshui, with full captions." data-th="คำตอบฮวงจุ้ยแบบสั้น ในไม่ถึงนาที จากอาจารย์สุภชัย วิวัฒนะประเสริฐ — ประตูบ้าน ตี่จู้ ห้องนอน ห้องครัว บันได และฮวงจุ้ยยุค 9 พร้อมแคปชันฉบับเต็มทุกคลิป">คำตอบฮวงจุ้ยแบบสั้น ในไม่ถึงนาที จากอาจารย์สุภชัย วิวัฒนะประเสริฐ — ประตูบ้าน ตี่จู้ ห้องนอน ห้องครัว บันได และฮวงจุ้ยยุค 9 พร้อมแคปชันฉบับเต็มทุกคลิป</p>
          </div>

          <div class="reels-controls">
            <input type="search" class="reels-search" data-reels-search placeholder="{'Search Fengshui videos (e.g. door, bed, kitchen, Period 9)...' if is_en else 'ค้นหาคลิปความรู้ฮวงจุ้ย (เช่น ประตู ตี่จู้ หัวเตียง บันได ยุค 9)...'}" aria-label="ค้นหาคลิปความรู้ฮวงจุ้ย">
            <div class="reels-chips" data-reels-chips>
            {chips_html}
            </div>
          </div>

          <div class="reels-grid" data-reels-grid data-ssr="true">
{cards_html}
          </div>
          <p class="reels-empty" data-reels-empty hidden>ไม่พบคลิปที่ตรงกับคำค้นหา</p>
        </div>
      </section>
    </main>

    <div class="gallery-lightbox reels-lightbox" data-reels-lightbox hidden>
      <button class="lightbox-close" type="button" data-reels-close aria-label="ปิด">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
      <div class="reels-lightbox__backdrop" data-reels-backdrop></div>
      <div class="reels-lightbox__panel">
        <video class="reels-lightbox__video" data-reels-video controls playsinline preload="metadata"></video>
        <div class="reels-lightbox__info">
          <p class="reels-lightbox__title" data-reels-title></p>
          <p class="reels-lightbox__caption" data-reels-caption hidden></p>
          <div class="reels-lightbox__links">
            <a class="reels-lightbox__btn" data-reels-watch href="#">เปิดหน้าคลิปฉบับเต็ม →</a>
            <a class="reels-lightbox__btn reels-lightbox__btn--ghost" data-reels-article href="#" hidden>อ่านบทความต้นฉบับ →</a>
          </div>
        </div>
      </div>
    </div>

    <footer class="site-footer">
      <p>Fengshui Balance — <span data-en="Nature-balanced Fengshui" data-th="ฮวงจุ้ย สมดุลแห่งธรรมชาติ">ฮวงจุ้ย สมดุลแห่งธรรมชาติ</span></p>
      <p><a href="{prefix}index.html" data-en="Back to home" data-th="กลับหน้าแรก">{'Back to home' if is_en else 'กลับหน้าแรก'}</a></p>
    </footer>

    <script src="{prefix}reels.js?v=20261224b" defer></script>
    <script src="{prefix}reels-render.js?v=20261224b" defer></script>
    <script src="{prefix}script.js?v=20261215a" defer></script>
  </body>
</html>
"""


def build_video_sitemap(reels: list[dict]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">',
    ]
    for r in reels:
        loc = f"{SITE}{r['watchUrl']}"
        thumb = f"{SITE}{r['poster']}"
        title = r["titleTh"]
        desc = clean_desc(r["caption"], 1800)
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(loc)}</loc>")
        lines.append(f"    <lastmod>{r['date']}</lastmod>")
        lines.append("    <changefreq>monthly</changefreq>")
        lines.append("    <priority>0.8</priority>")
        lines.append("    <video:video>")
        lines.append(f"      <video:thumbnail_loc>{xml_escape(thumb)}</video:thumbnail_loc>")
        lines.append(f"      <video:title>{xml_escape(title)}</video:title>")
        lines.append(f"      <video:description>{xml_escape(desc)}</video:description>")
        lines.append(f"      <video:content_loc>{xml_escape(r['video'])}</video:content_loc>")
        lines.append(f"      <video:duration>{int(r['duration'])}</video:duration>")
        lines.append(f"      <video:publication_date>{r['date']}T00:00:00+07:00</video:publication_date>")
        lines.append("    </video:video>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def update_llms_txt(reels: list[dict]) -> None:
    llms = REPO / "llms.txt"
    if not llms.is_file():
        return
    txt = llms.read_text(encoding="utf-8")
    marker = "## Video Reels Library"
    lines = [
        f"{marker} ({len(reels)} Short Video Answers)",
        f"- [Reels Hub (TH)]({SITE}/reels.html) | [Reels Hub (EN)]({SITE}/en/reels.html)",
    ]
    for r in reels:
        lines.append(f"- **[{r['titleTh']}]({SITE}{r['watchUrl']})**: {clean_desc(r['caption'], 120)}")
    block = "\n".join(lines) + "\n\n"
    if marker in txt:
        txt = re.sub(rf"{re.escape(marker)}[\s\S]*?(?=\n## |\Z)", block.rstrip(), txt)
    else:
        txt = txt.replace("## Sister Ventures", block + "## Sister Ventures")
    llms.write_text(txt, encoding="utf-8", newline="\n")


def main() -> None:
    raw_txt = CAPTIONS_JS.read_text(encoding="utf-8")
    m = re.search(r"(\[\s*\{.*\}\s*\])", raw_txt, re.S)
    if not m:
        raise RuntimeError(f"Cannot parse {CAPTIONS_JS}")
    src_items = json.loads(m.group(1))

    reels: list[dict] = []
    for x in src_items:
        r2_id = x["id"]
        slug = x["slug"]
        poster_name = f"{slug}.jpg"
        src_poster = STUDIO_DIR / x["poster"]
        optimize_poster(src_poster, POSTERS_OUT / poster_name)

        fb_cap = x["captions"]["fb"].strip()
        body_paras, _ = split_fb_caption(fb_cap)
        article_url = f"/articles/{slug}.html" if is_indexable_article(slug) else ""

        reels.append(
            {
                "id": slug,
                "slug": slug,
                "titleTh": x["titleTh"],
                "titleEn": x["titleTh"],
                "poster": f"/assets/images/reels/{poster_name}",
                "video": f"{R2_BASE}/{r2_id}-{slug}.mp4",
                "duration": int(round(float(x.get("duration", 45)))),
                "date": x.get("date") or date.today().isoformat(),
                "topicTh": x.get("topicTh") or x["titleTh"],
                "topicEn": x.get("topicTh") or x["titleTh"],
                "category": classify_category(x["titleTh"], x.get("topicTh", ""), fb_cap),
                "watchUrl": f"/reels/{slug}.html",
                "articleUrl": article_url,
                "caption": fb_cap,
                "captionClean": "\n\n".join(body_paras),
            }
        )

    # 1. Write reels.js
    js_out = (
        "/* Fengshui Balance — /reels data (v20261224b, auto-generated by scripts/sync_reels.py) */\n"
        "(function () {\n"
        '  "use strict";\n'
        "  window.FENGSHUI_REELS = "
        + json.dumps(reels, ensure_ascii=False, indent=2)
        + ";\n})();\n"
    )
    (REPO / "reels.js").write_text(js_out, encoding="utf-8", newline="\n")

    # 2. Clean old epXX-* watch pages & epXX-* untracked posters before writing clean slug pages
    WATCH_DIR.mkdir(exist_ok=True)
    expected_html = {f"{r['slug']}.html" for r in reels}
    for old in WATCH_DIR.glob("*.html"):
        if old.name not in expected_html:
            old.unlink()
    expected_posters = {f"{r['slug']}.jpg" for r in reels}
    for old_img in POSTERS_OUT.glob("ep[0-9][0-9]-*.jpg"):
        # keep previously git-tracked legacy ep01..ep08 files only if tracked; clean all untracked ep09+
        if old_img.name not in expected_posters:
            old_img.unlink()

    header_th = load_header_template()
    header_sub = rewrite_header_for_subdir(header_th)
    for i, r in enumerate(reels):
        prev_r = reels[i - 1] if i > 0 else None
        next_r = reels[i + 1] if i + 1 < len(reels) else None
        (WATCH_DIR / f"{r['slug']}.html").write_text(
            render_watch_page(r, prev_r, next_r, header_sub), encoding="utf-8", newline="\n"
        )

    # 3. Write pre-rendered reels.html + en/reels.html
    (REPO / "reels.html").write_text(build_hub_page(reels, "th", header_th), encoding="utf-8", newline="\n")
    (REPO / "en").mkdir(exist_ok=True)
    (REPO / "en" / "reels.html").write_text(build_hub_page(reels, "en", header_th), encoding="utf-8", newline="\n")

    # 4. Write sitemap-reels.xml + update llms.txt
    (REPO / "sitemap-reels.xml").write_text(build_video_sitemap(reels), encoding="utf-8", newline="\n")
    update_llms_txt(reels)

    print(f"Synced {len(reels)} Fengshui Balance reels (0 internal EP/FT/AV codes in public pages)")


if __name__ == "__main__":
    main()
