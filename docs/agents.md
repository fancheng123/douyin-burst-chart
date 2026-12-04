# 抖音年度关键词图文 · 自动化工作流手册

> 从零搭环境 → 抖音 CLI 拉作品数据 → 生成年度关键词球形爆炸图 → 发布抖音图文 → 评论自动回复。
>
> **这份手册面向"拿到仓库就能复现"**：所有路径相对本仓库目录，所有环境差异用 `env_probe.py` 实测后按分支处理，不假设任何固定绝对路径、不假设 root 权限、不假设某个沙箱特有状态。

---

## 目录

- [0. 三分钟速通](#0-三分钟速通)
- [1. 项目结构](#1-项目结构)
- [2. 环境准备（bootstrap + 实测）](#2-环境准备bootstrap--实测)
- [3. 抖音开放 CLI](#3-抖音开放-cli)
- [4. 作品数据分析](#4-作品数据分析)
- [5. 年度关键词球形爆炸图](#5-年度关键词球形爆炸图)
  - [5.4 全量汇总：九年合成一颗球](#54-全量汇总九年合成一颗球)
- [6. 发布抖音图文](#6-发布抖音图文)
- [7. HyperFrames 视频素材（可选）](#7-hyperframes-视频素材可选)
- [8. 评论自动回复（可选）](#8-评论自动回复可选)
- [9. 排错 FAQ](#9-排错-faq)
- [10. 约定与本沙箱实测备注](#10-约定与本沙箱实测备注)

---

## 0. 三分钟速通

只需要"出关键词图"的话，**不需要抖音账号**，三步即可：

```bash
git clone https://github.com/fancheng123/douyin-burst-chart.git
cd douyin-burst-chart
python3 -m pip install -r requirements.txt   # 或先 bash scripts/bootstrap.sh
cp config/config.example.json config/config.json
python3 scripts/gen_wordball.py
```

产物在 `output/png/*.png`（1080×1920 竖屏，可直接发抖音图文）和 `output/svg/*.svg`。所有命令都在**项目根目录**执行，脚本自动定位自己的分类目录。

> 想生成自己的账号数据？走第 3、4 节（需要抖音 CLI 扫码登录）。
> 想发布到抖音？走第 6 节（需要登录 + `--yes` 确认）。

---

## 1. 项目结构

```
douyin-burst-chart/
├── README.md                  # 快速开始（仓库门面）
├── requirements.txt           # Python 依赖
├── .gitignore                 # 忽略个人数据与运行产物
├── docs/                      # ── 文档 ──
│   └── agents.md              # 本手册
├── scripts/                   # ── 可执行脚本 ──
│   ├── bootstrap.sh           # 幂等环境引导：装依赖 + 检测（跨平台、不强依赖 root）
│   ├── env_probe.py           # 环境能力实测：ffmpeg / 字体 / 浏览器 / WebGL
│   ├── gen_wordball.py        # 每年一颗球：SVG + PNG，自动探测字体与浏览器
│   ├── gen_globe.py           # 九年汇总成一颗大球（跨年累加权重，带球面纵深）
│   ├── fetch_videos.py        # 翻页拉取账号全部作品 -> data/all_videos.json
│   └── publish_image_text.py  # 图文投稿：上传图片+占位视频+publish（默认预演）
├── config/                    # ── 配置 ──
│   ├── config.example.json    # 关键词配置示例（复制为 config.json 使用）
│   └── config.json            # 你的真实配置（.gitignore 忽略）
├── data/                      # ── 数据（运行时生成，.gitignore 忽略）──
│   ├── all_videos.json        # 拉取的作品数据
│   └── placeholder.mp4        # 图文投稿用的占位视频
└── output/                    # ── 产物（运行时生成，.gitignore 忽略）──
    ├── svg/                   # 矢量图（各年份 + globe）
    └── png/                   # 竖屏图（各年份 + globe.png，可直接发布）
```

**所有脚本以「项目根目录」为基准**（脚本在 `scripts/` 下，自动定位其父目录），因此命令统一在项目根目录执行：
```bash
python3 scripts/gen_wordball.py     # 产物落到项目根的 output/
```
即使从别的工作目录用绝对路径调用，产物也仍落在项目根，不会跑偏。

---

## 2. 环境准备（bootstrap + 实测）

### 2.1 前置要求

| 依赖 | 用途 | 必需? |
|------|------|------|
| Python 3.8+ | 运行所有脚本 | ✅ |
| pip | 装依赖 | ✅ |
| 中文字体 | 词云渲染（Noto CJK / 宋体 / 苹方 / 微软雅黑） | ✅ 出图必需 |
| Chromium / Chrome | SVG→PNG 截图 | ⚠️ 无则只出 SVG |
| ffmpeg（含 libx264） | 占位视频、视频渲染 | ⚠️ 仅发布/视频需要 |
| 抖音开放 CLI | 拉数据、发布 | ⚠️ 仅账号相关环节需要 |

字体是最容易踩坑的一项：Linux 装 `fonts-noto-cjk`，macOS 用自带 `STSong`/`PingFang`，Windows 用自带 `simsun`/`msyh`。`env_probe.py` 会自动探测并把结果写进 SVG 的 font-family。

### 2.2 bootstrap（幂等，先跑）

```bash
bash scripts/bootstrap.sh
```

它会：装 Python 依赖 → 探测带 x264 的 ffmpeg（没有就尝试用 apt/brew 装）→ 探测中文字体（Linux 下缺失会尝试装 Noto）→ 检查抖音 CLI。可反复执行，不会重复破坏环境。**不强依赖 root**：普通用户会在需要时尝试 `sudo`。

### 2.3 环境实测（关键：不凭印象）

```bash
python3 scripts/env_probe.py       # 人类可读报告 + 技术分支建议
python3 scripts/env_probe.py --json  # 机器可读，供脚本消费
```

它实测四项并给出分支建议：

| 探测项 | 影响的技术分支 |
|--------|---------------|
| 中文字体能否被 PIL 加载 | 能→正常出图；不能→词云豆腐块，需装字体或 `--font` 指定 |
| ffmpeg 是否含 libx264 | 有→可渲染视频/占位视频；无→纯图文出图不受影响 |
| Chromium/Chrome 是否存在 | 有→SVG 直接截 PNG；无→只出 SVG |
| WebGL 是否可用 | 可用→HyperFrames 可试真 3D；不可用→固定走伪 3D(SVG 2.5D) |

> **为什么要实测而不是写死结论**：环境会变（换机器、换浏览器版本）。本仓库早期把"WebGL=NULL"当常量写死，换环境后就错了。现在统一由 `env_probe.py` 现测现判。探测实现里特意解析 `<title>` 标签而非全 DOM 字符串——因为 Chromium `--dump-dom` 会把 `<script>` 源码本身也打印出来，直接搜字符串会把源码里的 `WEBGL_OK` 误当成探测结果。

---

## 3. 抖音开放 CLI

### 3.1 安装

官方安装脚本（Linux/macOS 用 `install.sh`）：

```bash
curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' -o /tmp/install.sh
sh /tmp/install.sh
export PATH="$HOME/.local/bin:$PATH"     # 装到用户目录，无需 root
douyin-open-cli --version
```

装完后 `douyin-open-cli` 一般在 `$HOME/.local/bin/`（Windows 用官方对应的 `.ps1` 脚本）。若 `bootstrap.sh` 已提示安装成功可跳过。

### 3.2 登录（扫码授权）

```bash
douyin-open-cli auth login --begin     # 返回 qr_image_path，把二维码展示给用户扫码
douyin-open-cli auth login --complete  # 用户扫码确认后执行
douyin-open-cli auth status            # 验证登录态、凭证过期时间、scope
```

要点：
- 二维码有效期约 10 分钟；`--begin` 后把二维码图片**直接发给用户**（图片分享，不是文件卡片）。
- 凭证约 6 小时过期，过期后 `auth status` 提示 `reauthorization_required`，需重新扫码。
- 在无图形界面的环境会出现 `Can't open display :0`，属无害提示，忽略。

### 3.3 命令能力图谱

| 命令组 | 能力 |
|--------|------|
| `auth` | 登录、状态、退出 |
| `video` | `list` 作品列表、`get` 详情、`parse`/`text` 视频文本识别、`upload`、`upload-image`、`publish` |
| `comment` | `list` 评论、`reply` 回复、`reply-list` |
| `search` | `all`/`image-text`/`users`/`video`/`vision`（V3 搜索） |
| `user` | 资料、收藏、喜欢 |
| `history` | 观看/评论/搜索/直播观看历史 |
| `avatar` / `high-code-avatar` | AI 分身管理 |
| `self` | 版本检查与升级 |

**不支持的能力：**
- ❌ **直播开播**：无 `live` 命令，授权 scope 也没有开播/推流权限。
- ❌ **自动选音乐**：投稿只能传 `music_id`，CLI 没有音乐搜索接口；不传则用抖音默认（发布后在 App 内换）。
- ❌ **视频本体下载**：`video get` 只给封面+文案，没有 play_addr；无下载命令；分享页 HTML 里也没有 mp4 直链。

### 3.4 CLI 输出的两个坑（通用）

1. **多 JSON 输出**：CLI 常输出两行 JSON（第一行结果、第二行诊断）。解析只取第一个对象：
   ```python
   obj, _ = json.JSONDecoder().raw_decode(s[s.find('{'):])
   ```
   `fetch_videos.py` / `publish_image_text.py` 已封装此逻辑。
2. **`--data @FILE` 路径解析有坑**：统一用 stdin 传参 `cat payload.json | douyin-open-cli video publish --data - --yes`。`publish_image_text.py` 已用 stdin。

---

## 4. 作品数据分析

### 4.1 拉全作品

```bash
python3 scripts/fetch_videos.py      # -> data/all_videos.json
# 指定输出 / 每页数
python3 scripts/fetch_videos.py --out data/my_videos.json --count 30
```

翻页逻辑（`Cursor` 作为下一次 `--max-time`，串行分页，靠 `Id` 去重，遇 `HasMore=false` / 无新数据 / 游标不变则停）：

```python
import subprocess, json
all_items, cursor, page = {}, None, 0
while page < 30:
    cmd = ['douyin-open-cli','video','list','--count','30']
    if cursor is not None:
        cmd += ['--max-time', str(cursor)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    s = r.stdout; i = s.find('{')
    obj, _ = json.JSONDecoder().raw_decode(s[i:])
    d = obj['data']['data']
    new = 0
    for a in d['AwemeList']:
        aid = str(a['ItemInfo']['BaseInfo']['Id'])
        if aid not in all_items:
            all_items[aid] = a; new += 1
    page += 1
    has, nxt = d.get('HasMore'), d.get('Cursor')
    if not has or not nxt or new == 0 or nxt == cursor:
        break
    cursor = nxt
```

返回结构关键点：
- `data.data.AwemeList`：作品数组；`HasMore`：是否还有；`Cursor`：下一页游标。
- 每条：`ItemInfo.BaseInfo.{Id,Desc,CreateTime}`、统计字段 `ItemInfo.StatisticsInfo.*`、`ItemInfo.VideoInfo.Cover.UrlList[]`（封面）。

注意：`--data` 不能和 `--count` 混用；接口实际返回可能少于请求数（平台过滤），不等于没登录。

### 4.2 能分析到什么（边界）

| 数据 | 能否拿到 | 说明 |
|------|---------|------|
| 文案 Desc / 话题 | ✅ | 全部作品都有 |
| 封面图 | ✅ | `Cover.UrlList[0]` 可直接下载 |
| 视频文本识别 `video parse` | ⚠️ | **仅新作品**有平台预识别文本；老作品返回 `item_id not available` |
| 视频 MP4 直链 | ❌ | 拿不到，无法逐帧/语音分析 |

结论：老作品靠「文案 + 封面视觉识别」两路；新作品可额外加 `video parse` 文本。

### 4.3 从数据到关键词

1. 文案分词：jieba + 停用词 → 各年高频词。
2. 下载全部封面，用联系表（PIL 拼图 + 视觉识别）逐画面提取词。
3. curated 每年一组关键词，三类来源分别放进配置的 `both` / `text` / `visual`：
   - **双印证**（`both`）：文案和画面都指向
   - **仅文案**（`text`）
   - **仅画面**（`visual`）：文案没有、靠封面补出
4. **剔除平台生成的"年度回忆"视频**（文案含 `年度回忆`/`抖音热点记忆`）——它们不是用户创作主题。
5. `core` 数组第一个词作为核心词（球心最大字）。

编辑 `config/config.json`（从 `config/config.example.json` 复制）即可，格式见第 5 节。

---

## 5. 年度关键词球形爆炸图

### 5.1 风格

纯黑背景 + 宋体衬线 + 每词一色（传统色卡感）+ 词紧密聚成球 + 核心词居中最大。竖屏 1080×1920，可直接发抖音图文。

### 5.2 配置格式

`config/config.json` 每年一个对象：

```json
{
  "2018": {
    "count": 5,
    "core": ["西安"],
    "both": ["长安城", "下雪"],
    "text": ["冠军", "茂茂"],
    "visual": ["QQ飞车", "钟鼓楼"]
  }
}
```

- `count`：该年作品数（只用于底部说明文字，可留空）。
- `core`：**第一个元素**是核心词，其余元素会被忽略（历史配置残留，可删）。
- `both` / `text` / `visual`：关键词数组，来源分类只影响归档，渲染时按顺序排布。

> `config/config.example.json` 是一份完整可运行示例（2018–2026）。`config/config.json` 已被 `.gitignore` 忽略，含个人数据的真实配置不会提交。

### 5.3 生成

```bash
python3 scripts/gen_wordball.py             # 全部年份
python3 scripts/gen_wordball.py 2018 2020   # 指定年份
python3 scripts/gen_wordball.py --font /path/to/font.ttc  # 手动指定字体
python3 scripts/gen_wordball.py --no-png    # 只出 SVG（无 Chromium 时）
python3 scripts/gen_wordball.py --config config/other.json --out ./myout
```

产物：
```
output/svg/2018.svg ...      # 矢量，可无损放大
output/png/2018.png ...      # 1080×1920，Chromium 无头截图
```

脚本做的事：自动探测中文字体（Linux/macOS/Windows 多候选）→ 用 PIL `getbbox` 测量词宽 → **阿基米德螺旋 + 碰撞检测**从球心向外紧密排布 → 生成黑底彩色 SVG → 调用 Chromium 无头截图出 PNG。核心参数：

| 参数 | 值 | 含义 |
|------|-----|------|
| 画布 | 1080×1920 | 竖屏 |
| 球心 | (540, 1000) | CX, CY |
| 球半轴 | RX=455, RY=620 | 词中心分布椭圆 |
| 安全区 | MARGIN=42, TOP=350, BOT=1700 | 避开标题和底部说明 |
| 词间距 | pad=8 | 太散/重叠的平衡点 |
| 字号 | 核心 210 / 其余 150→114 | 递减 |
| 配色 | 16 色传统色板 | 核心词月白，其余轮转 |

布局算法（放不下会自动缩字号重试）：

```python
for step in range(6000):
    theta = step * 0.13
    r = 4.2 * theta
    x = CX + r*math.cos(theta) - w/2
    y = CY + r*0.92*math.sin(theta) - h/2   # 略扁，贴合竖屏
    if not in_ball(x+w/2, y+h/2): continue   # 词中心在椭圆内
    if not in_bounds(x, y, w, h): continue   # 四角在安全区，防裁切
    if any(overlap(box, p) for p in placed): continue
    place(word, sz, color, x, y); break
```

### 5.4 全量汇总：九年合成一颗球

`gen_wordball.py` 是**一年一张**。要让所有年份汇总成**一颗大球**（视频/封面那种效果），用 `gen_globe.py`：

```bash
python3 scripts/gen_globe.py                    # 默认取前 54 个词，一颗球
python3 scripts/gen_globe.py --top 70           # 词更多，球更满
python3 scripts/gen_globe.py --yaw 1.2          # 换个角度（螺旋起始相位变了，词位重排）
python3 scripts/gen_globe.py --title "我的九年" --subtitle "271 条作品"
python3 scripts/gen_globe.py --footer "" --name mine
```

产物：`output/png/globe.png`（1080×1920）。

**两个脚本的区别：**

| | `gen_wordball.py` | `gen_globe.py` |
|---|---|---|
| 数据 | 单年份 `config[year]` | 全部年份跨年累加 |
| 输出 | `2018.png` … `2026.png` | `globe.png` 一张 |
| 用途 | 年度回顾系列 | 封面 / 单图一眼看全 |

**跨年权重怎么算：** 同一词在各年的得分累加，多年反复出现的词自然靠前。配置两种格式都认：

```jsonc
// 新版
{"2018": {"count": 5, "words": [["西安", 2.4], ["钟鼓楼", 1.2]]}}
// 旧版（四类词）
{"2018": {"count": 5, "core": ["西安"], "both": ["长安城"], "text": ["冠军"], "visual": ["QQ飞车"]}}
```

旧版四类词的权重：`core 3.0 > both 2.2 > text 1.5 > visual 1.2`。

**为什么不做真 3D 投影：** 试过球面斐波那契分布 + 正交投影，结果是左右挤、中间空（球面均匀不等于投影均匀），还容易裁切。改成「螺旋填充 + 距离推深度」后两个问题一起解决——2D 上绝不重叠（碰撞检测），纵深靠 `z = sqrt(1 - d²)` 反推，中心词大而亮、边缘词小而暗，视觉上就是一颗实心球，且完全不需要 WebGL/GPU。

关键参数（都在 `gen_globe.py` 顶部）：

| 参数 | 默认 | 含义 |
|------|------|------|
| `RX, RY` | 438, 540 | 球投影椭圆半径 |
| `CX, CY` | 540, 1045 | 球心 |
| `BASE_SIZE` | 62 | 字号基数 |
| 字号衰减 | `1 - 0.20*d` | d 是到球心归一化距离 |
| 亮度 | `0.30 + 0.70*z` | z 越大越靠前越亮 |
| 词间距 | `pad=8` | 比 wordball 大，避免大词贴脸 |

> 调参经验：球偏小 → 调大 `BASE_SIZE` 或调小 `RX/RY`；中心空洞 → 减小 `pad` 或增加 `--top`；边缘词看不清 → 把衰减 `0.20` 降到 `0.15`。

---

## 6. 发布抖音图文

### 6.1 前置

1. 抖音 CLI 已登录（`auth status` 正常）。
2. `output/png/` 下有图（第 5 节生成）。
3. `env_probe.py` 确认 ffmpeg 可用（需要生成占位视频）。

### 6.2 发布脚本（默认预演，安全）

```bash
python3 scripts/publish_image_text.py --text "我的年度关键词 #回忆"
# 确认打印的 payload 无误后，加 --yes 真正发布
python3 scripts/publish_image_text.py --text "我的年度关键词 #回忆" --yes
# 仅自己可见先测试
python3 scripts/publish_image_text.py --text "测试" --private 1 --yes
```

脚本流程：上传每张图拿 `image_id` → 生成并上传 1 秒黑屏静音占位视频拿 `video_id` → 组装 `publish_way=1` 图文 payload → 用 stdin 提交 publish。

### 6.3 图文 payload 结构（核心知识点）

```json
{
  "video_id": "<占位视频上传返回的ID>",
  "text": "标题文案 #话题",
  "publish_way": 1,
  "publish_clip": {
    "clips": [
      {"image_id": "<图1的image_id>", "slides_clip_type": 2, "width": 1080, "height": 1920, "is_cover": true},
      {"image_id": "<图2的image_id>", "slides_clip_type": 2, "width": 1080, "height": 1920, "is_cover": false}
    ],
    "slides_duration": {"auto_slide_duration": 2, "total_duration": 18}
  },
  "private_status": 0
}
```

**反直觉的核心坑：纯图片图文也必须传 `video_id`！** 否则报 `2100005 参数不合法 / video_id must have a value`。解决办法就是先上传一个 1 秒静音占位视频（脚本自动做）：

```bash
ffmpeg -y -f lavfi -i color=c=black:s=1080x1920:d=1 -f lavfi -i anullsrc=r=44100:cl=stereo \
  -c:v libx264 -t 1 -pix_fmt yuv420p -c:a aac -shortest placeholder.mp4
```

字段说明：
- `publish_way`：`0`=普通视频、`1`=Slides 图文、`2`=LivePhoto。
- `slides_clip_type`：`2`=图片、`3`=动图、`4`=视频。
- `auto_slide_duration`：固定 `2`；`total_duration` = 图片数 × 单张时长。
- `music_id`：音乐 ID，无搜索接口，不传用默认（发布后 App 内可换）。
- `private_status`：`0`=全部、`1`=仅自己、`2`=好友可见。

> `--dry-run` 只检查 JSON 语法，不验证 API schema；图文接口是 experimental，真实能否成功必须实发一次。所以脚本默认 `--yes` 才发布，且建议先用 `--private 1` 仅自己可见测试。

### 6.4 发布后核验

新作品通常需过审核才公开可见，投稿成功但 `video list` 暂时查不到属正常。用返回的 `item_id` / `video_id` 作为凭证。

---

## 7. HyperFrames 视频素材（可选）

> 只在需要"视频"而非"静态图文"时用。静态爆炸图走第 5 节即可，不必碰这节。

### 7.1 安装与项目创建

HyperFrames 用 `npx` 自动下载，**不要 git clone**。

```bash
env npm_config_cafile= npx -y --registry=https://registry.npmmirror.com/ \
  hyperframes@latest init myproj --example blank --non-interactive --skip-skills --resolution portrait
```

**网络提示（环境相关，非通用）**：某些公司/内网环境会出现 npm 卡死——根因常是 `NPM_CONFIG_CAFILE` 指向的 CA 证书与镜像源 tarball 不匹配，或默认源被墙。遇到时试：清空 `npm_config_cafile` + 换 npmmirror（如上）；网络正常的机器可去掉这些前缀直接用官方源。是否遇到以本机实测为准，不要默认套用。

离线示例：`warm-grain`、`play-mode`、`kinetic-type`、`product-promo`、`nyt-graph`、`decision-tree`、`swiss-grid`、`vignelli`、`blank`。

### 7.2 关键机制

- **GSAP timeline 寻帧**：场景建好后设 `window.__hf.buildReady=true`，监听 `hf-seek` 事件按 `event.detail.time` 更新状态，**不要用 requestAnimationFrame 循环**。
- **字幕同步**：`hf-seek` 事件 + `onUpdate` 回调**双驱动**——只挂 `hf-seek` 会导致 snapshot/render 时字幕不更新。
- **确定性**：任意时刻 t 的画面都能精确还原（seek 可重复）。
- **配音**：edge-tts 生成 `voice.wav`（`zh-CN-XiaoxiaoNeural` 等），ffprobe 读时长，导出每句时间点做字幕轴。

### 7.3 渲染

```bash
cd myproj
env npm_config_cafile= HYPERFRAMES_FFMPEG_PATH="$(command -v ffmpeg)" \
  node "$HF" render -o "成片.mp4"
# HF=$(find ~/.npm/_npx -path "*hyperframes/bin/hyperframes.mjs" | head -1)
```

`HYPERFRAMES_FFMPEG_PATH` 要指向**带 libx264 的那个** ffmpeg（用 `env_probe.py` 或第 2 节确认的路径），很多系统 PATH 第一个 ffmpeg 不含 x264。

### 7.4 动画质量与品牌水印

- 元素**分层错峰进场**（序号→图标→标题→描述→标签逐个弹出 + 回弹缓动），不要整块淡入。
- 场景间用**交叉缩放淡入淡出**转场，不要只 `opacity` 硬切；背景光球漂浮、顶部进度条、字幕淡入淡出。
- emoji 在部分帧显示方块 → 用内联 SVG 图标。
- **品牌水印"明赫制作"**：左上角 HTML overlay 盖在画面之上，纯文字、无胶囊背景、暖色字、字号约 34px、字重 700、低透明度（0.22～0.42，隐约可见不抢眼）、`left:64px;top:96px;z-index:99`。在 `hf-seek` 回调里按 `t` 算偏移逐帧飘动：
  ```js
  x = -26 + 52*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
  y = 14 - 34*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
  rotation = -5 + 10*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
  div.style.transform = `translate(${x}px,${y}px) rotate(${rotation}deg)`;
  ```

---

## 8. 评论自动回复（可选）

话术库匹配 + 状态文件去重，避免重复回复。逻辑骨架：

```python
# 1. comment list 拉评论（字段：cid / text）
# 2. 关键词匹配话术库，未回复过的才回
# 3. 用 .comment_monitor_state.json 记录已回复 cid
# 4. comment reply 发送（每条回复发出前应展示正文并确认）
```

用 `automation_update` 配定时任务（如每 5 分钟）；状态文件路径相对仓库目录。注意：环境若重置，状态文件可能丢失，长期运营需持久化存储。**每条回复应先展示正文获确认**——"全自动任意回复"不符合约束；可行方式是预置话术库按关键词自动匹配。

---

## 9. 排错 FAQ

| 现象 | 原因 | 处理 |
|------|------|------|
| 词云中文变豆腐块 | PIL 找不到中文字体 | 装 `fonts-noto-cjk` 或 `scripts/gen_wordball.py --font <字体文件>` |
| 只出了 SVG 没 PNG | 没找到 Chromium | 装 Chromium，或用 cairosvg 手动转，或 `--no-png` 明确只要 SVG |
| ffmpeg 报 libx264 缺失 | PATH 第一个 ffmpeg 不含 x264 | 用 `env_probe.py` 找带 x264 的路径传给 `--ffmpeg` / `HYPERFRAMES_FFMPEG_PATH` |
| npm 卡死 | CA 证书与镜像源不匹配 / 网络 | 清空 `npm_config_cafile` + 换 npmmirror（见 7.1）；以本机实测为准 |
| 投稿报 `2100005 video_id must have a value` | 图文没传占位视频 ID | 用 `scripts/publish_image_text.py`（自动生成占位视频） |
| CLI 输出解析失败 | 输出有两行 JSON | 用 `json.JSONDecoder().raw_decode()` 取第一个对象 |
| `Can't open display :0` | 无图形环境 | 无害提示，忽略 |
| 发布后列表查不到新作品 | 审核中 | 正常，用返回的 item_id/video_id 核验 |
| WebGL 真 3D 渲染失败 | 浏览器 WebGL 不可用 | `env_probe.py` 确认后走伪 3D(SVG 2.5D)，勿用 Three.js |

---

## 10. 约定与本沙箱实测备注

**通用工程约定：**
- 命令统一在项目根目录执行；脚本在 `scripts/`、配置在 `config/`、数据在 `data/`、产物在 `output/`（后三者已 gitignore）。
- 解析 CLI 输出统一用 `raw_decode()` 取第一个 JSON。
- 投稿参数用 stdin 传；投稿是真实写操作，发布前核对文案/图片/可见范围，建议先 `--private 1` 测试。
- 环境差异一律 `env_probe.py` 实测后分支，不写死结论。

**本沙箱历史实测备注（环境相关，仅供参照，不要当成通用事实）：**

| 项 | 当时结果 | 说明 |
|----|---------|------|
| WebGL | NULL | Chrome EGL/SwANGLE 初始化失败；换环境后以 `env_probe.py` 实测为准 |
| ffmpeg | `/usr/bin/ffmpeg` 有 x264，`/usr/local/bin/ffmpeg` 没有 | PATH 第一个未必可用，需逐个探测 |
| npm | 卡死于 `NPM_CONFIG_CAFILE` | 清空 + npmmirror 解决；网络正常机器无需 |
| Chrome headless-shell | 未装 | snapshot 走普通 Chrome 截图回退 |
| `/dev/shm` | 64MB | Chrome 建议 ≥256MB，崩溃时加 `--disable-dev-shm-usage` |
| HyperFrames doctor | 提示 whisper-cpp / Kokoro TTS 未装 | 可选项，不影响主流程 |

> 这些"实测备注"是**历史快照**，不是硬约束。任何一台新机器都应以 `python3 scripts/env_probe.py` 的当前输出为准来决定技术分支。
