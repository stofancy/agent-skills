# 图片 prompt 写法

给 AI 看的骨架 + 方言 + 范例。你已经会写 prompt,这里只补 mmx/图片模型的领域事实。

## 骨架(字段顺序,不是填空模板)

```
主体+动作 → 媒介/风格 → 艺术家/画派(可选) → 构图/镜头 → 光照 → 色彩/材质 → 文字(如需) → 画质词 → 负面(避免什么)
```

不是每个都要填。用户给了细节就保留(normalize),没给且场景需要才补(augment)。别擅自加品牌/角色/叙事。

## 透明背景:静态图走 LiteLLM,别用 mmx

- **静态透明图(贴纸/头像/桌宠静态版/表情包单帧)→ LiteLLM `gpt-image-2-4k` / `gpt-image-2-2k` / `gemini-3.1-flash-image`。** 这些能出真 alpha PNG,不用抠图。
- **透明靠 prompt 措辞触发,不是 API 参数。** prompt 里写 `transparent background, cutout PNG, no background` → 稳定 `rgba`;写 `solid/plain background` → 不透明。命令见 SKILL.md「LiteLLM 图片」段(`scripts/litellm_image.py`)。
- **"会动的透明"(桌宠/表情包动画)→ mmx 出普通视频 + `scripts/mate_video.py` AI 逐帧抠像。** 没有视频模型能出透明,行业做法是抠像;背景随意(不用绿幕),isnet-anime 对卡通边缘处理干净。

## mmx 图片参数

- 输出 JPG,**无透明**。静态透明改走 LiteLLM(见上);mmx 图片适合不需要透明的场景(产品图/书封/插画)。
- `--aspect-ratio`:1:1 / 16:9 / 9:16 / 4:3 / 3:4。或 `--width/--height`(512-2048,8 的倍数)。
- `--prompt-optimizer`:mmx 自带重写器。你已经会转译,通常**不用开**(避免它改写你的精确意图);用户 prompt 极简且你也拿不准时可开。
- `--seed`:同 prompt + 同 seed = 同结果,角色一致 L2。
- `--n` + `--out-dir` + `--out-prefix`:一次多张。

## 精确文字(书封/海报/logo)

图片模型渲染文字容易糊/错字。要点:
- 文字用**引号**框住,越短越准:`title text "秋日絮语" in elegant serif`。
- 长句易错,拆成短词。中文字比英文更容易崩,书封可考虑先出无字背景图,文字后期叠(告诉用户这个选项)。
- 指定字体气质(serif/handwritten/bold sans)比指定具体字体名更可靠。

## 常见场景骨架范例

**卡通形象/桌宠底图**(方形,直接出透明 → 走 LiteLLM):
```
Cute chibi cartoon fox mascot, kawaii sticker style, bright orange fur, big sparkly eyes,
small friendly smile, fluffy white-tipped tail, sitting pose, full body, thick clean outline,
flat cel shading, centered, transparent background, cutout PNG, no background, high detail
```
> 关键:`transparent background, cutout PNG` → LiteLLM 直接出 alpha,免抠图。
> 若是要做**动画**桌宠(走 mmx 视频),底图背景随意——`mate_video.py` AI 抠像不需要绿幕、不怕撞色。

**写实产品图**:
```
Product photo of <物体>, studio lighting, seamless white backdrop, soft shadows,
85mm lens, shallow depth of field, high detail, commercial photography
```

**插画/绘本**:
```
Storybook illustration, <场景与角色>, warm watercolor style, soft edges,
gentle color palette, whimsical children's book art
```

## 图片模型方言(接其它后端时用)

mmx 可用中英文自然语言描述。切换工具时按模型调整写法。
- Midjourney:关键词堆叠,`::2` 权重,`--ar`/`--cref`。
- SDXL/SD:`(word:1.4)` 加权,配 negative prompt。
- Flux:**不支持** weighting,写自然语言完整句。
- 详见 `../vocabs/` 拿具体风格/画派词。
