# 抖音生成爆炸图

抖音 CLI + HyperFrames 生成年度关键词球形爆炸图、并发布为抖音图文的完整工作流。

一句话：**把你账号历年的创作主题，做成一张黑底彩色宋体的"关键词球"，直接发抖音图文。**

完整操作手册见 [agents.md](agents.md)。

---

## 快速开始（3 步出图，不需要抖音账号）

```bash
git clone https://github.com/fancheng123/douyin-burst-chart.git
cd douyin-burst-chart
python3 -m pip install -r requirements.txt
cp config.example.json config.json
python3 gen_wordball.py
```

产物在 `output/png/*.png`（1080×1920 竖屏）和 `output/svg/*.svg`。

想先探一下本机环境能不能跑：`bash bootstrap.sh` 然后 `python3 env_probe.py`。

---

## 完整链路（需要抖音账号）

```
bootstrap.sh        环境引导 + 依赖
env_probe.py        实测能力，决定技术分支（WebGL / ffmpeg / 字体 / 浏览器）
抖音 CLI 安装登录    扫码授权
fetch_videos.py     翻页拉全作品 -> all_videos.json
文案分词 + 封面识别   curated 每年关键词 -> config.json
gen_wordball.py     球形爆炸图 -> output/png/*.png
publish_image_text.py  上传图片 + 占位视频 -> 发布图文（--yes 才真发）
```

每一步的细节、命令和踩坑都在 [agents.md](agents.md)。

---

## 文件一览

| 文件 | 作用 |
|------|------|
| `agents.md` | 完整操作手册（从环境到发布） |
| `bootstrap.sh` | 幂等环境引导，跨平台 |
| `env_probe.py` | 环境能力实测，输出报告 + JSON |
| `gen_wordball.py` | 球形爆炸图生成（SVG + PNG） |
| `fetch_videos.py` | 拉取账号全部作品 |
| `publish_image_text.py` | 图文投稿（默认预演，安全） |
| `config.example.json` | 关键词配置示例 |
| `requirements.txt` | Python 依赖 |

---

## 效果预览

黑底 + 宋体衬线 + 每词一色 + 词紧密聚成球 + 核心词居中最大，竖屏 1080×1920，可直接发抖音图文。

## 说明

- 所有路径相对本仓库目录，换电脑也能跑；环境差异靠 `env_probe.py` 实测分支，不写死结论。
- `config.json`、`all_videos.json`、`output/` 等含个人数据的产物已被 `.gitignore` 忽略，不会误提交。
- 投稿相关是真实写操作，脚本默认只预演，需显式 `--yes`；建议先用 `--private 1` 仅自己可见测试。
