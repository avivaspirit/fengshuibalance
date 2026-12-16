#!/usr/bin/env python3
"""Deploy-drift watchdog for fengshuibalance.net + flowstable.net.

Compares what a real visitor gets (live data file, NO cache-bust params beyond
the one the site itself uses) with git HEAD. A green sync run proves nothing:
on two separate occasions (Oct 2026, Dec 2026) the Action stayed green for weeks
while live was frozen, because the deploy step failed under continue-on-error.

Exit code 0 = healthy, 1 = drift/failure detected. Prints one JSON line so both
GitHub Actions and the Hermes cron can consume it. Needs only: curl (via
urllib), `gh` for git HEAD (or GITHUB_TOKEN env in Actions).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

STALE_DAYS = int(os.environ.get("WATCHDOG_STALE_DAYS", "3"))
SITES = [
    {
        "name": "fengshuibalance",
        "repo": "avivaspirit/fengshuibalance",
        "home": "https://fengshuibalance.net/",
        "data_url": "https://fengshuibalance.net/articles-full.js?v={v}",
        "data_path": "articles-full.js",
        # the version the live homepage actually references
        "version_from": ["https://fengshuibalance.net/script.js?v={jsv}", r"articles-full\.js\?v=([0-9a-z]+)"],
        "js_from": ["https://fengshuibalance.net/articles", r"script\.js\?v=([0-9a-z]+)"],
        "date_re": r'"date"\s*:\s*"(\d{4}-\d{2}-\d{2})',
        "count_marker": '"sourceId"',
        "fb_page": "fengshuibalance",
    },
    {
        "name": "flowstable",
        "repo": "avivaspirit/flowstable",
        "home": "https://flowstable.net/",
        "data_url": "https://flowstable.net/assets/data/posts.json",
        "data_path": "assets/data/posts.json",
        "date_re": r'"created_time"\s*:\s*"(\d{4}-\d{2}-\d{2})',
        "count_marker": '"permalink_url"',
        "fb_page": "flowstable",
    },
]


def fetch(url: str, timeout: int = 60) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "hermes-watchdog/1.0", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def git_head(path: str, repo: str) -> str:
    # In GitHub Actions GITHUB_TOKEN is present; locally we rely on `gh` auth.
    tok = os.environ.get("GITHUB_TOKEN")
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    if tok:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github.raw+json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    out = subprocess.run(["gh", "api", f"repos/{repo}/contents/{path}", "-H", "Accept: application/vnd.github.raw+json"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:200])
    return out.stdout


def live_data(site: dict) -> tuple[str, str | None]:
    """Return (data_text, version_used). Follows the exact URL chain a browser uses."""
    v = None
    if "version_from" in site:
        jsv = None
        if "js_from" in site:
            page = fetch(site["js_from"][0])
            m = re.search(site["js_from"][1], page)
            jsv = m.group(1) if m else None
        js_url = site["version_from"][0].format(jsv=jsv or "")
        js = fetch(js_url)
        m = re.search(site["version_from"][1], js)
        v = m.group(1) if m else None
    url = site["data_url"].format(v=v) if v else site["data_url"]
    return fetch(url), v


def fb_token_ok(token: str | None, page: str) -> str:
    """Validate the FB page token against Graph API (not just 'is the secret set').

    Both pages are managed by the same user, so the fengshuibalance page token
    can read both. Returns 'ok', 'missing' (no secret in env) or 'invalid: <msg>'.
    """
    if not token:
        return "missing"
    try:
        req = urllib.request.Request(
            f"https://graph.facebook.com/v19.0/{page}?fields=id,name&access_token={token}",
            headers={"User-Agent": "hermes-watchdog/1.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            json.loads(r.read().decode("utf-8", "replace"))
        return "ok"
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"].get("message", "")[:80]
        except Exception:  # noqa: BLE001
            msg = body[:80]
        return f"invalid: {msg}"
    except Exception as e:  # noqa: BLE001
        return f"error: {str(e)[:80]}"


def main() -> int:
    today = dt.date.today()
    report = {"when": today.isoformat(), "sites": [], "problems": []}
    fb_token = os.environ.get("FB_PAGE_ACCESS_TOKEN")  # one token covers both pages (same admin)

    for site in SITES:
        row = {"site": site["name"]}
        try:
            home = fetch(site["home"], timeout=30)
            row["http_ok"] = len(home) > 1000
            live, v = live_data(site)
            row["version"] = v
            head = git_head(site["data_path"], site["repo"])
            row["live_count"] = live.count(site["count_marker"])
            row["git_count"] = head.count(site["count_marker"])
            ld = re.findall(site["date_re"], live)
            gd = re.findall(site["date_re"], head)
            row["live_latest"] = max(ld) if ld else None
            row["git_latest"] = max(gd) if gd else None
            if row["git_latest"]:
                gap = (dt.date.fromisoformat(row["git_latest"]) - dt.date.fromisoformat(row["live_latest"])).days if row["live_latest"] else 999
                row["gap_days"] = gap
                if gap > STALE_DAYS:
                    report["problems"].append(f"{site['name']}: live {row['live_latest']} vs git {row['git_latest']} — {gap} days behind")
            if row["live_count"] != row["git_count"]:
                report["problems"].append(f"{site['name']}: live has {row['live_count']} items, git has {row['git_count']}")
            row["fb_token"] = fb_token_ok(fb_token, site["fb_page"])
            if row["fb_token"] != "ok" and row["fb_token"] != "missing":
                report["problems"].append(f"{site['name']}: FB page token {row['fb_token']}")
            # 'missing' is normal for local runs (secrets only exist in Actions)
        except Exception as e:  # noqa: BLE001
            row["error"] = str(e)[:200]
            report["problems"].append(f"{site['name']}: check failed — {row['error']}")
        report["sites"].append(row)

    report["status"] = "OK" if not report["problems"] else "DRIFT"
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not report["problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
