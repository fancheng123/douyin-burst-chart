#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""环境能力实测：不凭印象，逐项探测本机真实能力并给出后续技术分支建议。

用法：
    python3 env_probe.py              # 输出完整报告
    python3 env_probe.py --json       # 机器可读 JSON（供其他脚本消费）
    python3 env_probe.py --only font  # 只探测字体（bootstrap.sh 内部调用）
"""
import os
import sys
import json
import shutil
import subprocess
import argparse

# ---------- 字体候选（跨平台，覆盖 Linux / macOS / Windows / 常见容器）----------
SERIF_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/System/Library/Fonts/STSong.ttc",          # macOS 宋体
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/Library/Fonts/Songti.ttc",
    "C:/Windows/Fonts/simsun.ttc",               # Windows 宋体
    "C:/Windows/Fonts/msyh.ttc",
]
SANS_CANDIDATES = [p.replace("Serif", "Sans") for p in SERIF_CANDIDATES] + [
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]


def probe_fonts():
    serif = next((p for p in SERIF_CANDIDATES if os.path.isfile(p)), None)
    sans = next((p for p in SANS_CANDIDATES if os.path.isfile(p)), None)
    # PIL 能否真正加载（比"文件存在"更严格）
    pil_ok = False
    if serif:
        try:
            from PIL import ImageFont
            ImageFont.truetype(serif, 40, index=0)
            pil_ok = True
        except Exception:
            pil_ok = False
    return {"serif": serif, "sans": sans, "pil_loadable": pil_ok}


def ffmpeg_path():
    """遍历所有 ffmpeg 候选，返回第一个带 libx264 的（PATH 第一个未必可用）。"""
    candidates = []
    for n in ["ffmpeg", "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/bin/ffmpeg"]:
        p = shutil.which(n) if "/" not in n else (n if os.path.isfile(n) else None)
        if p and p not in candidates:
            candidates.append(p)
    for p in candidates:
        try:
            out = subprocess.run([p, "-hide_banner", "-encoders"],
                                 capture_output=True, text=True, timeout=10).stdout
            if "libx264" in out.lower():
                return p
        except Exception:
            continue
    return None


def probe_ffmpeg():
    # 环境变量可覆盖；否则自动找带 libx264 的
    p = os.environ.get("FFMPEG")
    if p:
        return {"path": p, "has_libx264": True, "source": "env"}
    p = ffmpeg_path()
    return {"path": p, "has_libx264": bool(p), "source": "auto"}


def probe_chromium():
    names = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    for p in ["/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "C:/Program Files/Google/Chrome/Application/chrome.exe"]:
        if os.path.isfile(p):
            return p
    return None


def probe_webgl():
    """实测浏览器 WebGL 是否可用；不可用则不应启用真 3D 分支。"""
    chrome = probe_chromium()
    if not chrome:
        return {"available": False, "reason": "no chromium/chrome found"}
    import tempfile, re
    # 关键：--dump-dom 会把 <script> 源码本身也打印出来，源码里含 'WEBGL_OK' 字样，
    # 直接搜字符串会误判。改为把结果写进 <title>，再精确解析 <title> 标签内容。
    probe_html = """<!doctype html><html><head><title>INIT</title></head><body><script>
    try {
      var c = document.createElement('canvas');
      var gl = c.getContext('webgl') || c.getContext('experimental-webgl');
      document.title = gl ? 'RESULT_WEBGL_OK' : 'RESULT_WEBGL_NULL';
    } catch (e) { document.title = 'RESULT_WEBGL_NULL'; }
    </script></body></html>"""
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write(probe_html)
            path = f.name
        out = subprocess.run(
            [chrome, "--headless", "--no-sandbox", "--disable-dev-shm-usage",
             "--disable-gpu", "--dump-dom", "file://" + path],
            capture_output=True, text=True, timeout=30)
        dom = out.stdout
        os.unlink(path)
        m = re.search(r"<title>(RESULT_WEBGL_OK|RESULT_WEBGL_NULL|INIT)</title>", dom)
        result = m.group(1) if m else "INIT"
        ok = (result == "RESULT_WEBGL_OK")
        return {"available": ok, "reason": "chrome dump-dom <title> probe"}
    except Exception as e:
        return {"available": False, "reason": "probe failed: " + str(e)[:100]}


def probe_cli():
    p = shutil.which("douyin-open-cli")
    return {"installed": bool(p), "path": p}


def probe_python():
    return {"version": sys.version.split()[0], "executable": sys.executable}


def build_report(full=True):
    fonts = probe_fonts()
    report = {
        "python": probe_python(),
        "font": fonts,
        "ffmpeg": probe_ffmpeg(),
        "chromium": probe_chromium(),
        "douyin_cli": probe_cli(),
    }
    if full:
        report["webgl"] = probe_webgl()
    return report


def advise(report):
    """根据实测结果给出技术分支建议。"""
    tips = []
    if not report["font"]["pil_loadable"]:
        tips.append("未找到可被 PIL 加载的中文字体：词云会显示豆腐块。请安装 fonts-noto-cjk 或在 config 指定字体路径。")
    else:
        tips.append("中文字体 OK → 词云出图走本地 PIL 渲染分支。")
    if report["ffmpeg"]["has_libx264"]:
        tips.append("ffmpeg(x264) OK → 视频渲染 / 占位视频可用。")
    else:
        tips.append("未找到带 libx264 的 ffmpeg → 视频渲染不可用；纯图文出图不受影响。")
    wg = report.get("webgl", {})
    if wg.get("available"):
        tips.append("WebGL 可用 → HyperFrames 可尝试真 3D 分支。")
    else:
        tips.append("WebGL 不可用 → 视频渲染固定走伪 3D(SVG 2.5D)，勿用 Three.js。")
    return tips


def main():
    ap = argparse.ArgumentParser(description="环境能力实测")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--only", choices=["font", "ffmpeg", "chromium", "webgl", "cli"],
                    help="只探测单项")
    ap.add_argument("--quiet", action="store_true", help="极简输出（便于 shell 读取）")
    args = ap.parse_args()

    if args.only == "font":
        f = probe_fonts()
        print(f["serif"] if (f["serif"] and f["pil_loadable"]) else "")
        return

    full = args.only in (None, "webgl")
    report = build_report(full=full)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print("=" * 60)
    print("环境能力实测报告（本机真实能力，不凭印象）")
    print("=" * 60)
    print(f"Python      : {report['python']['version']}  ({report['python']['executable']})")
    print(f"中文字体    : {report['font']['serif'] or '未找到'}  [PIL可加载={report['font']['pil_loadable']}]")
    print(f"ffmpeg      : {report['ffmpeg']['path'] or '未找到'}  [x264={report['ffmpeg']['has_libx264']}]")
    print(f"Chromium    : {report['chromium'] or '未找到'}")
    print(f"抖音 CLI    : {report['douyin_cli']['path'] or '未安装'}")
    if full:
        print(f"WebGL       : {'可用' if report['webgl']['available'] else '不可用'}  ({report['webgl']['reason']})")
    print("-" * 60)
    print("技术分支建议：")
    for t in advise(report):
        print("  - " + t)
    print("=" * 60)


if __name__ == "__main__":
    main()
