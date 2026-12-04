# 抖音生成爆炸图

抖音 CLI + HyperFrames 生成年度关键词球形爆炸图、并发布为抖音图文的完整工作流。

一句话：**把你账号历年的创作主题，做成一张黑底彩色宋体的"关键词球"，直接发抖音图文。**

完整操作手册见 [docs/agents.md](docs/agents.md)。

---

## 快速开始（3 步出图，不需要抖音账号）

```bash
git clone https://github.com/fancheng123/douyin-burst-chart.git
cd douyin-burst-chart
python3 -m pip install -r requirements.txt
cp config/config.example.json config/config.json
python3 scripts/gen_wordball.py
```

产物在 `output/png/*.png`（1080×1920 竖屏）和 `output/svg/*.svg`。命令统一在**项目根目录**执行。

想先探一下本机环境能不能跑：`bash scripts/bootstrap.sh`，然后 `python3 scripts/env_probe.py`。

---

## 目录结构

```
douyin-burst-chart/
├── docs/agents.md       完整操作手册
├── scripts/             所有可执行脚本
├── config/              配置（config.example.json / config.json）
├── data/                数据产物（作品列表、占位视频，gitignore）
├── output/              出图产物 svg/ + png/（gitignore）
├── requirements.txt     Python 依赖
└── .gitignore
```

## 完整链路（需要抖音账号）

```
bash scripts/bootstrap.sh             环境引导 + 依赖
python3 scripts/env_probe.py          实测能力，决定技术分支
抖音 CLI 安装登录                      扫码授权
python3 scripts/fetch_videos.py       翻页拉全作品 -> data/all_videos.json
文案分词 + 封面识别                     curated 每年关键词 -> config/config.json
python3 scripts/gen_wordball.py       球形爆炸图 -> output/png/*.png
python3 scripts/publish_image_text.py 上传图片+占位视频 -> 发布图文（--yes 才真发）
```

每一步的细节、命令和踩坑都在 [docs/agents.md](docs/agents.md)。

---

## 说明

- 所有路径以「项目根目录」为基准，换电脑也能跑；环境差异靠 `env_probe.py` 实测分支，不写死结论。
- `config/config.json`、`data/`、`output/` 等含个人数据的产物已被 `.gitignore` 忽略，不会误提交。
- 投稿相关是真实写操作，脚本默认只预演，需显式 `--yes`；建议先用 `--private 1` 仅自己可见测试。
