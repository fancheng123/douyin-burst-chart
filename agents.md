# 抖音图文作品自动化工作流（Agent 操作手册）

> 记录从零搭环境 → 安装抖音开放 CLI → 用 HyperFrames 做视觉素材 → 分析账号数据 → 发布抖音图文作品的完整链路。
> 本环境为「每天可能是全新环境」，所有产物输出到 `/workspace/`。

---

## 0. 环境约定（先记住这几条）

- 不要去找 `/workspace/hyperframes` 源码或任何 `-工程源码/` 目录——它们可能不存在，也不需要。
- HyperFrames CLI 用 `npx` 自动下载，**不要 git clone**。
- 中文字体系统自带：
  - 无衬线：`/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`、`NotoSansCJK-Bold.ttc`
  - 衬线（宋体感）：`/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc`、`NotoSerifCJK-Bold.ttc`
- WebGL / Three.js **是否可用必须实测**（见 0.2），不要凭印象启用或禁用。
- 所有产物输出到 `/workspace/`。

### 0.1 bootstrap（幂等，最先执行）

保存为 `bootstrap.sh` 并执行 `bash bootstrap.sh`：

```bash
FF=""
for c in /usr/bin/ffmpeg /usr/local/bin/ffmpeg ffmpeg; do
  command -v "$c" >/dev/null 2>&1 && "$c" -hide_banner -encoders 2>/dev/null | grep -qi libx264 && FF="$c" && break
done
if [ -z "$FF" ]; then
  apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ffmpeg >/dev/null 2>&1
  FF=/usr/bin/ffmpeg
fi
echo "FFMPEG=$FF"
python3 -c "import edge_tts" 2>/dev/null || python3 -m pip install -q --break-system-packages edge-tts >/dev/null 2>&1 || python3 -m pip install -q edge-tts >/dev/null 2>&1
python3 -c "import edge_tts" && echo "EDGE_TTS=OK" || echo "EDGE_TTS=FAIL"
[ -f /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc ] && echo "FONT=OK" || { apt-get install -y -qq fonts-noto-cjk >/dev/null 2>&1; echo "FONT=INSTALLED"; }
echo "HF=使用 npx -y hyperframes@latest，无需 clone"
```

出现 `FFMPEG=...`、`EDGE_TTS=OK`、`FONT=OK` 即成功。**不要再做多余的 pip / pyenv / PEP668 尝试。** 后续渲染用这里输出的 FFMPEG 路径（通常是 `/usr/bin/ffmpeg`）。

### 0.2 两个必踩的坑（本环境实测）

**坑 1：npm 卡死的根因是 `NPM_CONFIG_CAFILE` 环境变量。** 默认腾讯源返回 http tarball 被 npm 安全策略拒绝，官方源直接挂起。所有 `npx` 命令都要带这个前缀：

```bash
env npm_config_cafile= npx -y --registry=https://registry.npmmirror.com/ hyperframes@latest <command>
```

如果 CLI 已被 npx 缓存，可直接用缓存路径避免重复下载：

```bash
HF=$(find /root/.npm/_npx -path "*hyperframes/bin/hyperframes.mjs" 2>/dev/null | head -n1)
env npm_config_cafile= node "$HF" <command>
```

**坑 2：WebGL 实测为 NULL。** 本沙箱 Chrome 144 EGL/SwANGLE 初始化失败，`canvas.getContext('webgl')` 返回 null。用最小 composition 项目 snapshot 截图确认后，渲染固定走**伪 3D（SVG 2.5D）分支**，不要尝试真 3D（Three.js / `path-traced-3d`）。云电脑环境以实际检测为准。

### 0.3 其他环境事实

- `hyperframes doctor` 会提示 `whisper-cpp`、`Kokoro TTS` 未装——都是可选项，不影响主流程。
- `chrome-headless-shell` 未装，snapshot 走普通 Chrome 截图回退，实测可用。
- `/dev/shm` 只有 64 MB（Chrome 建议 ≥256 MB），若渲染崩溃需提升 shm 或加 `--disable-dev-shm-usage`。
- `Can't open display :0` 是无图形环境的无害提示，忽略即可。

---

## 1. 抖音开放 CLI

### 1.1 安装

官方安装脚本（Linux 用 `install.sh`）：

```bash
curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' -o /tmp/install.sh
sh /tmp/install.sh
export PATH="$HOME/.local/bin:$PATH"
douyin-open-cli --version
```

CLI 装到 `/root/.local/bin/douyin-open-cli`，Skill 文档在 `/root/.agents/skills/douyin-open-cli/`。

### 1.2 登录（扫码授权）

```bash
douyin-open-cli auth login --begin     # 返回 qr_image_path，展示二维码给用户扫码
douyin-open-cli auth login --complete  # 用户扫码确认后执行
douyin-open-cli auth status            # 验证登录态、凭证过期时间、scope
```

要点：
- 二维码有效期约 10 分钟。
- `--begin` 后把二维码图片**直接分享给用户**（用图片分享工具，不要只给文件卡片）。
- 凭证约 6 小时过期，过期后 `auth status` 会提示 `reauthorization_required`，需重新扫码。

### 1.3 命令能力图谱

| 命令组 | 能力 |
|--------|------|
| `auth` | 登录、状态、退出 |
| `video` | `list`（作品列表）、`get`（详情）、`parse`/`text`（视频文本识别）、`upload`、`upload-image`、`publish` |
| `comment` | `list`（评论列表）、`reply`、`reply-list` |
| `search` | `all`/`image-text`/`users`/`video`/`vision`（V3 搜索） |
| `user` | 资料、收藏、喜欢 |
| `history` | 观看/评论/搜索/直播观看历史 |
| `avatar` / `high-code-avatar` | AI 分身管理 |
| `self` | 版本检查与升级 |

**不支持的能力：**
- ❌ **直播开播**：无 `live` 命令，授权 scope 里也没有开播/推流权限。
- ❌ **自动选音乐**：投稿只能传 `music_id`（音乐 ID），CLI 没有音乐搜索接口。
- ❌ **视频本体下载**：`video get` 只给封面+文案，没有 play_addr；无下载命令；分享页 HTML 里也没有 mp4 直链。

### 1.4 作品数据获取与翻页

```bash
douyin-open-cli video list --count 30 > videos.json
```

返回结构关键点：
- `data.data.AwemeList`：作品数组
- `data.data.HasMore`：是否还有更多
- `data.data.Cursor`：服务端游标，**可直接作为下一次的 `--max-time`**（保留相同下界，串行分页）
- 每条作品：`ItemInfo.BaseInfo.{Id,Desc,CreateTime}`、`ItemInfo.StatisticsInfo.{DiggCountI64,CommentCountI64,ShareCountI64,CollectCount}`、`ItemInfo.VideoInfo.Cover.UrlList[]`、`ItemInfo.ShareInfo.Url`

翻页循环（拉全所有作品）：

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

注意：`--data` 不能和 `--count` 混用；接口实际返回可能少于请求数（平台过滤），不等于没有登录。

### 1.5 视频内容分析的边界

| 数据 | 能否拿到 | 说明 |
|------|---------|------|
| 文案 Desc / 话题 | ✅ | 全部作品都有 |
| 封面图 | ✅ | `Cover.UrlList[0]` 可直接下载（540×960 竖屏） |
| 视频文本识别 `video parse` | ⚠️ | **仅新作品**有平台预识别文本；老作品返回 `item_id not available` |
| 视频 MP4 直链 | ❌ | 拿不到，无法逐帧/语音分析 |

结论：分析老作品靠「文案 + 封面视觉识别」两路；新作品可额外加 `video parse` 文本。

### 1.6 投稿（重点）

CLI 输出常有**两行 JSON**（第一行结果、第二行诊断），解析必须用 `raw_decode` 只取第一个对象：

```python
d, _ = json.JSONDecoder().raw_decode(s[s.find('{'):])
```

`--data @FILE` 路径解析有坑，统一用 stdin 传参：`cat payload.json | douyin-open-cli video publish --data - --yes`

#### 1.6.1 普通视频投稿

```bash
douyin-open-cli video upload --file video.mp4 --yes          # 返回 video_id
douyin-open-cli video upload-image --file cover.jpg --yes    # 返回 image_id（自定义封面）
# 参数：video_id(必填) / text / custom_cover_image_url(image_id) / cover_tsp / private_status / publish_way
```

#### 1.6.2 图文投稿（Slides）—— 本次最终形态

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

**核心坑：纯图片图文也必须传 `video_id`！** 否则报 `2100005 参数不合法 / video_id must have a value`。解决办法：上传一个 1 秒静音占位视频拿 video_id：

```bash
ffmpeg -y -f lavfi -i color=c=black:s=1080x1920:d=1 -f lavfi -i anullsrc=r=44100:cl=stereo \
  -c:v libx264 -t 1 -pix_fmt yuv420p -c:a aac -shortest /tmp/placeholder.mp4
douyin-open-cli video upload --file /tmp/placeholder.mp4 --yes
```

其他字段：
- `publish_way`：`0`=普通视频、`1`=Slides 图文、`2`=LivePhoto
- `slides_clip_type`：`2`=图片、`3`=动图、`4`=视频
- `auto_slide_duration`：固定传 `2`；`total_duration` = 图片数 × 单张时长
- `music_id`：音乐 ID，无搜索接口，不传则用抖音默认（发布后可在 App 内更换）
- `private_status`：`0`=全部、`1`=仅自己、`2`=好友可见

**验证提示**：`--dry-run` 只检查 JSON 语法，不验证 API schema，图文接口是 experimental——真实能否成功必须实发一次才知道。

#### 1.6.3 投稿后核验

新作品通常需过审核才公开可见，投稿成功但 `video list` 暂时查不到属正常。用返回的 `item_id` / `video_id` 作为凭证。

---

## 2. HyperFrames 视频/图文素材制作

### 2.1 创建项目

```bash
cd /workspace
env npm_config_cafile= npx -y --registry=https://registry.npmmirror.com/ hyperframes@latest \
  init myproj --example blank --non-interactive --skip-skills --resolution portrait
```

可用离线示例：`warm-grain`、`play-mode`、`kinetic-type`、`product-promo`、`nyt-graph`、`decision-tree`、`swiss-grid`、`vignelli`、`blank`。`path-traced-3d` 本环境不可用（WebGL NULL）。

### 2.2 关键机制

- **GSAP timeline 寻帧**：场景建好后设 `window.__hf.buildReady=true`，监听 `hf-seek` 事件按 `event.detail.time` 更新状态，**不要用 requestAnimationFrame 循环**。
- **字幕同步**：`hf-seek` 事件 + `onUpdate` 回调**双驱动**——只挂 `hf-seek` 会导致 snapshot/render 时字幕不更新。
- **确定性**：任何时刻 t 的画面都能精确还原（seek 可重复）。
- **配音**：edge-tts 生成 `voice.wav`（`zh-CN-XiaoxiaoNeural` 等），ffprobe 读时长，导出每句时间点做字幕轴。

### 2.3 渲染成片

```bash
cd myproj
env npm_config_cafile= HYPERFRAMES_FFMPEG_PATH=/usr/bin/ffmpeg \
  node "$HF" render -o "/workspace/成片.mp4"
```

**必须指定 `HYPERFRAMES_FFMPEG_PATH=/usr/bin/ffmpeg`**——HyperFrames 默认找 `/usr/local/bin/ffmpeg`（无 libx264），会失败。

### 2.4 动画质量经验

- 元素**分层错峰进场**（序号→图标→标题→描述→标签逐个弹出 + 回弹缓动），不要整块一起淡入。
- 场景间用**交叉缩放淡入淡出**转场，不要只 `opacity` 硬切。
- 背景光球持续漂浮、顶部进度条推进、字幕淡入淡出。
- emoji 图标在部分帧显示成方块 → 改用**内联 SVG 图标**。

### 2.5 品牌水印规范（明赫制作）

左上角 HTML overlay 盖在画面之上：纯文字、无胶囊背景、暖色字、字号约 34px、字重 700、低透明度（0.22～0.42，隐约可见不抢眼）、`left:64px;top:96px;z-index:99`。在 `hf-seek` 回调里按 `t` 算偏移，逐帧飘动：

```js
x = -26 + 52*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
y = 14 - 34*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
rotation = -5 + 10*(0.5+0.5*Math.sin(t/4.2*Math.PI*2));
div.style.transform = `translate(${x}px,${y}px) rotate(${rotation}deg)`;
```

---

## 3. 年度关键词词云图（本次交付形态）

参考风格：纯黑背景 + 宋体衬线 + 每词一色（传统色卡感）+ 词紧密聚成球 + 核心词居中最大。竖屏 1080×1920，可直接发抖音图文。

### 3.1 数据准备

1. 用 1.4 的方法翻页拉全所有作品到 `.all_videos.json`。
2. 文案分词（jieba + 停用词）得各年高频词。
3. 下载全部封面到 `.allcovers/`，用联系表（PIL 拼图 + 视觉识别）逐年提取画面词。
4. 从文案词 + 封面词 curated 每年一组关键词，分三类来源：
   - **双印证**（青）：文案和画面都指向
   - **仅文案**（紫）
   - **仅画面**（品红）：文案没有、靠封面补出
5. **剔除平台生成的"年度回忆"视频**（文案含 `年度回忆`/`抖音热点记忆`）——它们不是用户创作主题。

### 3.2 球形词云生成算法

核心是**阿基米德螺旋搜索 + 碰撞检测**，让词从球心向外紧密聚成球：

```python
# 按字号从大到小放词（核心词最大）
for word, sz in words:
    w, h = measure(word, sz) * 1.10   # 宽度补偿，SVG 渲染略宽
    for step in range(6000):
        theta = step * 0.13
        r = 4.2 * theta
        x = CX + r*math.cos(theta) - w/2
        y = CY + r*0.92*math.sin(theta) - h/2   # 略扁，贴合竖屏
        if not in_ball(x+w/2, y+h/2): continue   # 词中心在椭圆内
        if not in_bounds(x, y, w, h): continue   # 词四角在安全区内，防裁切
        if any(overlap(box, p) for p in placed): continue
        place(word, sz, x, y, color); break
```

关键参数（1080×1920）：
- 球心 `CX=540, CY=1000`，球半轴 `RX=455, RY=620`
- 安全区 `MARGIN=42`，`SAFE_TOP=350, SAFE_BOT=1700`（避开标题和底部说明）
- 词间距 `pad=8`（太大会散、太小会重叠）
- 字号：核心 210（2字）/160（4字），其余 150→114 递减
- 字体：`Noto Serif CJK SC`（宋体衬线），用 PIL `getbbox` 测量

### 3.3 导出 PNG

cairosvg 预览快但滤镜支持有限；正式图用 Chromium 无头截图，能完整渲染且尺寸准确：

```bash
/usr/bin/chromium --headless --no-sandbox --disable-gpu --disable-dev-shm-usage \
  --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1080,1920 --screenshot="$out" "file://$svg" >/dev/null 2>&1
```

### 3.4 发布

把 9 张图按 1.6.2 的图文投稿流程发布（9 个 image_id + 占位 video_id + `publish_way=1`）。

---

## 4. 评论自动回复（可选）

话术库匹配 + 状态文件去重，避免重复回复：

```bash
# comment_monitor.py 逻辑
# 1. comment list 拉评论（字段：cid / text）
# 2. 关键词匹配话术库，未回复过的才回
# 3. 用 /workspace/.comment_monitor_state.json 记录已回复 cid
# 4. comment reply 发送（每条回复发出前应展示正文并确认）
```

用 `automation_update` 配定时任务（如每 5 分钟）。注意：环境若重置，脚本和状态文件可能丢失，长期运营需持久化存储。每条回复按规范应先展示正文获确认，"全自动任意回复"不符合约束——可行方式是预置话术库按关键词自动匹配。

---

## 5. 完整流水线速查

```
bootstrap.sh（环境）
  → 抖音 CLI 安装 + 扫码登录
  → video list 翻页拉全 → 文案分词 + 封面识别 → curated 关键词
  → 球形词云 SVG 生成 → Chromium 导出 9 张竖屏 PNG
  → upload-image ×9 拿 image_id
  → 1 秒占位视频 upload 拿 video_id
  → publish --data - (publish_way=1 + clips + video_id + text) --yes
  → 核验发布结果（新作品需审核，列表暂不显示属正常）
```

## 6. 通用工程约定

- 解析 CLI 输出统一用 `json.JSONDecoder().raw_decode()` 取第一个 JSON 对象（输出有两行）。
- 投稿参数统一用 stdin 传：`cat payload.json | douyin-open-cli video publish --data - --yes`。
- 投稿是真实写操作，发布前列出「文件/文案/封面/可见范围/音乐」方案获用户确认。
- 每天全新环境：关键脚本（bootstrap、词云生成、评论监控）和状态文件建议纳入版本管理。
