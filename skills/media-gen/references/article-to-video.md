# 文章转视频(长流程)

把一篇文章/公众号推文做成竖屏短视频。这是最长的流程,但拆开看就是几段确定性活 + 几个判断点。**判断交给你(AI),拼接交给 `scripts/assemble.py`。**

## 五步

### 1. 读文章,提炼脚本(你干)
- 抓核心信息,砍到能在 20-40 秒讲完。口语化、短句。
- 开头 3 秒要有钩子,结尾给一句收束/CTA。
- 输出:一段口播稿(旁白全文)+ 分句。

### 2. 先出旁白,拿真实时间轴(脚本干)
**先做 TTS,让旁白时长驱动视频时长**,不要反过来拍脑袋定每镜几秒。
```bash
mmx speech synthesize --text-file script.txt --voice <voice_id> \
  --subtitles --out narration/full.mp3
```
- `--subtitles` 会返回**真实逐句时间戳**——用它对字幕,别靠肉眼估(实测肉眼估会错 ~1 秒)。
- 选 voice 先 `mmx speech voices --language chinese --output json` 看列表。旁白语气是判断题,按文章调性选。

### 3. 按旁白分镜(你干)
- 按句子/语义切成 N 个镜头,每镜配一句旁白,记下该句的起止时间。
- **全片共用一段 style 字符串**(光线/色调/画风),每镜 prompt = 共用 style + 本镜内容,避免画风漂移。
- 有人物贯穿全片 → 读 `character-consistency.md`,先出定妆照,每镜锚定它。

### 4. 逐镜生成(mmx 干)
- 每镜先出关键帧图(可选,更可控),再 `--first-frame` 动起来;或直接 T2V。
- 有主角 → 每镜带 `--subject-image anchor.jpg`。
- **先 `mkdir -p` 目标目录**,mmx 不自动建父目录(实测 ENOENT)。
- 视频输出的画幅/分辨率不完全受 prompt 控,最终统一由 assemble 阶段 scale/pad 到 9:16。

### 5. 拼接(assemble.py 干)
```bash
python scripts/assemble.py \
  --clips clips/ \
  --audio narration/full.mp3 \
  --bgm music/bgm.mp3 \
  --subs subs.srt \
  --aspect 9:16 \
  --out final.mp4
```
`assemble.py` 会:**ffprobe 每段真实时长**(不硬编码 6 秒)→ xfade 交叉淡入拼接 → scale/pad 到目标画幅 → 烧字幕 → 混音(旁白全量 + BGM 压低到背景)。详见脚本顶部。

BGM 可选:`mmx music generate --prompt "..." --instrumental --out music/bgm.mp3`。

## 分工小结
| 谁 | 干什么 |
|---|---|
| 你(AI) | 提炼脚本、口语化改写、分镜、选语音语气、写每镜 prompt |
| mmx | TTS(带真实字幕时间)、逐镜出片、BGM |
| assemble.py | 探真实时长、拼接、烧字幕、混音、统一画幅 |
