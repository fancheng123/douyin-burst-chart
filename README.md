# 抖音生成爆炸图

抖音 CLI + HyperFrames 生成年度关键词球形爆炸图、并发布为抖音图文的完整工作流。

一句话：**把你账号历年的创作主题，做成黑底彩色宋体的"关键词球"，直接发抖音图文。**

两种出图方式，看你想要哪种：

| 脚本 | 出什么 | 适合 |
|------|--------|------|
| `gen_wordball.py` | **每个年份一张**，那年的事聚成一颗小球 | 发年度回顾系列，一年一张 |
| `gen_globe.py` | **所有年份汇总成一颗大球**，词跨年累加、越常出现越靠中间越大 | 一条视频/图文的封面，一眼看九年 |

完整操作手册见 [docs/agents.md](docs/agents.md)。

---

## 快速开始（3 步出图，不需要抖音账号）

```bash
git clone https://github.com/fancheng123/douyin-burst-chart.git
cd douyin-burst-chart
python3 -m pip install -r requirements.txt
cp config/config.example.json config/config.json

python3 scripts/gen_globe.py        # 九年汇总成一颗球 -> output/png/globe.png
python3 scripts/gen_wordball.py     # 一年一张       -> output/png/2018.png ...
```

产物在 `output/png/`（1080×1920 竖屏）和 `output/svg/`。命令统一在**项目根目录**执行。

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
python3 scripts/gen_wordball.py       每年一颗球 -> output/png/2018.png ...
python3 scripts/gen_globe.py          九年汇总成一颗大球 -> output/png/globe.png
python3 scripts/publish_image_text.py 上传图片+占位视频 -> 发布图文（--yes 才真发）
```

### `gen_globe.py` 常用参数

```bash
python3 scripts/gen_globe.py                    # 默认 54 个词，一颗球
python3 scripts/gen_globe.py --top 70           # 词更多，球填得更满
python3 scripts/gen_globe.py --yaw 1.2          # 换个角度（螺旋起始相位）
python3 scripts/gen_globe.py --title "我的九年" --subtitle "271 条作品"
python3 scripts/gen_globe.py --footer ""        # 去掉底部说明
python3 scripts/gen_globe.py --name mine        # 输出 output/png/mine.png
```

球体是纯数学算的：词按权重从球心往外螺旋填充（碰撞避让，绝不重叠），
越靠外字号越小、越暗，形成前后纵深。不依赖 WebGL 或 GPU。

每一步的细节、命令和踩坑都在 [docs/agents.md](docs/agents.md)。

---

## 说明

- 所有路径以「项目根目录」为基准，换电脑也能跑；环境差异靠 `env_probe.py` 实测分支，不写死结论。
- `config/config.json`、`data/`、`output/` 等含个人数据的产物已被 `.gitignore` 忽略，不会误提交。
- 投稿相关是真实写操作，脚本默认只预演，需显式 `--yes`；建议先用 `--private 1` 仅自己可见测试。
