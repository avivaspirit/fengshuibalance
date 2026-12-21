# Changelog — fengshuibalance.net

## 2026-12-21 (later) — EP2 + EP4 added → 7 reels live

**What:** Added EP2 (wei-016, ทิศหัวนอน 59s) + EP4 (wei-021, สิงโตคู่ตรงข้าม 59s) after owner's "โอเคแล้ว" (opened MP4s on Desktop for review first). Commit `3afb5e5a0`, deployed 52s. Verified live: 7 cards, posters all load (EP8 was just lazy-load, scrolls into view fine), EP2 video metadata loads 1080×1920 58.9s, 0 JS errors.

**Why:** Complete the episode set — EP5 was never built (numbering skips 5 by design, matches pipeline numbering).

## 2026-12-21 — /reels page (TH + EN)

**What:** New `/reels` page showing all FS video reels with a video lightbox, plus nav link on every page.

- `reels.html` + `en/reels.html` — subpage pattern (paper section, centered heading), 9:16 reel cards (EP badge, play overlay, duration, topic chip), dark lightbox with `<video controls>`, VideoObject JSON-LD for SEO, gtag G-30SJEY0LYC + G-0ECKJR4VDH, fb:app_id, canonical + hreflang.
- `reels.js` — data file: 5 reels (EP1 wei-6668, EP3 wei-052, EP6 wei-088, EP7 wei-054, EP8 wei-127). Poster paths are ABSOLUTE (`/assets/images/reels/…jpg`) so TH+EN pages share them. `caption: ""` field per reel — owner will supply the caption template; fill without touching layout.
- `reels-render.js` — renderer + lightbox + JSON-LD (single source of truth).
- `assets/images/reels/*.jpg` — 540×960 posters (ffmpeg frame at 1.5s).
- MP4s hosted on R2 fixed keys `social/fengshui/reels/fs-reel-<ep>-<slug>.mp4` (immutable cache-control 1y) — `scripts/reels_r2.py` uploads/checks. NOT in repo (gitignored media rule).
- `scripts/build_reels_page.py` — builds both pages from articles.html skeleton (header/nav/gtag cloned verbatim).
- `scripts/add_reels_nav.py` — inserts "รีลส์/Reels" nav link after Knowledge on every page (SVG icon, no emoji), aria-current on reels pages.
- `sitemap-main.xml` — +2 URLs (reels TH 0.9 / EN 0.8).
- GTM: both tags fire on /reels (as on articles).

**Why:** Owner wants reels visible on the website (from chat Dec 21: "ใส่ reels ใน เวปไปก่อน เด่วใส่ cap ทีหลัง") without Meta Business Suite; videos self-hosted on R2 for full control (speed, design, no IG policy risk).

**Verification:** Local serve + browser — TH & EN render 5 cards, posters load (200), lightbox opens/plays 1080×1920 video, close works, JSON-LD present, nav links added to 14 pages, sitemap updated. Console: zero JS errors.

**Status:** ⏸ NOT DEPLOYED — awaiting owner go (rule: no deploy without explicit approval). Captions pending owner template.

**Rollback:** delete reels.html, en/reels.html, reels.js, reels-render.js, assets/images/reels/, revert nav edits (git checkout — pages modified), sitemap-main.xml.
