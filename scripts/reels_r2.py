# -*- coding: utf-8 -*-
"""Fixed-key R2 upload for fengshuibalance.net /reels (all episodes from captions-data.js).

Each reel gets a STABLE object key:  social/fengshui/reels/<id>-<slug>.mp4
Idempotent: skips keys already on R2 with matching Content-Length.

Usage:
    python scripts/reels_r2.py --check     # HEAD each key, report size/status
    python scripts/reels_r2.py             # upload missing/changed reels to R2
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import hmac
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ENV_FILE = Path("C:/Users/Re dmi/mac-secrets-vault/secrets/social.env")
CAPTIONS_JS = Path("C:/Users/Re dmi/.gemini/antigravity/scratch/fengshui-reels-captions/captions-data.js")
DRIVE_DIR = Path(r"G:\My Drive\VDO reels\1.Fengshui Balance")
LOCAL_41_45 = Path("C:/Users/Re dmi/Documents/Codex/2026-12-23/fs/outputs/EP41-45")


def load_reels() -> list[tuple[str, Path, str]]:
    """Return [(id, local_mp4_path, r2_key), ...] from captions-data.js."""
    txt = CAPTIONS_JS.read_text(encoding="utf-8")
    m = re.search(r"(\[\s*\{.*\}\s*\])", txt, re.S)
    if not m:
        raise RuntimeError(f"Could not parse array in {CAPTIONS_JS}")
    items = json.loads(m.group(1))
    clips_dir = DRIVE_DIR / "Fengshui Balance Reels Clip"
    if not clips_dir.is_dir():
        clips_dir = DRIVE_DIR / "Clips"

    out = []
    for x in items:
        df = x.get("driveFile", "")
        src = None
        for cand in (clips_dir / df, DRIVE_DIR / df, LOCAL_41_45 / df):
            if df and cand.is_file():
                src = cand
                break
        key = f"social/fengshui/reels/{x['id']}-{x['slug']}.mp4"
        out.append((x["id"], src, key))
    return out


def load_env():
    env = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("export ") and "=" in line:
            k, v = line[len("export "):].split("=", 1)
            env[k] = v.strip().strip("'").strip('"')
    bashrc = Path(os.path.expanduser("~/.bashrc"))
    if bashrc.exists():
        for line in bashrc.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = l if (l := line.strip()).startswith("export ") else None
            if line and "=" in line and ("R2_ACCESS_KEY" in line or "R2_SECRET_KEY" in line):
                k, v = line[len("export "):].split("=", 1)
                env.setdefault(k, v.strip().strip("'").strip('"'))
    return env


ENV = load_env()


def head_r2_size(url: str) -> int | None:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            if r.status == 200:
                return int(r.headers.get("Content-Length", -1))
    except Exception:
        return None
    return None


def put_r2(path: Path, key: str) -> str | None:
    """Pure-stdlib AWS SigV4 PUT to R2 (pattern proven in post_social.stage_r2)."""
    ak = ENV.get("R2_ACCESS_KEY")
    sk = ENV.get("R2_SECRET_KEY")
    account = ENV.get("R2_ACCOUNT_ID")
    bucket = ENV.get("R2_BUCKET", "nadia-media")
    if not (ak and sk and account):
        print("missing R2 creds")
        return None
    host = f"{account}.r2.cloudflarestorage.com"
    mime = "video/mp4"
    data = path.read_bytes()

    now = datetime.now(timezone.utc)
    amzdate, datestamp = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(data).hexdigest()
    uri = "/" + "/".join(
        "".join(c if c.isalnum() or c in "-_.~" else f"%{ord(c):02X}" for c in part)
        for part in f"{bucket}/{key}".split("/")
    )
    headers = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amzdate,
        "x-amz-storage-class": "STANDARD",
        "content-type": mime,
        "cache-control": "public, max-age=31536000, immutable",
    }
    signed = ";".join(sorted(headers))
    canon = "\n".join(["PUT", uri, "", *[f"{k}:{headers[k]}" for k in sorted(headers)], "", signed, payload_hash])
    scope = f"{datestamp}/auto/s3/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(canon.encode()).hexdigest()])
    k = hmac.new(("AWS4" + sk).encode(), datestamp.encode(), hashlib.sha256).digest()
    for msg in ("auto", "s3", "aws4_request"):
        k = hmac.new(k, msg.encode(), hashlib.sha256).digest()
    sig = hmac.new(k, sts.encode(), hashlib.sha256).hexdigest()
    headers["authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={ak}/{scope}, SignedHeaders={signed}, Signature={sig}"
    )
    req = urllib.request.Request(f"https://{host}{uri}", data=data, method="PUT", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            if r.status != 200:
                print(f"R2 PUT -> HTTP {r.status}")
                return None
    except urllib.error.HTTPError as e:
        print(f"R2 PUT failed: HTTP {e.code} {e.read()[:200]!r}")
        return None
    except Exception as e:
        print(f"R2 PUT failed: {e}")
        return None
    return f"{ENV['R2_PUBLIC_BASE'].rstrip('/')}/{key}"


def sync_one(ep: str, p: Path | None, key: str, base: str, check: bool) -> tuple[str, str]:
    if p is None or not p.exists():
        return (ep, f"MISSING LOCAL FILE for {key}")
    url = f"{base}/{key}"
    local_sz = p.stat().st_size
    r2_sz = head_r2_size(url)
    if r2_sz == local_sz:
        return (ep, f"OK (already synced {local_sz} bytes) {url}")
    if check:
        return (ep, f"NEEDS UPLOAD (r2={r2_sz}, local={local_sz}) {url}")
    uploaded = put_r2(p, key)
    if uploaded:
        return (ep, f"UPLOADED ({local_sz/1024/1024:.1f} MB) {uploaded}")
    return (ep, f"FAILED upload {key}")


def main():
    check = "--check" in sys.argv
    base = ENV.get("R2_PUBLIC_BASE", "").rstrip("/")
    reels = load_reels()
    # ponytail: 4 concurrent uploads keeps memory bounded (~250MB peak) without multipart complexity
    failures = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(sync_one, ep, p, key, base, check) for ep, p, key in reels]
        results = [f.result() for f in as_completed(futs)]
    for ep, msg in sorted(results):
        print(f"{ep}: {msg}")
        if msg.startswith(("MISSING", "FAILED")):
            failures += 1
    print(f"\nTotal: {len(results)} reels, failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
