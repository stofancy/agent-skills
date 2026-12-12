# 图片 prompt 范例集

给你看"好 prompt 长什么样",学骨架和方言,别照抄。骨架顺序参考
`references/image-prompting.md`。这里是不同场景的完整范例。

## 卡通形象 / 桌宠底图(方形)

**要透明就走 LiteLLM `gpt-image-2`**(见 SKILL.md「透明背景怎么出」),prompt 末尾写
`transparent background, cutout PNG, no background` 直接出 alpha,不用抠图:

> Cute chibi cartoon fox mascot, kawaii sticker style, bright orange fur with
> cream-white belly, big round sparkly eyes, small friendly smile, fluffy
> white-tipped tail, full-body sitting pose, thick clean outline, flat cel
> shading, centered, transparent background, cutout PNG, no background.

要点:`full-body` + `centered` 保证主体完整居中;末尾透明触发词是关键。
风格词决定画风(kawaii/flat cel shading)。若这张要拿去做**动画**桌宠(喂 mmx 首帧),
底图背景随意——动画透明走 `mate_video.py` AI 逐帧抠像(不需要绿幕、不怕撞色)。

## 贴纸(die-cut 白边)

> Die-cut sticker of a sleepy cat wearing a tiny wizard hat, glossy vinyl,
> bold white border, flat vibrant colors, simple shapes, transparent background,
> cutout PNG, no background.

## 头像 / 二次元肖像

> Anime portrait of a young woman, short black bob with blunt bangs, calm
> expression, soft rim light, muted teal background, semi-realistic shading,
> head-and-shoulders framing, high detail on eyes.

## 产品图

> Product photo of a matte-black ceramic coffee mug on a light oak table,
> soft diffused window light from the left, shallow depth of field, minimal
> Scandinavian setting, warm neutral palette, 45-degree angle, crisp focus.

## 书封 / 海报(含精确文案)

> Book cover, mystery thriller, a lone lighthouse on a stormy cliff at dusk,
> dramatic backlight, moody indigo-and-amber palette, cinematic composition,
> title text "THE LAST SIGNAL" in bold condensed sans-serif at top, author
> name "J. R. MERCER" small at bottom, leave clean space for text.

要点:文字放引号里明确写出;标明位置(top/bottom);预留 `clean space`。
文字仍可能出错,生成后核对,必要时重生成或缩短文字。

## 故事插画 / 绘本

> Children's book illustration, a small bear and a firefly sharing a lantern
> in a moonlit forest clearing, warm watercolor, soft edges, gentle glow,
> cozy storybook mood, wide horizontal composition.

## 角色一致(同一角色 L2:同 seed + 冻结描述)

同一段角色描述块,配同一个 `--seed`,换姿势/场景:

> [SAME BLOCK] A freckled girl, age 8, curly red hair in two buns, green
> overalls over a yellow shirt, round glasses.
> [SCENE] ...standing in a sunflower field, waving.
> `--seed 4471`
