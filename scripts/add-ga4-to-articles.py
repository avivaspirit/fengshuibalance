"""Bulk-add GA4 snippet to all existing fengshuibalance article HTML files.
Run once from repo root: python scripts/add-ga4-to-articles.py
Safe: skips files that already have the snippet. Only adds before </head>.
"""
import os
import time

GA_SNIPPET = '''<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-30SJEY0LYC"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-30SJEY0LYC');
  gtag('config', 'G-0ECKJR4VDH');
</script>'''

PRIMARY_ID = 'G-30SJEY0LYC'
SECONDARY_ID = 'G-0ECKJR4VDH'
articles_dir = os.path.join(os.path.dirname(__file__), '..', 'articles')
count = 0
skipped = 0
errors = 0

start = time.time()

for fname in sorted(os.listdir(articles_dir)):
    if not fname.endswith('.html'):
        continue
    fpath = os.path.join(articles_dir, fname)
    try:
        with open(fpath, 'r', encoding='utf-8') as f:
            html = f.read()
        if PRIMARY_ID in html and SECONDARY_ID in html:
            skipped += 1
            continue
        if PRIMARY_ID in html:
            target = f"gtag('config', '{PRIMARY_ID}');"
            if target not in html:
                errors += 1
                print(f'  ERROR: {fname}: unexpected gtag layout')
                continue
            html = html.replace(target, f"{target}\n  gtag('config', '{SECONDARY_ID}');", 1)
        else:
            html = html.replace('</head>', GA_SNIPPET + '\n</head>', 1)
        with open(fpath, 'w', encoding='utf-8', newline='\n') as f:
            f.write(html)
        count += 1
        if count % 500 == 0:
            print(f'  ... {count} files done ({time.time()-start:.1f}s)')
    except Exception as e:
        errors += 1
        print(f'  ERROR: {fname}: {e}')

elapsed = time.time() - start
print(f'\nDone: {count} added, {skipped} already had GA4, {errors} errors ({elapsed:.1f}s)')
