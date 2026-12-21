# -*- coding: utf-8 -*-
"""Add a 'รีลส์ / Reels' nav link to every page — v2 (handles all href shapes).

Inserts after the Knowledge (คลังความรู้/Knowledge) nav item in the canonical
header, matching existing markup: site-nav-link + nav-icon (inline SVG, no
emoji per owner rule) + bilingual data-en/data-th + aria-current on reels pages.

Handles both TH root pages (reels.html) and EN pages (../reels.html), plus
homepage-style hrefs (/articles).

Run: python scripts/add_reels_nav.py
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="4.5" width="19" height="15" rx="3"/><path d="M8 4.5v3M8 16.5v3M16 4.5v3M16 16.5v3M2.5 9h19M2.5 15h19"/></svg>'


def make_link(href: str, current: bool) -> str:
    cur = ' aria-current="page"' if current else ""
    return (
        f'<a href="{href}" class="site-nav-link"{cur}>'
        f'<span class="nav-icon" aria-hidden="true">{ICON}</span>'
        f'<span data-en="Reels" data-th="รีลส์">รีลส์</span></a>'
    )


# Knowledge link shapes seen in the wild:
#   href="articles.html" (subpages TH), href="/articles" (index),
#   href="../articles.html" (EN subpages), href="articles.html" aria-current (articles.html itself)
KNOWLEDGE_RE = re.compile(
    r'<a href="(?:\.\./|/)?articles(?:\.html)?"[^>]*class="site-nav-link"[^>]*>[\s\S]{0,600}?</a>'
)


def add_reels(html: str, href: str, current: bool) -> str | None:
    if f'href="{href}"' in html:  # already inserted
        return html
    m = KNOWLEDGE_RE.search(html)
    if not m:
        return None
    return html[: m.end()] + "\n        " + make_link(href, current) + html[m.end():]


def main():
    changed = []
    for page in sorted(REPO.glob("*.html")):
        if page.name in ("404.html", "googlecd80dc793ab62999.html", "reels.html"):
            continue
        html = page.read_text(encoding="utf-8")
        if "site-nav-link" not in html:
            print(f"skip (no nav): {page.name}")
            continue
        new = add_reels(html, "reels.html", current=False)
        if new is None:
            print(f"MISS (knowledge link not found): {page.name}")
            continue
        if new != html:
            page.write_text(new, encoding="utf-8", newline="\n")
            changed.append(page.name)
    for page in sorted((REPO / "en").glob("*.html")):
        if page.name == "reels.html":
            continue
        html = page.read_text(encoding="utf-8")
        if "site-nav-link" not in html:
            print(f"skip (no nav): en/{page.name}")
            continue
        new = add_reels(html, "../reels.html", current=False)
        if new is None:
            print(f"MISS: en/{page.name}")
            continue
        if new != html:
            page.write_text(new, encoding="utf-8", newline="\n")
            changed.append("en/" + page.name)

    # reels pages: nav points at self with aria-current
    for rp, href in ((REPO / "reels.html", "reels.html"), (REPO / "en" / "reels.html", "../reels.html")):
        if not rp.exists():
            print(f"missing: {rp}")
            continue
        html = rp.read_text(encoding="utf-8")
        new = add_reels(html, href, current=True)
        if new is None:
            print(f"MISS on {rp} — knowledge link not found")
            continue
        if new != html:
            rp.write_text(new, encoding="utf-8", newline="\n")
            changed.append(("" if rp.parent == REPO else "en/") + rp.name)

    print("changed:", changed if changed else "(none)")


if __name__ == "__main__":
    main()
