#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""翻页拉取抖音账号全部作品，保存为 all_videos.json（供关键词分析用）。

前置：抖音 CLI 已安装并扫码登录（douyin-open-cli auth status 显示已登录）。
用法：python3 fetch_videos.py [--out all_videos.json] [--count 30]
"""
import json
import subprocess
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # 项目根目录（scripts/ 的上一级）


def run_cli(args):
    r = subprocess.run(["douyin-open-cli"] + args, capture_output=True, text=True)
    s = r.stdout
    i = s.find("{")
    if i < 0:
        raise RuntimeError(f"CLI 未返回 JSON。stderr={r.stderr[:300]}")
    # CLI 可能输出两行 JSON，只解析第一个对象
    return json.JSONDecoder().raw_decode(s[i:])[0]


def fetch_all(count=30):
    all_items, cursor, page = {}, None, 0
    while page < 30:
        cmd = ["video", "list", "--count", str(count)]
        if cursor is not None:
            cmd += ["--max-time", str(cursor)]
        obj = run_cli(cmd)
        d = obj["data"]["data"]
        new = 0
        for a in d.get("AwemeList", []):
            aid = str(a["ItemInfo"]["BaseInfo"]["Id"])
            if aid not in all_items:
                all_items[aid] = a
                new += 1
        page += 1
        print(f"第 {page} 页: +{new} 条, 累计 {len(all_items)} 条")
        has, nxt = d.get("HasMore"), d.get("Cursor")
        if not has or not nxt or new == 0 or nxt == cursor:
            break
        cursor = nxt
    return all_items


def main():
    ap = argparse.ArgumentParser(description="拉取全部抖音作品")
    ap.add_argument("--out", default=str(ROOT / "data" / "all_videos.json"))
    ap.add_argument("--count", type=int, default=30)
    args = ap.parse_args()

    items = fetch_all(args.count)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"完成: 共 {len(items)} 条 -> {out}")


if __name__ == "__main__":
    main()
