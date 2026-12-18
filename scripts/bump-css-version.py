#!/usr/bin/env python3
"""Bump styles.css?v= on every page (Cloudflare + browser cache-bust) and print sanity checks."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
NEW = sys.argv[1] if len(sys.argv) > 1 else "2027a"

files = [p for p in glob.glob("*.html") if "googlecd80" not in p] + glob.glob("en/*.html") + glob.glob("articles/*.html")
n = 0
for p in files:
    s = open(p, encoding="utf-8", newline="").read()
    s2 = re.sub(r"(styles\.css)\?v=\d{8}[a-z]?", rf"\1?v={NEW}", s)
    if s2 != s:
        open(p, "w", encoding="utf-8", newline="").write(s2)
        n += 1
print(f"styles.css ?v= -> {NEW} in {n}/{len(files)} files")
