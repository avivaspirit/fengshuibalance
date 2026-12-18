"""Minimal runnable self-check for FB sync thin-post filter and video embed rendering."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import facebook_sync_lib as fsl  # noqa: E402


def _load_gen():
    spec = importlib.util.spec_from_file_location("gen_article", ROOT / "scripts" / "generate-article-page.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    gen = _load_gen()
    enrich = fsl.load_enrich_module()

    existing_bodies = {fsl.normalize_text("บทความซ้ำ " * 20)}

    # 1. Empty non-video post -> skipped (prevents placeholder pages like wei-6698)
    assert fsl.skip_reason_for_post({"id": "1", "message": ""}, existing_bodies) == "empty_text"

    # 2. Short 1-line promo / greeting -> skipped
    assert fsl.skip_reason_for_post({"id": "2", "message": "รับวิเคราะห์ดวง @1000 จองที่ comment"}, existing_bodies) == "thin_text"

    # 3. Longer promo/schedule notice under 400 chars -> skipped
    promo = "คิวว่าง งานฮวงจุ้ย เชียงราย จันทร์ 21 ธค. ค่าเดินทางหารครึ่ง " + ("รายละเอียดทัก inbox " * 6)
    assert len(promo) >= fsl.MIN_ARTICLE_CHARS
    assert fsl.skip_reason_for_post({"id": "3", "message": promo}, existing_bodies) == "promo_or_schedule"

    # 4. Exact duplicate body -> skipped
    assert fsl.skip_reason_for_post({"id": "4", "message": "บทความซ้ำ " * 20}, existing_bodies) == "duplicate_body"

    # 5. Real feng shui article -> accepted
    good_msg = "หลักการวัดองศาฮวงจุ้ยบ้านและออฟฟิศจากพื้นที่จริง " + ("วิเคราะห์ทิศทางและดาวเหินตามหลักวิชา " * 5)
    assert fsl.skip_reason_for_post({"id": "5", "message": good_msg}, existing_bodies) is None

    # 6. FB video post with short caption -> accepted + videoUrl extracted
    fb_video_post = {
        "id": "6",
        "message": "คลิปวิเคราะห์ฮวงจุ้ยหน้าบ้านปี 2569",
        "permalink_url": "https://www.facebook.com/FengshuiBalance/videos/1234567890/",
        "attachments": {
            "data": [{"type": "video_inline", "media_type": "video", "url": "https://www.facebook.com/FengshuiBalance/videos/1234567890/"}]
        },
    }
    assert fsl.skip_reason_for_post(fb_video_post, existing_bodies) is None
    art = fsl.build_article(fb_video_post, "wei-99999", enrich)
    assert art.get("videoUrl") == "https://www.facebook.com/FengshuiBalance/videos/1234567890/"

    # 7. Embed URL conversion & security boundary
    assert gen.embed_url_for("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert gen.embed_url_for("https://youtu.be/dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert gen.embed_url_for("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert gen.embed_url_for("https://www.tiktok.com/@fengshui/video/7123456789012345678") == "https://www.tiktok.com/embed/v2/7123456789012345678"
    assert gen.embed_url_for("https://www.facebook.com/FengshuiBalance/videos/1234567890/").startswith(
        "https://www.facebook.com/plugins/video.php?href="
    )
    assert gen.embed_url_for("javascript:alert(1)") is None
    assert gen.embed_url_for("http://www.youtube.com/watch?v=dQw4w9WgXcQ") is None
    assert gen.embed_url_for("https://evil.example/watch?v=dQw4w9WgXcQ") is None

    # 8. Rendered HTML includes video iframe, VideoObject schema, both GA4 IDs, and fixed og:image
    art["image"] = "https://scontent.fbcdn.net/v/test.jpg"
    rendered = gen.render_article_html(art, enrich)
    assert 'class="article-video-embed"' in rendered
    assert '"@type": "VideoObject"' in rendered
    assert "G-30SJEY0LYC" in rendered and "G-0ECKJR4VDH" in rendered
    assert 'content="https://scontent.fbcdn.net/v/test.jpg"' in rendered
    assert "https://fengshuibalance.net/https://" not in rendered
    assert 'content="index, follow, max-image-preview:large"' in rendered

    # 9. Thin non-video article falls back to noindex
    thin_art = dict(art, body="สั้นมาก", videoUrl="")
    thin_html = gen.render_article_html(thin_art, enrich)
    assert 'meta name="robots" content="noindex"' in thin_html

    # 10. Preview newest filter prioritizes substantive articles over thin ones
    preview = fsl.build_preview_articles(
        [
            {"id": "wei-001", "date": "2026-12-16", "body": good_msg, "metrics": {"wei": 10}},
            {"id": "wei-002", "date": "2026-12-18", "body": "สั้น", "metrics": {"wei": 1}},
        ],
        limit=1,
    )
    assert preview[0]["id"] == "wei-001"

    print("ALL 10 CHECKS PASSED")


if __name__ == "__main__":
    main()
