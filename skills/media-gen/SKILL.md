---
name: media-gen
description: 将图片、视频和配音需求转成提示词与分镜。使用 LiteLLM 图片网关或 MiniMax 的 mmx CLI 生成素材，用 FFmpeg 和 Python 处理透明背景、无缝循环、多镜头拼接和字幕。适合桌宠、表情包、角色一致性和文章转视频。
---

# 生成和处理图片与视频

在本技能目录中运行示例，输入和输出使用任务目录的路径。按需配置工具。

- 静态图使用兼容 `/v1/images/generations` 的 LiteLLM 网关。将 `LITELLM_BASE_URL` 设为自己的网关根地址，默认 `http://localhost:4000`。通过环境变量 `LITELLM_API_KEY` 提供密钥，`IMAGE_MODEL` 填该网关的模型名。
- 视频、语音和音乐使用 [MiniMax CLI](https://github.com/MiniMax-AI/cli)。先确认 `mmx` 已登录，按安装版本的 `--help` 核对模型和参数。调用外部服务会上传提示词或参考素材，可能消耗额度。
- 后处理需要 Python 3.10+、FFmpeg 和 ffprobe。将两个可执行文件加入 PATH，或设置 `MEDIAGEN_FFMPEG` 与 `MEDIAGEN_FFPROBE`。图片处理使用 Pillow，读取拼接清单使用 PyYAML。视频抠像另需 NumPy 和 `rembg[cpu]`，首次使用可能下载模型。

## 你的工作流

1. **理解意图** —— 从大白话里榨出:主体、风格、画幅、用途、是否要透明/循环/多镜。
2. **[视频关键] 先定角色一致性等级** —— 这是视频最先要决定的事,它决定用哪条 mmx 路径(见下)。
   非专业用户不会主动提"角色一致",但只要涉及"同一个角色出现在多个画面",你就要主动处理,否则会变脸。
3. **问清楚缺的关键信息** —— 挑 2-4 个,大白话选择题,给"你来定"默认值。别一次抛 10 个。
4. **转译成专业 prompt** —— 图片和视频骨架不同(见 references)。参考 `examples/` 学骨架与方言。
5. **生成前简述你要做什么**,让用户有机会纠偏;多镜/长流程先展示规划再动手。
6. **按素材类型调用相应引擎**,需要后处理时调 `scripts/`。
7. **如实报告** —— 包括 mmx 的硬限制(见下)和你没验证的部分。

## 透明背景

- 静态透明图优先选支持透明输出的模型。提示词写明 `transparent background, cutout PNG, no background`，生成后检查实际像素。各网关对 `background` 参数的支持不同。
- 动画可先生成普通视频，用 `scripts/mate_video.py` 逐帧抠像，导出带透明通道的 WebM 或动画 WebP。`--loop` 可同时处理首尾衔接。
  ```bash
  python scripts/mate_video.py output/fox/idle.mp4 --out output/fox/idle.webm --loop 0.4 --webp output/fox/idle.webp
  ```
- **[静态 PNG 验证] `ffprobe` 报 `rgba` 只证明"有 alpha 通道",不证明"背景真透明"**(满屏不透明也是 rgba)。要二次确认:采样四角 alpha 是否为 0,或统计透明像素占比。有 Pillow 时 `Image.open(p).convert('RGBA')` 取 `getextrema()[3]`,应为 `(0, 255)`;角落 `getpixel((0,0))[3]` 应为 0。
- **[VP9 解码陷阱] 验证 WebM 透明时必须加 `-c:v libvpx-vp9` 到输入侧**,否则 ffmpeg 默认解码器会吞掉 alpha,让你误判透明丢了(`ffprobe` 报 `yuv420p` 是正常的,alpha 在单独层)。
- **动图格式:透明动画用 WebP / APNG,别用 GIF。** GIF 只有 1-bit 硬透明,边缘全是锯齿白边;WebP/APNG 是 8-bit 全 alpha,边缘平滑。桌宠/表情包首选动画 WebP(体积小)或 APNG。
- **旧路径 `transparent.py`(chroma-key 抠纯色背景)只在主体不撞背景色时用**,是 mate_video 的轻量备选。它会自动探测背景色,但 mmx 绿幕偏软,`--tolerance` 常要调到 0.25。
- **[顺序要命,仅 chroma-key 路径] 又循环又透明且走 `transparent.py` 时:先循环(不透明 mp4)再抠。** xfade 不支持 alpha,对透明 webm 循环会抹掉 alpha。`mate_video.py` 没这问题(内置 alpha 安全循环)。

## mmx 硬限制(必须知道,别踩)

按已安装版本的行为核对以下限制。

- 若 mmx 输出的 JPG 或 MP4 没有透明通道，静态图可换用支持透明输出的网关模型，动画使用 `scripts/mate_video.py` AI 抠像(chroma-key `transparent.py` 仅作备选)。
- **mmx 不做无缝循环。** 没有 loop 参数。桌宠/loading 要循环 → 生成后用 `scripts/loop.py` 做首尾交叉淡入。
- **mmx 不创建父目录。** `--out music/bgm.mp3` 若 `music/` 不存在会 ENOENT。先 `mkdir -p`。
- **mmx 不拼接多镜。** 多个 clip 合成一条片子 → 用 `scripts/assemble.py`(内部 ffmpeg)。
- **视频时长/循环无法精确控。** Hailuo 一段约 6 秒,但不保证精确,别硬编 6.0s 偏移。拼接脚本会 ffprobe 真实时长。

## 通过 LiteLLM 生成图片

```bash
python scripts/litellm_image.py --model "$IMAGE_MODEL" \
  --prompt "small orange fox, transparent background, cutout PNG, no background" \
  --out output/fox.png
```

可按模型支持的尺寸指定 `--size`，例如 `1024x1024`。省略时由网关决定。

## 调 mmx(视频引擎;也能出图/语音/音乐)

mmx 自己已做:轮询、下载、JSON 输出、错误码、region 透传。**直接 Bash 调,别包 Python wrapper。**
以下示例使用中国区 `--region cn`，按账号地区调整。

### 图片 `mmx image generate`(不透明场景的备选)
```bash
mmx image generate --region cn --prompt "<转译后的专业 prompt>" --out output/x.jpg
# 画幅:--aspect-ratio 1:1 | 16:9 | 9:16 | 4:3 | 3:4   (方形桌宠/贴纸;竖屏抖音;横屏电脑)
# 多张:--n 4 --out-dir output/ --out-prefix fox
# 精确尺寸:--width 1024 --height 1024  (先确认当前模型支持自定义尺寸)
# 复现:--seed 42   角色一致 L2 手段(同 prompt 复现;多张静态表情/姿势也靠它锁形)
# 角色一致(图,强):--subject-ref type=character,image=path-or-url
#   实测锁脸+锁服装配色都稳,漂的是画风/笔触(与视频 S2V-01 相反,那个锁脸不锁服装)。
#   要防画风漂 → prompt 里强钉画风 + 反词(NOT 3D render, NOT glossy)。
```

### 视频 `mmx video generate`(默认 I2V/T2V 都是 Hailuo-2.3)
```bash
# 文生视频
mmx video generate --region cn --prompt "<motion-first prompt>" --download output/x.mp4
# 图生视频(用图做首帧 = 角色一致 L3,视频最常用)
mmx video generate --region cn --prompt "<动作描述>" --first-frame output/char.jpg --download output/x.mp4
# 主体参考(自动切 S2V-01 = 角色一致 L4,跨镜锁脸最强)
mmx video generate --region cn --prompt "<动作>" --subject-image output/char.jpg --download output/x.mp4
# 首尾帧插值(指定起止画面)
mmx video generate --region cn --prompt "..." --first-frame a.jpg --last-frame b.jpg --download output/x.mp4
# 异步(不阻塞):--async ,拿 task id 后 mmx video task get / mmx video download
```

### 语音 `mmx speech synthesize` / 音乐 `mmx music generate`
```bash
# 配音(文章转视频用)。--subtitles 返回真实字幕时间轴,拼接对齐必用,别靠眼睛估
mmx speech synthesize --region cn --text-file script.txt --voice <id> --subtitles --out output/vo.mp3
mmx speech voices --language chinese --output json   # 先查可用嗓音
# 纯背景音乐
mmx music generate --region cn --prompt "warm piano, gentle" --instrumental --out output/bgm.mp3
```

## 角色一致性(视频核心,先决定再生成)

非专业用户不会说这个词,但只要"同一角色出现在 >1 个画面",你就必须处理。v1 用 mmx 原生能力 L1-L4:

| 等级 | 手段 | mmx | 何时用 |
|---|---|---|---|
| L1 | prompt 写死角色特征 + 独特命名 | prompt 文字 | 单图/单镜够用 |
| L2 | 同 prompt + 同 `--seed` 复现 | `--seed` | 同主体多张静图 |
| L3 | 同一张角色图做首帧 | `--first-frame` | 视频最常用,起手一致 |
| L4 | 主体参考图,跨镜锁脸 | `--subject-image`(→S2V-01) | 多镜、动作大、要求严格 |

**标准打法**:先出一张干净正脸角色图(anchor)→ 每个镜头都用**同一张** anchor 喂 `--subject-image`。
**诚实告知**:实测 S2V-01 锁脸好,但**服装/配色会漂移**(外套颜色可能变)。这是 mmx 当前上限,v1 不做 LoRA/换脸(那是 L5+,后续扩展)。
详见 `references/character-consistency.md`。

## 何时读哪个文件(渐进式披露)

**先读这些,够用就别深挖:**

| 想干啥 | 读 |
|---|---|
| 写图片 prompt(骨架/方言/范例) | `references/image-prompting.md` |
| 写视频 prompt(motion-first/运镜/反词) | `references/video-prompting.md` |
| 跨镜锁角色(L1-L4/失败诊断) | `references/character-consistency.md` |
| 文章转视频(5 阶段长流程) | `references/article-to-video.md` |
| 想用某画派/艺术家/运镜但不知叫啥 | `vocabs/*.yaml`(grep 关键词,纯词典按需查) |
| 看完整 prompt / blueprint 范例 | `examples/*.md` / `examples/blueprints/*.yaml` |
| 出静态透明图(桌宠/贴纸/头像) | `scripts/litellm_image.py`(顶部注释) |
| 视频动画抠透明(AI 抠像,首选) | `scripts/mate_video.py`(顶部注释) |
| chroma-key 抠纯色背景(备选) | `scripts/transparent.py`(顶部注释) |
| 无缝循环(不透明视频) | `scripts/loop.py`(顶部注释) |
| 多镜拼接(concat/字幕/混音) | `scripts/assemble.py`(顶部注释) |

词表供查询风格和运镜用语。根据任务选择用词，并核对最终结果。
