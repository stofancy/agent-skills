# 视频 prompt 范例集(motion-first)

视频 prompt 的核心是**先说运动**:镜头怎么动、主体做什么。骨架和运镜词见
`references/video-prompting.md` 与 `vocabs/camera_moves.yaml`。

## 桌宠 idle 循环(静止镜头 + 微动作,配 loop.py)

> Cute cartoon fox mascot idle animation. The fox blinks slowly, ears twitch
> gently, tail sways softly side to side, subtle breathing bounce. Very gentle
> looping motion. Static fixed camera. Plain background stays clean.

要点:动作要**小而循环友好**(眨眼/呼吸/尾巴摇);`static camera`;背景不变
方便抠图。生成后用 `loop.py` 做无缝循环(mmx 自己不保证首尾接得上)。

## 表情包 emote(夸张、短、循环)

> A round yellow emoji face laughing hysterically, tears streaming, bouncing
> up and down, exaggerated cartoon motion, looping. Static camera, plain
> background.

## 单镜电影感(运镜 + 情绪)

> Slow dolly-in on an elderly fisherman's weathered face at dawn, he looks
> out to sea and squints against the wind, warm golden backlight, misty
> harbor behind, cinematic, shallow depth of field, gentle film grain.

要点:`slow dolly-in` 开头点明运镜;主体动作具体(looks out / squints);
光线和氛围收尾。

## 图生视频(用首帧锁角色 L3)

首帧已是一张角色图,prompt 只描述**动作**,不再描述长相:

> The character gently turns to look over their shoulder and smiles, hair
> moves slightly in a soft breeze. Subtle, slow motion. Static camera.
> `--first-frame output/char.jpg`

## 主体参考跨镜锁脸(L4,S2V-01)

每个镜头同一张 anchor 图,只换动作:

> Shot A: The same short-haired girl in a red scarf walks forward through
> falling snow, slow tracking shot.
> Shot B: The same girl stops and tilts her head up to watch the snow.
> Shot C: The same girl reaches out to catch a snowflake on her palm.
> 全部:`--subject-image output/ref_girl.jpg`

诚实提示:S2V-01 锁脸不错,但服装配色可能在镜间漂移(实测外套颜色变过)。

## 视频易崩的写法(避开)

见 `vocabs/negatives.yaml` 的 `video_fragile`:精确手指动作、完美对称、
过快多主体交错运动、自相矛盾描述(又静止又狂奔)。拆慢、拆分镜。
