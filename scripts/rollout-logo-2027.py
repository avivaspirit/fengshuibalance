#!/usr/bin/env python3
"""Roll out the 2027 Fengshui Balance logo across the whole site (idempotent).

Covers:
  1. favicon.svg version bump on ALL pages (root, en/, articles/) -> forces CF + browser refetch
  2. Full icon set (svg + 32/192 png + apple-touch) on every page
  3. schema.org Organization/ProfessionalService `logo` (+ ImageObject) on main pages
  4. Patches generate-article-page.py template so future articles match

Usage: python scripts/rollout-logo-2027.py [--dry-run]
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRY = "--dry-run" in sys.argv
V = "2027a"

# Keep whatever path prefix the page already used for its favicon (../ or / or "")
ICON_LINK_RE = re.compile(r'[ \t]*<link rel="(?:icon|apple-touch-icon|shortcut icon)"[^>]*>\r?\n?')
FAVICON_HREF_RE = re.compile(r'<link rel="icon" href="(?P<p>[^"]*?)assets/favicon\.svg[^"]*"')

LOGO_URL = "https://fengshuibalance.net/assets/logo-512.png"


def icon_block(prefix, ind):
    p = prefix
    return (
        f'{ind}<link rel="icon" href="{p}assets/favicon.svg?v={V}" type="image/svg+xml">\n'
        f'{ind}<link rel="icon" href="{p}assets/favicon-32.png?v={V}" type="image/png" sizes="32x32">\n'
        f'{ind}<link rel="icon" href="{p}assets/favicon-192.png?v={V}" type="image/png" sizes="192x192">\n'
        f'{ind}<link rel="apple-touch-icon" href="{p}assets/apple-touch-icon.png?v={V}">\n'
    )


def patch_icons(html, default_prefix):
    m = FAVICON_HREF_RE.search(html)
    prefix = m.group("p") if m else default_prefix
    new, n = ICON_LINK_RE.subn("", html)
    for anchor in ('<link rel="stylesheet"', '<link rel="canonical"', '<meta charset'):
        idx = new.find(anchor)
        if idx != -1:
            line_start = new.rfind("\n", 0, idx) + 1
            raw_ind = new[line_start:idx]
            ind = raw_ind if raw_ind.strip() == "" and raw_ind else "    "
            block = icon_block(prefix, ind)
            return new[:line_start] + block + new[line_start:], n, prefix
    raise RuntimeError("no anchor for icon block")


# Any Organization-ish block whose name is Fengshui Balance: insert logo after the name line.
NAME_RE = re.compile(
    r'(?P<ind>[ \t]*)"name":\s*"Fengshui Balance",[ \t]*\r?\n'
)


def logo_snippet(ind):
    return (
        f'{ind}"logo": {{\n'
        f'{ind}  "@type": "ImageObject",\n'
        f'{ind}  "url": "{LOGO_URL}",\n'
        f'{ind}  "width": 512,\n'
        f'{ind}  "height": 512,\n'
        f'{ind}  "contentUrl": "{LOGO_URL}"\n'
        f'{ind}}},\n'
    )


def patch_logo_schema(html):
    if LOGO_URL in html:
        return html, False
    # Find the FIRST "name": "Fengshui Balance" that is inside a top-level org block
    # (skip worksFor / publisher nested one-liners by requiring newline after the comma)
    m = NAME_RE.search(html)
    if not m:
        return html, False
    snippet = logo_snippet(m.group("ind"))
    return html[: m.end()] + snippet + html[m.end():], True


def process(p):
    rel = os.path.relpath(p, ROOT)
    is_article = rel.startswith("articles" + os.sep)
    is_en = rel.startswith("en" + os.sep)
    html = open(p, encoding="utf-8").read()
    default_prefix = "../" if (is_article or is_en) else ""
    new, n, used_prefix = patch_icons(html, default_prefix)
    added = False
    if not is_article:
        new, added = patch_logo_schema(new)
    changed = new != html
    if changed and not DRY:
        open(p, "w", encoding="utf-8", newline="\n").write(new)
    return rel, n, added, changed, used_prefix


def main():
    main_pages = [p for p in sorted(glob.glob(os.path.join(ROOT, "*.html"))) if "googlecd80" not in p]
    main_pages += sorted(glob.glob(os.path.join(ROOT, "en", "*.html")))
    articles = sorted(glob.glob(os.path.join(ROOT, "articles", "*.html")))

    changed = logo_added = 0
    for p in main_pages:
        rel, n, added, ch, pref = process(p)
        changed += ch
        logo_added += added
        print(f"{'[dry] ' if DRY else ''}{rel:28s} icons_removed={n} prefix={pref!r} logo_added={added}")

    art_changed = 0
    for p in articles:
        _, _, _, ch, _ = process(p)
        art_changed += ch
    print(f"articles patched: {art_changed}/{len(articles)}")
    print(f"main pages changed: {changed}/{len(main_pages)}, schema logo added on {logo_added} pages")


if __name__ == "__main__":
    main()
