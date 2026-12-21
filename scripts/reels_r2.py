# -*- coding: utf-8 -*-
"""Fixed-key R2 upload for fengshuibalance.net /reels page.

Each reel gets a STABLE object key:  social/fengshui/reels/fs-reel-<ep>-<slug>.mp4
so the site's reels.js never changes URLs when a video is re-uploaded.

Usage:
    python scripts/reels_r2.py --check     # HEAD each key, report size/status
    python scripts/reels_r2.py             # upload (PUT) all reels to fixed keys
"""
import hashlib
import hmac
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ENV_FILE = Path("C:/Users/Re dmi/mac-secrets-vault/secrets/social.env")

# ep -> (local file, fixed R2 key)
REELS = {
    "ep01": (
        "C:/Users/Re dmi/.gemini/antigravity/scratch/tiktok-ai-workflow/out/endcard-updated/"
        "EP01_ตลับเมตรฮวงจุ้ย-ขอบประตูหน้าต่างต้องตรงเลขแดงจริงไหม_wei-6668.mp4",
        "social/fengshui/reels/fs-reel-ep01-wei-6668.mp4",
    ),
    "ep02": ("C:/Users/Re dmi/Desktop/EP02_ทิศหัวนอน_wei-016.mp4", "social/fengshui/reels/fs-reel-ep02-wei-016.mp4"),
    "ep03": (
        "C:/Users/Re dmi/.gemini/antigravity/scratch/tiktok-ai-workflow/out/endcard-updated/"
        "EP03_ประตูบ้านควร-ผลักเข้า-หรือ-เปิดออก-คำตอบที่หลายคนเถียงกั_wei-052.mp4",
        "social/fengshui/reels/fs-reel-ep03-wei-052.mp4",
    ),
    "ep04": ("C:/Users/Re dmi/Desktop/EP04_สิงโตตรงข้าม_wei-021.mp4", "social/fengshui/reels/fs-reel-ep04-wei-021.mp4"),
    "ep06": ("C:/Users/Re dmi/Desktop/wei-088-EP06-final.mp4", "social/fengshui/reels/fs-reel-ep06-wei-088.mp4"),
    "ep07": ("C:/Users/Re dmi/Desktop/wei-054-CENTERED.mp4", "social/fengshui/reels/fs-reel-ep07-wei-054.mp4"),
    "ep08": ("C:/Users/Re dmi/Desktop/wei-127-CENTERED.mp4", "social/fengshui/reels/fs-reel-ep08-wei-127.mp4"),
}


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


def main():
    check = "--check" in sys.argv
    base = ENV.get("R2_PUBLIC_BASE", "").rstrip("/")
    for ep, (src, key) in REELS.items():
        p = Path(src)
        if not p.exists():
            print(f"{ep}: LOCAL FILE MISSING: {src}")
            continue
        if check:
            url = f"{base}/{key}"
            req = urllib.request.Request(url, method="HEAD")
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    same = int(r.headers.get("Content-Length", 0)) == p.stat().st_size
                    print(f"{ep}: HTTP {r.status} {r.headers.get('Content-Length')} bytes "
                          f"(local {p.stat().st_size}, match={same}) {url}")
            except Exception as e:
                print(f"{ep}: NOT UPLOADED ({e.__class__.__name__}) {url}")
            continue
        url = put_r2(p, key)
        print(f"{ep}: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
