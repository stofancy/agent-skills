# 视频 prompt 写法

视频 prompt 的核心是 **motion-first**:先说清楚动了什么、镜头怎么走,再谈画面。静态图那套"堆形容词"在视频里会得到僵硬结果。

## 骨架

```
[镜头/景别] + [运镜] + [主体 + 动作] + [环境] + [光照/氛围] + [风格/画质] + [节奏]
```

一句话讲清"谁在做什么,镜头怎么跟"。动作动词是灵魂。

## mmx 视频事实(重要,决定用哪条路)

mmx 按你给的 flag **自动切模型**:

| 你想要 | 命令特征 | 实际模型 |
|---|---|---|
| 文生视频(纯 prompt) | 只有 `--prompt` | Hailuo-2.3 (T2V) |
| 图生视频(用一张图动起来) | `--first-frame img` | Hailuo-2.3 (I2V) |
| **角色一致(跨镜锁人)** | `--subject-image img` | **S2V-01** |
| 首尾帧精确插值 | `--first-frame` + `--last-frame` | 支持首尾帧的 Hailuo 模型 (SEF) |

- 输出 MP4,**无透明**,**无 loop flag**。透明→`mate_video.py`(AI 抠像,首选;chroma-key `transparent.py` 仅备选),循环→`mate_video.py --loop` 或 `loop.py`(不透明视频)。
- 单条约 6 秒,生成 1-3 分钟,同步阻塞。想拿 task id 立刻返回用 `--async`。
- **没有** duration / fps / 视频 aspect-ratio flag。画幅由 `--first-frame` 那张图的比例决定;纯 T2V 画幅不可控,要控就先出对应比例的首帧图再 I2V。
- `--download <path>`:存到指定文件。父目录不存在会 ENOENT,先建目录。

## 强制 motion(用户没说动作时该补的)

门外汉常只说"做个狐狸视频"。视频没动作 = 废片。你要补(或问):
- 主体在做什么?(走/转身/眨眼/挥手/尾巴摇)
- 镜头动不动?(不动 static / 推 push in / 拉 pull back / 横移 truck / 环绕 orbit)
- 节奏?(缓慢 slow / 正常 / 慢动作 slow motion)

桌宠/表情包这类"原地小动作"→ 明确写 `static camera` + 具体微动作(眨眼/呼吸起伏/尾巴摇),否则模型会乱加运镜。

## 反词(视频易崩,避免)

- `symmetrical` / `perfectly balanced`(视频里对称约束易撕裂)
- 精确手指/物体计数("exactly five fingers")—— 会更糟
- 自相矛盾的描述("standing still while running")
- 过多同时动作 —— 一镜一个主要动作,别塞五件事

## mmx 方言(Hailuo)

Hailuo 吃自然语言,也认方括号运镜指令:`[Push in]`、`[Truck left]`、`[Tracking shot]`、`[Static shot]`。放句首。例:
```
[Static shot] A cute orange cartoon fox sits and blinks slowly, ears twitch,
tail sways gently side to side, subtle breathing. Plain white background, unchanged.
```

`--prompt-optimizer` 同图片:你已会转译,一般不开。

## 范例

**桌宠 idle(配 transparent + loop 后处理)**:
```
[Static shot] Cute orange cartoon fox mascot idle animation. It blinks slowly,
ears twitch gently, tail sways softly, slight breathing bounce. Very subtle looping
motion. Camera fixed. Plain white background stays clean and unchanged.
```

**电影感单镜**:
```
Slow push-in on an elderly man on a park bench feeding pigeons, golden autumn morning
light, misty tree-lined path, shallow depth of field, cinematic, gentle film grain.
```

**角色一致镜(S2V-01,配 `--subject-image`)**:
```
The same short-haired girl in a red knit scarf walks forward through a snowy field,
snow falling, breath visible. Cinematic, soft overcast winter light, slow tracking shot.
```
> 见 `character-consistency.md`。注意:S2V-01 锁**脸**很稳,但服装颜色可能漂移,如实告诉用户。
