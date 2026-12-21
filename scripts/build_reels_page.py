# -*- coding: utf-8 -*-
"""Build reels.html + en/reels.html for fengshuibalance.net.

Clones the canonical header/nav/gtag/footer from articles.html so the page is
byte-consistent with the rest of the site, then injects the /reels main block.

Run:  python scripts/build_reels_page.py
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "articles.html"

PLAY_ICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
    '<path d="M8 5.5v13a1 1 0 0 0 1.53.85l10.2-6.5a1 1 0 0 0 0-1.7L9.53 4.65A1 1 0 0 0 8 5.5z"/></svg>'
)

MAIN_TH = """    <main class="subpage-main">
      <section class="subpage-section subpage-section--paper subpage-section--flush-top">
        <div class="subpage-section__inner">
          <div class="section-heading section-heading--center">
            <p class="eyebrow" data-en="Fengshui Reels" data-th="รีลส์ฮวงจุ้ย">รีลส์ฮวงจุ้ย</p>
            <h1 data-en="Fengshui Balance <span class='nowrap'>video reels</span>" data-th="รีลส์ฮวงจุ้ย <span class='nowrap'>Fengshui Balance</span> ทั้งหมด">รีลส์ฮวงจุ้ย <span class='nowrap'>Fengshui Balance</span> ทั้งหมด</h1>
            <p class="subpage-section__intro" data-en="Short video answers from Ajarn Suppachai — spirit houses, doors, and Period-9 homes, in under a minute." data-th="คำตอบฮวงจุ้ยแบบสั้น ในไม่ถึงนาที จากอาจารย์สุภชัย วิวัฒนะประเสริฐ — ตี่จู้ ประตูบ้าน และฮวงจุ้ยยุค 9">คำตอบฮวงจุ้ยแบบสั้น ในไม่ถึงนาที จากอาจารย์สุภชัย วิวัฒนะประเสริฐ — ตี่จู้ ประตูบ้าน และฮวงจุ้ยยุค 9</p>
          </div>

          <div class="reels-grid" data-reels-grid></div>
        </div>
      </section>
    </main>

    <div class="gallery-lightbox reels-lightbox" data-reels-lightbox hidden>
      <button class="lightbox-close" type="button" data-reels-close aria-label="ปิด">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
      <div class="reels-lightbox__backdrop" data-reels-backdrop></div>
      <video class="reels-lightbox__video" data-reels-video controls playsinline preload="metadata"></video>
      <p class="reels-lightbox__title" data-reels-title></p>
      <p class="reels-lightbox__caption" data-reels-caption hidden></p>
    </div>"""

MAIN_EN = MAIN_TH

GTAG = """  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-30SJEY0LYC"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', 'G-30SJEY0LYC');
    gtag('config', 'G-0ECKJR4VDH');
  </script>"""

REELS_CSS = """    <style>
      /* /reels — cards + lightbox (v20261221a) */
      .reels-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(14px,2vw,22px);margin-top:34px}
      .reel-card__link{display:flex;flex-direction:column;width:100%;padding:0;border:0;background:rgba(255,253,248,0.88);border-radius:18px;box-shadow:0 10px 40px rgba(26,61,46,0.05);overflow:hidden;cursor:pointer;text-align:left;transition:transform 320ms cubic-bezier(0.16,1,0.3,1),box-shadow 320ms ease,border-color 320ms ease}
      .reel-card__link:hover{transform:translateY(-3px);box-shadow:0 18px 48px rgba(26,61,46,0.12)}
      .reel-card__media{position:relative;overflow:hidden;background:#101d17}
      .reel-card__media img{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;transition:transform 500ms cubic-bezier(0.16,1,0.3,1)}
      .reel-card__link:hover .reel-card__media img{transform:scale(1.045)}
      .reel-card__ep{position:absolute;top:12px;left:12px;padding:5px 10px;border-radius:999px;background:rgba(9,28,22,0.82);color:var(--gold);font-size:12px;font-weight:900;letter-spacing:0.08em}
      .reel-card__dur{position:absolute;bottom:12px;right:12px;display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border-radius:999px;background:rgba(9,28,22,0.78);color:#fff;font-size:12px;font-weight:700}
      .reel-card__dur svg{width:13px;height:13px}
      .reel-card__play{position:absolute;inset:0;display:grid;place-items:center;color:rgba(255,255,255,0.95);pointer-events:none}
      .reel-card__play svg{width:52px;height:52px;filter:drop-shadow(0 10px 26px rgba(0,0,0,0.45))}
      .reel-card__body{display:flex;flex-direction:column;padding:18px 20px 20px}
      .reel-card__title{margin:0 0 8px;font-family:var(--font-serif);font-size:19px;line-height:1.4;color:var(--ink)}
      .reel-card__facts{display:flex;align-items:center;gap:6px;margin:0;color:var(--gold);font-size:13px;font-weight:700}
      .reel-card__topic{color:var(--red);font-weight:800}
      .reel-card__caption{margin:10px 0 0;color:var(--muted);font-size:14px;line-height:1.7}
      .reels-lightbox{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px}
      .reels-lightbox__backdrop{position:absolute;inset:0}
      .reels-lightbox__video{position:relative;max-width:min(380px,72vw);max-height:74vh;border-radius:14px;background:#000;box-shadow:0 30px 80px rgba(0,0,0,0.5)}
      .reels-lightbox__title{position:relative;max-width:640px;margin:0;color:#f3d58b;font-size:17px;font-weight:700;text-align:center}
      .reels-lightbox__caption{position:relative;max-width:640px;margin:0;color:rgba(255,255,255,0.8);font-size:14px;line-height:1.7;text-align:center;white-space:pre-line}
      .reels-lightbox .lightbox-close{top:18px;right:24px}
      .reels-lightbox .lightbox-close svg{width:22px;height:22px}
      @media (max-width:980px){.reels-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
      @media (max-width:640px){.reels-grid{grid-template-columns:1fr}.reels-lightbox__video{max-width:86vw}}
    </style>"""


def build(lang: str) -> str:
    html = SRC.read_text(encoding="utf-8")
    header = re.search(r"<header[\s\S]*?</header>", html).group(0)
    footer = re.search(r"<footer[\s\S]*?</footer>", html).group(0)

    if lang == "th":
        nav = header
        main = MAIN_TH
        title = "รีลส์ฮวงจุ้ย | วิดีโอสั้น Fengshui Balance"
        desc = "รีลส์ฮวงจุ้ย Fengshui Balance — คำตอบสั้น ในไม่ถึงนาที โดยอาจารย์สุภชัย วิวัฒนะประเสริฐ ทั้งตี่จู้ ประตูบ้าน และยุค 9"
        canonical = "https://fengshuibalance.net/reels.html"
        alt_en = "https://fengshuibalance.net/en/reels.html"
        scripts = """    <script src="reels.js?v=20261221a" defer></script>
    <script src="reels-render.js?v=20261221a" defer></script>
    <script src="script.js?v=20261215a" defer></script>"""
        body_class = 'class="subpage"'
    else:
        # EN: rewrite nav hrefs to ../ and language default EN
        nav = header.replace('href="index.html#', 'href="../index.html#')
        nav = re.sub(r'href="(projects|articles|ajarn-suppachai|ajarn-grianggrai|brand-portfolio)\.html"',
                     r'href="../\1.html"', nav)
        main = MAIN_EN
        title = "Fengshui Reels | Fengshui Balance"
        desc = "Fengshui Balance reels — short video answers by Ajarn Suppachai: spirit houses, doors, and Period-9 homes."
        canonical = "https://fengshuibalance.net/en/reels.html"
        alt_en = "https://fengshuibalance.net/reels.html"
        scripts = """    <script src="../reels.js?v=20261221a" defer></script>
    <script src="../reels-render.js?v=20261221a" defer></script>
    <script src="../script.js?v=20261215a" defer></script>"""
        body_class = 'class="subpage"'

    out = f"""<!doctype html>
<html lang="{'en' if lang == 'en' else 'th'}">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <meta name="robots" content="index, follow, max-image-preview:large">
    <meta name="description" content="{desc}">
    <link rel="canonical" href="{canonical}">
    <link rel="alternate" hreflang="{'en' if lang == 'en' else 'th'}" href="{canonical}">
    <link rel="alternate" hreflang="{'th' if lang == 'en' else 'en'}" href="{alt_en}">
    <link rel="alternate" hreflang="x-default" href="https://fengshuibalance.net/reels.html">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{desc}">
    <meta property="og:type" content="website">
    <meta property="og:url" content="{canonical}">
    <meta property="og:site_name" content="Fengshui Balance">
    <meta property="og:locale" content="{'en_US' if lang == 'en' else 'th_TH'}">
    <meta property="og:image" content="https://fengshuibalance.net/assets/images/reels/ep07-wei-054.jpg">
    <meta property="og:image:width" content="540">
    <meta property="og:image:height" content="960">
    <meta property="og:image:alt" content="Fengshui Balance — รีลส์ฮวงจุ้ย">
    <meta property="fb:app_id" content="914737241717875">
    <link rel="icon" href="/assets/favicon.svg?v=2027a" type="image/svg+xml">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=Manrope:wght@400;600;700&family=Noto+Sans+Thai:wght@400;600;700&family=Noto+Serif+Thai:wght@700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="{'../' if lang == 'en' else ''}styles.css?v=2027a">
{REELS_CSS}
{GTAG}
  </head>
  <body {body_class}>
{nav}

{main}

    <footer class="site-footer">
      <p>Fengshui Balance — <span data-en="Nature-balanced Fengshui" data-th="ฮวงจุ้ย สมดุลแห่งธรรมชาติ">ฮวงจุ้ย สมดุลแห่งธรรมชาติ</span></p>
      <p><a href="{'../' if lang == 'en' else ''}index.html" data-en="Back to home" data-th="กลับหน้าแรก">{'Back to home' if lang == 'en' else 'กลับหน้าแรก'}</a></p>
    </footer>

{scripts}
  </body>
</html>
"""
    return out


def main():
    (REPO / "reels.html").write_text(build("th"), encoding="utf-8", newline="\n")
    en_dir = REPO / "en"
    en_dir.mkdir(exist_ok=True)
    (en_dir / "reels.html").write_text(build("en"), encoding="utf-8", newline="\n")
    print("built reels.html + en/reels.html")


if __name__ == "__main__":
    main()
