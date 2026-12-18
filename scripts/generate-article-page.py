"""Render a single article HTML page from article JSON."""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from pathlib import Path

BASE_URL = "https://fengshuibalance.net"

GA4_SNIPPET = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-30SJEY0LYC"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-30SJEY0LYC');
  gtag('config', 'G-0ECKJR4VDH');
</script>"""

TAG_SECTION_TH = {
    "timing": "ฤกษ์มงคลและฤกษ์กระทำการ (Auspicious Timing)",
    "spirit": "ศาลและตี่จู้ (Spirit House)",
    "shop": "ร้านค้า (Shop)",
    "office": "ออฟฟิศ (Office)",
    "home": "บ้าน (Home)",
    "factory": "โรงงาน (Factory)",
    "astrology": "ดวงจีน (Destiny)",
    "lineage": "สายวิชา (Lineage)",
    "general": "บันทึกฮวงจุ้ย (Fengshui Notes)",
    "business": "ธุรกิจ (Business)",
    "yearly": "รายปี (Yearly)",
    "energy": "พลังงาน (Energy)",
}


def tag_label_row(article: dict, enrich) -> str:
    tags = article.get("tags") or [article.get("category", "general")]
    return " · ".join(enrich.tag_label_th(tag) for tag in tags[:2])


def eyebrow_for(article: dict) -> str:
    tags = article.get("tags") or [article.get("category", "general")]
    return TAG_SECTION_TH.get(tags[0], TAG_SECTION_TH["general"])


def format_popularity(article: dict) -> str:
    wei = (article.get("metrics") or {}).get("wei")
    if wei is None:
        return "0"
    return f"{int(round(wei)):,}"


def render_body(body: str) -> str:
    import sys
    from pathlib import Path

    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from article_body_format import format_article_body

    return format_article_body(body or "")


def meta_description(body: str, limit: int = 160) -> str:
    clean = re.sub(r"\s+", " ", (body or "").strip())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3].rstrip() + "..."


_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_TIKTOK_ID_RE = re.compile(r"/video/(\d+)")


def embed_url_for(video_url: str) -> str | None:
    """Convert an allowlisted YouTube/Facebook/TikTok https URL to an embeddable iframe src."""
    raw = (video_url or "").strip()
    if not raw:
        return None
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    host = parsed.netloc.lower().split(":")[0]

    if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "www.youtube-nocookie.com"}:
        vid = ""
        if parsed.path == "/watch":
            vid = (urllib.parse.parse_qs(parsed.query).get("v") or [""])[0]
        elif parsed.path.startswith(("/shorts/", "/embed/")):
            parts = [p for p in parsed.path.split("/") if p]
            vid = parts[1] if len(parts) >= 2 else ""
        return f"https://www.youtube-nocookie.com/embed/{vid}" if _YT_ID_RE.fullmatch(vid) else None

    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        return f"https://www.youtube-nocookie.com/embed/{vid}" if _YT_ID_RE.fullmatch(vid) else None

    if host in {"facebook.com", "www.facebook.com", "web.facebook.com", "m.facebook.com", "fb.watch"}:
        return f"https://www.facebook.com/plugins/video.php?href={urllib.parse.quote(raw, safe='')}&show_text=false"

    if host in {"tiktok.com", "www.tiktok.com"}:
        match = _TIKTOK_ID_RE.search(parsed.path)
        return f"https://www.tiktok.com/embed/v2/{match.group(1)}" if match else None

    return None


def render_video_embed(video_url: str, title: str) -> tuple[str, str | None]:
    embed_src = embed_url_for(video_url)
    if not embed_src:
        return "", None
    safe_src = html.escape(embed_src, quote=True)
    safe_title = html.escape(title or "Fengshui Balance video", quote=True)
    block = (
        f'<div class="article-video-embed">'
        f'<iframe src="{safe_src}" title="{safe_title}" loading="lazy" '
        f'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" '
        f'allowfullscreen></iframe></div>\n'
    )
    return block, embed_src


def render_article_html(article: dict, enrich) -> str:
    title = html.escape(article["title"])
    description = html.escape(meta_description(article.get("body", "")))
    article_url = f"{BASE_URL}/articles/{article['id']}.html"
    image = (article.get("image") or "").strip()
    if image.startswith(("http://", "https://")):
        og_image = image
    elif image:
        og_image = f"{BASE_URL}/{image.lstrip('/')}"
    else:
        og_image = BASE_URL
    date = html.escape(article.get("date") or "")
    eyebrow = html.escape(eyebrow_for(article))
    tag_row = html.escape(tag_label_row(article, enrich))
    popularity = format_popularity(article)
    raw_body = article.get("body", "")
    body_html = render_body(raw_body)
    clean_body = re.sub(r"\s+", " ", (raw_body or "").strip())
    video_url = (article.get("videoUrl") or "").strip()
    video_html, embed_src = render_video_embed(video_url, article["title"])
    robots_content = "index, follow, max-image-preview:large" if (len(clean_body) >= 120 or bool(embed_src)) else "noindex"
    summary_text = html.escape(meta_description(raw_body, limit=180)) if len(clean_body) > 220 else ""
    summary_html = f'<p class="article-callout">💡 สรุปใจความสำคัญ: {summary_text}</p>\n' if summary_text else ""
    tags = article.get("tags") or [article.get("category", "general")]
    section_th = html.escape(enrich.TAG_META.get(tags[0], enrich.TAG_META["general"])["th"])

    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": article["title"],
        "description": meta_description(article.get("body", "")),
        "image": og_image,
        "datePublished": article.get("date"),
        "author": {
            "@type": "Person",
            "name": "Ajarn Suppachai Vivattanaprasert",
            "url": f"{BASE_URL}/ajarn-suppachai.html",
        },
        "publisher": {
            "@type": "ProfessionalService",
            "name": "Fengshui Balance",
            "url": f"{BASE_URL}/",
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": article_url},
    }

    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Fengshui Balance", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "คลังความรู้", "item": f"{BASE_URL}/articles.html"},
            {"@type": "ListItem", "position": 3, "name": article["title"]},
        ],
    }

    video_schema_tag = ""
    if embed_src:
        video_schema = {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": article["title"],
            "description": meta_description(article.get("body", "")),
            "thumbnailUrl": og_image,
            "uploadDate": article.get("date"),
            "embedUrl": embed_src,
            "contentUrl": video_url,
        }
        video_schema_tag = f'\n    <script type="application/ld+json">{json.dumps(video_schema, ensure_ascii=False)}</script>'

    return f"""<!doctype html>
<html lang="th">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="icon" href="../assets/favicon.svg?v=2027a" type="image/svg+xml">
    <link rel="icon" href="../assets/favicon-32.png?v=2027a" type="image/png" sizes="32x32">
    <link rel="icon" href="../assets/favicon-192.png?v=2027a" type="image/png" sizes="192x192">
    <link rel="apple-touch-icon" href="../assets/apple-touch-icon.png?v=2027a">
    <title>{title} | Fengshui Balance</title>
    <meta name="robots" content="{robots_content}">
    <meta name="description" content="{description}">
    <link rel="canonical" href="{article_url}">
    <link rel="alternate" hreflang="th" href="{article_url}">
    <link rel="alternate" hreflang="en" href="{article_url}">
    <link rel="alternate" hreflang="x-default" href="{article_url}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{description}">
    <meta property="og:image" content="{html.escape(og_image)}">
    <meta property="og:url" content="{article_url}">
    <meta property="article:published_time" content="{date}">
    <meta property="article:section" content="{section_th}">
    <script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
    <script type="application/ld+json">{json.dumps(breadcrumb_schema, ensure_ascii=False)}</script>{video_schema_tag}
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;600;700&family=Noto+Sans+Thai:wght@400;600;700&family=Noto+Serif+Thai:wght@700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="../styles.css">
    {GA4_SNIPPET}
  </head>
  <body class="article-page">
    <header class="site-header" data-header>
      <a class="brand" href="../index.html#top">
        <span class="brand-mark" aria-hidden="true"></span>
        <span>
          <strong>Fengshui Balance</strong>
          <small>ฮวงจุ้ย สมดุลแห่งธรรมชาติ</small>
        </span>
      </a>
      <div class="header-tools">
        <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-menu" data-menu-toggle aria-label="Open menu">
          <span class="menu-toggle-icon" aria-hidden="true"><span></span><span></span><span></span></span>
          <span class="sr-only">เมนู</span>
        </button>
      </div>
      <div class="nav-backdrop" data-nav-backdrop hidden></div>
      <nav id="site-menu" class="site-nav" aria-label="Primary navigation" data-menu>
        <a href="../index.html#services">ปรึกษา</a>
        <a href="../index.html#method">วิธีทำงาน</a>
        <a href="../index.html#work">เคสงาน</a>
        <a href="../projects.html">ผลงานอ้างอิง</a>
        <a href="../ajarn-suppachai.html">ประวัติ</a>
        <a href="../articles.html">คลังความรู้</a>
        <a class="nav-cta" href="https://m.me/fengshuibalance" target="_blank" rel="noreferrer">ติดต่ออาจารย์</a>
      </nav>
    </header>
    <main class="article-page-main">
      <article class="article-card-detail">
        <header class="article-header">
          <p class="eyebrow">{eyebrow}</p>
          <h1>{title}</h1>
          <div class="article-meta">
            <span>📅 วันที่: {date}</span>
            <span>📂 หมวดหมู่: {tag_row}</span>
            <span>📈 ความนิยม: {popularity}</span>
          </div>
        </header>
        <div class="article-content" data-formatted="true" data-brand-linked="true">{video_html}{summary_html}{body_html}</div>
        <div class="article-footer-cta">
          <h3>จัดปรับพื้นที่และสถาปัตยกรรมตามหลักฮวงจุ้ย</h3>
          <p>ให้คำปรึกษาและวิเคราะห์พื้นที่จริงสำหรับบ้าน คฤหาสน์ ออฟฟิศ และวางตำแหน่งศาลเจ้าที่/ตี่จู้ โดยอาจารย์สุภชัย วิวัฒนะประเสริฐ</p>
          <a class="button primary" href="{html.escape(article.get('url', 'https://www.facebook.com/fengshuibalance'))}" target="_blank" rel="noreferrer">ดูโพสต์ต้นฉบับบน Facebook</a>
        </div>
      </article>
    </main>
    <footer class="site-footer">
      <p>Fengshui Balance - <span>ฮวงจุ้ย สมดุลแห่งธรรมชาติ</span></p>
    </footer>
    <script src="../article-enhancements.js?v=20261215a"></script>
  </body>
</html>
"""
