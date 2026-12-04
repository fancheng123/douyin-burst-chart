#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把多张竖屏 PNG 发布为抖音图文（Slides）。

前置：
  1) 抖音 CLI 已扫码登录
  2) output/png/ 下有 1080x1920 的图（scripts/gen_wordball.py 生成）
  3) 占位视频脚本会自动创建（存到 data/）

流程：upload-image ×N -> 上传占位视频拿 video_id -> publish(publish_way=1)

安全：默认 dry-run 只打印 payload，需显式加 --yes 才真正发布。

用法（在项目根目录执行）：
  python3 scripts/publish_image_text.py --text "年度关键词 #回忆"
  python3 scripts/publish_image_text.py --text "..." --yes   # 真正发布
"""
import json
import subprocess
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # 项目根目录（scripts/ 的上一级）
PLACEHOLDER = ROOT / "data" / "placeholder.mp4"


def run_cli(args, stdin=None):
    r = subprocess.run(["douyin-open-cli"] + args, input=stdin,
                       capture_output=True, text=True)
    s = r.stdout
    i = s.find("{")
    if i < 0:
        raise RuntimeError(f"CLI 未返回 JSON。stderr={r.stderr[:300]}")
    return json.JSONDecoder().raw_decode(s[i:])[0]


def ensure_placeholder(ffmpeg="ffmpeg"):
    if not PLACEHOLDER.is_file():
        PLACEHOLDER.parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=1",
               "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
               "-c:v", "libx264", "-t", "1", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-shortest", str(PLACEHOLDER)]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    return PLACEHOLDER


def main():
    ap = argparse.ArgumentParser(description="发布抖音图文")
    ap.add_argument("--images-dir", default=str(ROOT / "output" / "png"))
    ap.add_argument("--text", required=True, help="标题文案")
    ap.add_argument("--yes", action="store_true", help="真正发布（默认仅预演）")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--private", type=int, default=0, help="0公开 1仅自己 2好友")
    args = ap.parse_args()

    images = sorted(Path(args.images_dir).glob("*.png"))
    if not images:
        sys_exit(f"没有找到图片: {args.images_dir}/*.png")

    print(f"发现 {len(images)} 张图:")
    for im in images:
        print("  -", im.name)

    # 1. 上传图片拿 image_id
    image_ids = []
    for im in images:
        d = run_cli(["video", "upload-image", "--file", str(im), "--yes"])
        iid = extract_id(d, "image_id")
        image_ids.append(iid)
        print(f"  上传 {im.name} -> image_id={iid}")

    # 2. 占位视频拿 video_id（图文接口强制要求）
    ph = ensure_placeholder(args.ffmpeg)
    d = run_cli(["video", "upload", "--file", str(ph), "--yes"])
    vid = extract_id(d, "video_id")
    print(f"占位视频 -> video_id={vid}")

    # 3. 组装 payload
    clips = [{"image_id": iid, "slides_clip_type": 2, "width": 1080, "height": 1920,
              "is_cover": (i == 0)} for i, iid in enumerate(image_ids)]
    payload = {
        "video_id": vid,
        "text": args.text,
        "publish_way": 1,
        "publish_clip": {
            "clips": clips,
            "slides_duration": {"auto_slide_duration": 2,
                                "total_duration": 2 * len(clips)},
        },
        "private_status": args.private,
    }
    print("-" * 50)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print("-" * 50)

    if not args.yes:
        print("[预演] 加 --yes 才会真正发布。")
        return

    stdin = json.dumps(payload, ensure_ascii=False)
    d = run_cli(["video", "publish", "--data", "-", "--yes"], stdin=stdin)
    print("发布结果:", json.dumps(d, ensure_ascii=False)[:500])


def extract_id(d, key):
    """从 CLI 返回中递归找出 image_id / video_id。"""
    if isinstance(d, dict):
        if key in d:
            return str(d[key])
        for v in d.values():
            r = extract_id(v, key)
            if r:
                return r
    elif isinstance(d, list):
        for v in d:
            r = extract_id(v, key)
            if r:
                return r
    return None


def sys_exit(msg):
    import sys
    sys.exit(msg)


if __name__ == "__main__":
    main()
