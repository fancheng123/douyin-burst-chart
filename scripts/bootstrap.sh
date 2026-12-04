#!/usr/bin/env bash
# 幂等环境引导：只做检测 + 安装缺失项，可反复执行。
# 设计原则：不写死任何绝对路径、不强依赖 root、Linux/macOS 通用。
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # 项目根目录（scripts/ 的上一级）
SCRIPTS="$ROOT/scripts"
PY="${PYTHON:-python3}"

echo "==> 项目目录: $ROOT"
echo "==> Python: $("$PY" --version 2>&1)"

# ---------- 1. Python 依赖 ----------
echo "==> [1/4] 安装 Python 依赖 (requirements.txt)"
"$PY" -m pip install --disable-pip-version-check -q -r "$ROOT/requirements.txt" \
  || "$PY" -m pip install --disable-pip-version-check -q --break-system-packages -r "$ROOT/requirements.txt" \
  || echo "    [警告] pip 安装失败，请手动执行: $PY -m pip install -r requirements.txt"

# ---------- 2. ffmpeg（需含 libx264）----------
echo "==> [2/4] 探测 ffmpeg"
FF=""
for c in ffmpeg /usr/bin/ffmpeg /usr/local/bin/ffmpeg; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -hide_banner -encoders 2>/dev/null | grep -qi libx264; then
    FF="$(command -v "$c")"; break
  fi
done
if [ -z "$FF" ]; then
  echo "    未找到带 libx264 的 ffmpeg，尝试安装（可能需要管理员密码）"
  if command -v apt-get >/dev/null 2>&1; then
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO apt-get update -qq && $SUDO apt-get install -y -qq ffmpeg >/dev/null 2>&1
    FF="$(command -v ffmpeg || echo /usr/bin/ffmpeg)"
  elif command -v brew >/dev/null 2>&1; then
    brew install ffmpeg >/dev/null 2>&1 && FF="$(command -v ffmpeg)"
  else
    echo "    [警告] 无法自动安装，请手动安装 ffmpeg 后重试"
  fi
fi
echo "    FFMPEG=${FF:-未找到}"

# ---------- 3. 中文字体 ----------
echo "==> [3/4] 探测中文字体"
FONT_OK="$("$PY" "$SCRIPTS/env_probe.py" --only font --quiet 2>/dev/null | tr -d '\n')"
echo "    FONT=${FONT_OK:-未找到（详见 env_probe.py 输出）}"
if command -v apt-get >/dev/null 2>&1 && [ -z "$FONT_OK" ]; then
  echo "    尝试安装 Noto CJK 字体（可能需要管理员密码）"
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
  $SUDO apt-get install -y -qq fonts-noto-cjk >/dev/null 2>&1 || echo "    [警告] 字体安装失败"
fi

# ---------- 4. 抖音 CLI（可选）----------
echo "==> [4/4] 抖音开放 CLI（发布环节才需要）"
if command -v douyin-open-cli >/dev/null 2>&1; then
  echo "    DOUYIN_CLI=$(command -v douyin-open-cli)"
else
  echo "    未安装。发布图文前按 agents.md 第 1 节安装，或执行："
  echo "      curl --fail -L --proto '=https' --proto-redir '=https' \\"
  echo "        'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' -o /tmp/install.sh && sh /tmp/install.sh"
fi

echo "==> 完成。接着运行: $PY $SCRIPTS/env_probe.py  （查看本机能力实测结果）"
