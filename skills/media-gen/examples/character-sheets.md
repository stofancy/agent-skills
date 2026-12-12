# 角色设定图 prompt 范例

做多镜/桌宠包/表情包前,先出一张干净的**角色 anchor 图**(正脸、居中、纯背景),
后续所有镜头用它做 `--first-frame` / `--subject-image`。这是角色一致性的地基。

## Anchor 正脸图(用作参考图)

> Character reference sheet, front-facing full-body view, a young detective in
> a tan trench coat, short brown hair, sharp jaw, one small scar over the left
> eyebrow, neutral expression, even flat lighting, plain light-grey background,
> centered, high detail on face.

要点:`front-facing` + `even flat lighting` + `plain background` —— 参考图越干净,
后续锁脸越稳。别用戏剧光/侧脸做 anchor。

## 三视图 turnaround(可选,给要求高的场景)

> Character turnaround sheet, same character in three views: front, 3/4, side
> profile, consistent proportions, T-pose, flat even lighting, plain white
> background, model sheet style.

## 表情表 expression sheet(表情包/桌宠多表情)

> Expression sheet of the same cartoon fox, six poses in a grid: happy, sad,
> angry, surprised, sleepy, laughing, consistent design, flat cel shading,
> plain white background.

注意:网格图适合给人看/挑选;真要单独动画每个表情,还是单张单出更好抠图。

## 冻结描述块(L1/L2 复用)

把角色特征写成一段固定文字,每次生成原样粘贴,只改场景/动作:

> [CHARACTER] A freckled girl, age 8, curly red hair in two buns, round
> glasses, green overalls over a yellow shirt, red sneakers.

配 `--seed` 复现同一版本(L2)。换镜头时保留整段 [CHARACTER],只加新 [SCENE]。
