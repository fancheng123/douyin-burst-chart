#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量关键词球（Globe）—— 把配置里所有年份的词汇总成一颗 3D 球面词球。

和 gen_wordball.py 的区别：
    gen_wordball.py  每年一张，词在平面螺旋上铺开，像「圆盘」
    gen_globe.py     所有年份汇总成一颗，词在真实球面上，有前后景深，像「球」

原理：关键词按斐波那契球面均匀分布 → 绕 Y 轴旋转 → 正交投影到画面。
      深度（z）决定字号、亮度、绘制顺序：前半球大而亮，后半球小而暗，
      再按深度从后往前叠，就有了立体球感，纯数学计算，不依赖 GPU。

开箱即用（在项目根目录执行）：
    1) cp config/config.example.json config/config.json
    2) python3 scripts/gen_globe.py
    3) 产物 output/png/globe.png（1080x1920，可直接发图文）

用法：
    python3 scripts/gen_globe.py                     # 默认一颗球
    python3 scripts/gen_globe.py --top 60            # 用 60 个词
    python3 scripts/gen_globe.py --yaw 0.8           # 换个旋转角度
    python3 scripts/gen_globe.py --yaw 0 -o a.png --yaw 1.2 -o b.png   # 出多角度
    python3 scripts/gen_globe.py --title "我的九年" --subtitle "271 条作品"
"""
import argparse
import html
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from PIL import ImageFont
except ImportError:
    sys.exit("缺少 Pillow，请先运行: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent   # 项目根目录（scripts/ 的上一级）
W, H = 1080, 1920
CX, CY = 540, 1045          # 球心
RX, RY = 438, 540           # 球投影椭圆半径
MARGIN = 40
SAFE_TOP, SAFE_BOT = 340, 1730
BASE_SIZE = 62              # 字号基数，词多时自动下调

PALETTE = [
    "#F5F0E1", "#FF6B5B", "#7FD1C1", "#5AA9E6", "#FFC94A", "#FF8FB1",
    "#FFA35B", "#B79BE8", "#A8E06A", "#8FC7F0", "#F0A6C0", "#F2D24B",
    "#6FD0B0", "#E8B07A", "#C9B3F0", "#9ED8A0",
]


def find_font(explicit=None):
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
                family = ("Noto Serif CJK SC" if "NotoSerif" in c else
                          "Noto Sans CJK SC" if "NotoSans" in c else
                          "STSong" if "STSong" in c else
                          "SimSun" if "simsun" in c.lower() else "serif")
                return c, family
            except Exception:
                continue
    sys.exit("未找到可用中文字体。请安装 fonts-noto-cjk（Linux）或用 --font 指定字体文件。")


def find_chromium():
    for n in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome"]:
        p = shutil.which(n)
        if p:
            return p
    for p in ["/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]:
        if os.path.isfile(p):
            return p
    return None


# ---------------- 数据 ----------------

# 配置里四类词的权重：core 最大，其余依次递减
CATEGORY_WEIGHT = {"core": 3.0, "both": 2.2, "text": 1.5, "visual": 1.2}


def iter_words(block):
    """兼容两种配置结构，产出 (词, 权重)。

    新版： {"words": [["西安", 2.4], ...]}
    旧版： {"core": ["西安"], "both": [...], "text": [...], "visual": [...]}
    """
    if not isinstance(block, dict):
        return
    pairs = block.get("words")
    if isinstance(pairs, list) and pairs:
        for pair in pairs:
            if isinstance(pair, (list, tuple)) and pair:
                word = str(pair[0]).strip()
                if not word:
                    continue
                try:
                    wt = float(pair[1])
                except (TypeError, ValueError):
                    wt = 1.0
                yield word, wt
        return
    for cat, wt in CATEGORY_WEIGHT.items():
        for word in block.get(cat) or []:
            word = str(word).strip()
            if word:
                yield word, wt


def aggregate(cfg, top_n):
    """跨年份汇总关键词。得分=各年权重累加，多年出现的词自然更靠前。"""
    score, years = {}, {}
    for year, block in cfg.items():
        for word, wt in iter_words(block):
            score[word] = score.get(word, 0.0) + wt
            years.setdefault(word, set()).add(year)
    ordered = sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]
    return [(w, s, len(years[w])) for w, s in ordered]


def fib_sphere(n):
    """斐波那契球面均匀分布，返回单位向量列表。"""
    pts = []
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - (i / max(1, n - 1)) * 2
        r = math.sqrt(max(0.0, 1 - y * y))
        th = ga * i
        pts.append((math.cos(th) * r, y, math.sin(th) * r))
    return pts


def rotate_y(pts, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return [(x * c + z * s, y, -x * s + z * c) for (x, y, z) in pts]


# ---------------- 排版 ----------------

class Measurer:
    def __init__(self, font_path):
        self.font_path = font_path
        self._cache = {}

    def measure(self, text, size):
        if size not in self._cache:
            self._cache[size] = ImageFont.truetype(self.font_path, size, index=0)
        bb = self._cache[size].getbbox(text)
        return (bb[2] - bb[0]) * 1.10, (bb[3] - bb[1]) * 1.22


def hits(box, placed, pad=4):
    x, y, w, h = box
    for px, py, pw, ph in placed:
        if not (x + w + pad < px or px + pw + pad < x or
                y + h + pad < py or py + ph + pad < y):
            return True
    return False


def layout(items, measurer, yaw, base_size):
    """螺旋填充 + 碰撞避让铺满球体，再按「离球心距离」反推深度。

    这样既保证 2D 上绝不重叠（比球面投影可靠），又能让中心词大而亮、
    边缘词小而暗，视觉上就是一颗有纵深的实心球。
    """
    n = len(items)
    if n == 0:
        return []
    weights = [it[1] for it in items]
    lo, hi = min(weights), max(weights)
    span = (hi - lo) or 1.0

    # 权重大的先摆放 -> 占据球心（中心天然是最显眼的位置）
    order = sorted(range(n), key=lambda i: -(items[i][1] - lo))
    placed, out = [], []
    pad = 8

    for idx in order:
        word, score, nyear = items[idx]
        norm = (score - lo) / span
        base = base_size * (0.90 + 0.72 * norm)
        color = PALETTE[idx % len(PALETTE)]
        done = False

        for shrink in range(5):
            if done:
                break
            f0 = base * (0.88 ** shrink)
            if f0 < 21:
                break
            for step in range(9000):
                theta = step * 0.21 + yaw
                r = 2.05 * theta
                cx = CX + r * math.cos(theta)
                cy = CY + r * 0.99 * math.sin(theta)
                d = math.hypot((cx - CX) / RX, (cy - CY) / RY)
                if d > 0.995:
                    continue
                # 越靠外字号越小，强化球面纵深
                fs = int(f0 * (1.0 - 0.20 * d))
                if fs < 21:
                    continue
                w, h = measurer.measure(word, fs)
                box = (cx - w / 2, cy - h / 2, w, h)
                if box[0] < MARGIN or box[0] + w > W - MARGIN:
                    continue
                if box[1] < SAFE_TOP or box[1] + h > SAFE_BOT:
                    continue
                if hits(box, placed, pad):
                    continue
                z = math.sqrt(max(0.0, 1.0 - d * d))       # 1 球心 → 0 球缘
                placed.append(box)
                out.append({
                    "word": word, "x": cx, "y": cy, "size": fs,
                    "color": color, "alpha": 0.30 + 0.70 * z,
                    "front": z, "years": nyear,
                })
                done = True
                break

    out.sort(key=lambda d: d["front"])   # 从后往前画，前排压后排
    return out


def make_svg(words, family, title, subtitle, footer):
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         '<defs>',
         '<radialGradient id="glow" cx="50%" cy="52%" r="52%">',
         '<stop offset="0%" stop-color="#1b1409"/>',
         '<stop offset="58%" stop-color="#0d0b08"/>',
         '<stop offset="100%" stop-color="#07070a"/>',
         '</radialGradient>',
         '</defs>',
         f'<rect width="{W}" height="{H}" fill="url(#glow)"/>']
    if title:
        p.append(f'<text x="{CX}" y="188" text-anchor="middle" font-family="{family},serif" '
                 f'font-size="82" font-weight="700" fill="#F5F0E1" letter-spacing="6">'
                 f'{html.escape(title)}</text>')
    if subtitle:
        p.append(f'<text x="{CX}" y="252" text-anchor="middle" font-family="{family},serif" '
                 f'font-size="32" fill="#B9A97E" letter-spacing="5">'
                 f'{html.escape(subtitle)}</text>')
    for d in words:
        p.append(f'<text x="{d["x"]:.1f}" y="{d["y"]:.1f}" text-anchor="middle" '
                 f'dominant-baseline="central" font-family="{family},serif" '
                 f'font-size="{d["size"]}" font-weight="700" fill="{d["color"]}" '
                 f'fill-opacity="{d["alpha"]:.2f}">{html.escape(d["word"])}</text>')
    if footer:
        p.append(f'<text x="{CX}" y="1818" text-anchor="middle" font-family="{family},serif" '
                 f'font-size="28" fill="#77777d" letter-spacing="3">{html.escape(footer)}</text>')
    p.append("</svg>")
    return "\n".join(p)


def svg_to_png(svg_path, png_path, chromium):
    cmd = [chromium, "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
           "--hide-scrollbars", "--force-device-scale-factor=1",
           f"--window-size={W},{H}", f"--screenshot={png_path}", "file://" + str(svg_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    return r.returncode == 0 and os.path.isfile(png_path)


def parse_pair_list(values, default):
    """把 ['0.4','a.png','1.2','b.png'] 解析成 [(yaw, path)]，也支持只给 yaw。"""
    if not values:
        return default
    pairs, i = [], 0
    while i < len(values):
        yaw = float(values[i])
        path = values[i + 1] if i + 1 < len(values) and not _is_num(values[i + 1]) else None
        pairs.append((yaw, path))
        i += 2 if path else 1
    return pairs


def _is_num(s):
    try:
        float(s)
        return True
    except ValueError:
        return False


def main():
    ap = argparse.ArgumentParser(description="全量关键词球生成器（跨年汇总成一颗 3D 球）")
    ap.add_argument("--config", default=str(ROOT / "config" / "config.json"))
    ap.add_argument("--out", default=str(ROOT / "output"), help="输出目录")
    ap.add_argument("--top", type=int, default=54, help="词数，默认 46（30~70 之间最好看）")
    ap.add_argument("--yaw", type=float, default=0.38, help="绕 Y 轴旋转角度（弧度），默认 0.38")
    ap.add_argument("--font", help="手动指定中文字体")
    ap.add_argument("--size", type=float, default=BASE_SIZE, help="字号基数")
    ap.add_argument("--title", default="年度关键词", help="主标题，留空则不显示")
    ap.add_argument("--subtitle", help="副标题，默认自动生成")
    ap.add_argument("--footer", help="底部说明，留空则不显示")
    ap.add_argument("--name", default="globe", help="输出文件名（不含扩展名）")
    ap.add_argument("--no-png", action="store_true", help="只导出 SVG")
    ap.add_argument("--chromium", help="手动指定 Chromium")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        sys.exit(f"找不到配置 {cfg_path}\n请先执行: cp "
                 f"{ROOT / 'config' / 'config.example.json'} {cfg_path}")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}

    items = aggregate(cfg, args.top)
    if not items:
        sys.exit("配置里没有可用的关键词，检查 words 字段格式：[[\"词\", 权重], ...]")

    years = sorted(cfg.keys())
    total = sum(int(b.get("count") or 0) for b in cfg.values() if isinstance(b, dict))
    subtitle = args.subtitle
    if subtitle is None:
        span = f"{years[0]} — {years[-1]}" if years else ""
        subtitle = f"{span} · {total} 条作品" if total else span
    footer = args.footer
    if footer is None:
        footer = f"{len(items)} 个关键词 · 出现在 {len(years)} 个年份"

    font_path, family = find_font(args.font)
    M = Measurer(font_path)
    print(f"字体: {font_path}")
    print(f"汇总: {len(years)} 个年份 / {total} 条作品 → 取前 {len(items)} 个词")

    words = layout(items, M, args.yaw, args.size)
    print(f"落位: {len(words)}/{len(items)} 个词（其余因空间不足自动省略）")

    out = Path(args.out)
    (out / "svg").mkdir(parents=True, exist_ok=True)
    (out / "png").mkdir(parents=True, exist_ok=True)

    svg = make_svg(words, family, args.title, subtitle, footer)
    sp = out / "svg" / f"{args.name}.svg"
    sp.write_text(svg, encoding="utf-8")
    print(f"[OK] SVG -> {sp}")

    if not args.no_png:
        chromium = args.chromium or find_chromium()
        if not chromium:
            print("[提示] 未找到 Chromium，只导出 SVG")
        else:
            pp = out / "png" / f"{args.name}.png"
            if svg_to_png(sp, pp, chromium):
                print(f"[OK] PNG -> {pp}")
            else:
                print("[警告] PNG 截图失败，SVG 已保留")


if __name__ == "__main__":
    main()
