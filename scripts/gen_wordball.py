#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""年度关键词球生成器 —— 纯黑背景 + 衬线字 + 每词一色 + 螺旋碰撞布局聚成球。

开箱即用（在项目根目录执行）：
    1) cp config/config.example.json config/config.json
    2) python3 scripts/gen_wordball.py
    3) 产物在 output/ 目录（SVG + 1080x1920 PNG）

所有路径以「项目根目录」为基准（脚本在 scripts/ 下，自动定位其父目录），
自动探测中文字体与 Chromium，不依赖任何固定绝对路径。

用法：
    python3 scripts/gen_wordball.py                        # 生成所有年份
    python3 scripts/gen_wordball.py 2018 2020              # 只生成指定年份
    python3 scripts/gen_wordball.py --config my.json       # 指定配置
    python3 scripts/gen_wordball.py --font /path/f.ttc     # 手动指定字体
    python3 scripts/gen_wordball.py --no-png               # 只出 SVG，不截图
"""
import json
import math
import html
import os
import sys
import shutil
import argparse
import subprocess
from pathlib import Path

try:
    from PIL import ImageFont
except ImportError:
    sys.exit("缺少 Pillow，请先运行: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent   # 项目根目录（scripts/ 的上一级）
W, H = 1080, 1920
CX, CY = 540, 1000           # 球心
RX, RY = 455, 620            # 球半轴（词中心分布范围）
MARGIN = 42                  # 词包围盒距画面边缘的最小留白
SAFE_TOP, SAFE_BOT = 350, 1700  # 词球纵向安全区（标题下方~底部说明上方）

# 明亮传统色板（黑底上清晰可辨），核心词用月白
PALETTE = [
    "#F5F0E1",  # 月白
    "#FF6B5B",  # 朱砂
    "#7FD1C1",  # 竹青
    "#5AA9E6",  # 靛青
    "#FFC94A",  # 藤黄
    "#FF8FB1",  # 胭脂
    "#FFA35B",  # 琥珀
    "#B79BE8",  # 绛紫
    "#A8E06A",  # 松花
    "#8FC7F0",  # 天缥
    "#F0A6C0",  # 藕荷
    "#F2D24B",  # 缃色
    "#6FD0B0",  # 石绿
    "#E8B07A",  # 杏黄
    "#C9B3F0",  # 淡紫
    "#9ED8A0",  # 嫩绿
]


def find_font(explicit=None):
    """自动探测中文字体文件；返回 (path, svg_font_family)。"""
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            sys.exit(f"指定字体不存在: {explicit}")
        return str(p), "Serif"
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/System/Library/Fonts/STSong.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "C:/Windows/Fonts/simsun.ttc",
        "C:/Windows/Fonts/msyh.ttc",
    ]
    for c in candidates:
        if os.path.isfile(c):
            try:
                ImageFont.truetype(c, 40, index=0)
                family = "Noto Serif CJK SC" if "NotoSerif" in c else \
                         "Noto Sans CJK SC" if "NotoSans" in c else \
                         "STSong" if "STSong" in c else \
                         "SimSun" if "simsun" in c.lower() else "serif"
                return c, family
            except Exception:
                continue
    sys.exit("未找到可用的中文字体。请安装 fonts-noto-cjk（Linux）或用 --font 指定字体文件。")


def find_chromium():
    for n in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome"]:
        p = shutil.which(n)
        if p:
            return p
    for p in ["/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]:
        if os.path.isfile(p):
            return p
    return None


class Measurer:
    def __init__(self, font_path):
        self.font_path = font_path
        self._cache = {}

    def font(self, sz):
        if sz not in self._cache:
            self._cache[sz] = ImageFont.truetype(self.font_path, sz, index=0)
        return self._cache[sz]

    def measure(self, text, sz):
        bb = self.font(sz).getbbox(text)
        # 宽度补偿：Chromium 渲染 SVG 时字距略宽，乘系数留出余量
        return (bb[2] - bb[0]) * 1.10, (bb[3] - bb[1]) * 1.10


def overlap(a, b, pad=8):
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    return not (ax + aw + pad < bx or bx + bw + pad < ax or ay + ah + pad < by or by + bh + pad < ay)


def in_bounds(x, y, w, h):
    """词包围盒四角必须在画面安全区内，杜绝裁切"""
    return (x - w / 2 >= MARGIN and x + w / 2 <= W - MARGIN and
            y - h / 2 >= SAFE_TOP and y + h / 2 <= SAFE_BOT)


def in_ball(cx0, cy0):
    return ((cx0 - CX) / RX) ** 2 + ((cy0 - CY) / RY) ** 2 <= 1.0


def layout(cfg, M):
    core = cfg["core"][0]
    words = [core] + cfg.get("both", []) + cfg.get("text", []) + cfg.get("visual", [])
    n = len(words)
    sizes = []
    for i in range(n):
        if i == 0:
            sz = 210 if len(core) <= 3 else (160 if len(core) == 4 else 130)
        else:
            t = (i - 1) / max(1, n - 2)
            sz = 150 - 36 * t          # 150 -> 114
        sizes.append(int(sz))

    placed, result = [], []
    for i, (word, sz) in enumerate(zip(words, sizes)):
        w, h = M.measure(word, sz)
        color = PALETTE[i % len(PALETTE)]
        got = None
        for step in range(6000):
            theta = step * 0.13
            r = 4.2 * theta
            x = CX + r * math.cos(theta) - w / 2
            y = CY + r * 0.92 * math.sin(theta) - h / 2
            cx0, cy0 = x + w / 2, y + h / 2
            if not in_ball(cx0, cy0):
                continue
            if not in_bounds(cx0, cy0, w, h):
                continue
            box = (x, y, w, h)
            if any(overlap(box, p) for p in placed):
                continue
            placed.append(box)
            got = (word, sz, color, cx0, cy0)
            break
        if got is None:  # 放不下则缩字号重试
            for sz2 in range(sz - 6, 40, -6):
                w, h = M.measure(word, sz2)
                for step in range(6000):
                    theta = step * 0.16; r = 6 * theta
                    x = CX + r * math.cos(theta) - w / 2
                    y = CY + r * 0.92 * math.sin(theta) - h / 2
                    cx0, cy0 = x + w / 2, y + h / 2
                    if not in_ball(cx0, cy0):
                        continue
                    if not in_bounds(cx0, cy0, w, h):
                        continue
                    box = (x, y, w, h)
                    if any(overlap(box, p) for p in placed):
                        continue
                    placed.append(box); got = (word, sz2, color, cx0, cy0); break
                if got:
                    break
        if got:
            result.append(got)
    return result


def make_svg(year, cfg, items, family):
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<rect width="{W}" height="{H}" fill="#08080a"/>',
         f'<text x="{CX}" y="205" text-anchor="middle" font-family="{family},serif" font-size="86" '
         f'font-weight="700" fill="#F5F0E1" letter-spacing="6">{year} 年度关键词</text>',
         f'<line x1="360" y1="248" x2="720" y2="248" stroke="#5a5a60" stroke-width="1.5"/>']
    for word, sz, color, x, y in items:
        p.append(f'<text x="{x:.0f}" y="{y:.0f}" text-anchor="middle" dominant-baseline="central" '
                 f'font-family="{family},serif" font-size="{sz}" font-weight="700" '
                 f'fill="{color}">{html.escape(word)}</text>')
    p.append(f'<text x="{CX}" y="1840" text-anchor="middle" font-family="{family},serif" '
             f'font-size="30" fill="#77777d" letter-spacing="3">'
             f'{cfg.get("count", "")} 条作品 · {len(items)} 个关键词</text>')
    p.append("</svg>")
    return "\n".join(p)


def svg_to_png(svg_path, png_path, chromium):
    cmd = [chromium, "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
           "--hide-scrollbars", "--force-device-scale-factor=1",
           f"--window-size={W},{H}", f"--screenshot={png_path}", "file://" + str(svg_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return r.returncode == 0 and os.path.isfile(png_path)


def main():
    ap = argparse.ArgumentParser(description="年度关键词球生成器")
    ap.add_argument("years", nargs="*", help="只生成指定年份，如 2018 2020")
    ap.add_argument("--config", default=str(ROOT / "config" / "config.json"), help="配置文件路径")
    ap.add_argument("--out", default=str(ROOT / "output"), help="输出目录")
    ap.add_argument("--font", help="手动指定中文字体文件路径")
    ap.add_argument("--no-png", action="store_true", help="只导出 SVG，不截图")
    ap.add_argument("--chromium", help="手动指定 Chromium/Chrome 路径")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        example = ROOT / "config" / "config.example.json"
        sys.exit(f"找不到配置 {cfg_path}\n请先执行: cp {example} {cfg_path}")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}  # 去掉说明字段

    font_path, family = find_font(args.font)
    print(f"字体: {font_path}")
    M = Measurer(font_path)

    chromium = args.chromium or find_chromium()
    if not args.no_png and not chromium:
        print("[警告] 未找到 Chromium，将只导出 SVG（可用 cairosvg 或手动转 PNG）")

    out = Path(args.out)
    (out / "svg").mkdir(parents=True, exist_ok=True)
    (out / "png").mkdir(parents=True, exist_ok=True)

    years = args.years or list(cfg.keys())
    for y in years:
        if y not in cfg:
            print(f"[跳过] 配置里没有年份 {y}")
            continue
        items = layout(cfg[y], M)
        svg = make_svg(y, cfg[y], items, family)
        sp = out / "svg" / f"{y}.png".replace(".png", ".svg")
        sp.write_text(svg, encoding="utf-8")
        line = f"[OK] {y}: {len(items)} 个词 -> {sp}"
        if not args.no_png and chromium:
            pp = out / "png" / f"{y}.png"
            if svg_to_png(sp, pp, chromium):
                line += f" , {pp}"
            else:
                line += "  [PNG截图失败，SVG已保留]"
        print(line)


if __name__ == "__main__":
    main()
