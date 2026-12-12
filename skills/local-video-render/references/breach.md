# 复用鲸跃工程

这个 16 秒示例完整包含程序化几何、动画、天空、海面、水滴、水雾和立体声源代码。采用多尺度波浪、局部水层和弹道粒子近似破水。大浪、遮挡和近景水滴需按新镜头重调。示例依赖 OpenGL 4.3，Python 3.12 上使用 ModernGL 5.13、NumPy 2.5、SciPy 1.18 和 Pillow 13 验证过。

先按 [运行方式](run.md) 准备变量和依赖。在新目录复制一份，避免把场景缓存和改动写入技能目录。缓存文件 `sky.raw` 和 `spray.bin` 根据相关源码修改时间重建。

```powershell
Copy-Item -LiteralPath "$skill/assets/breach" -Destination work/breach -Recurse
$scene = 'work/breach/scene.py'
python "$video" preview "$scene" work/whale.jpg --size 960x432 --at 0 2.2 4.8 7.5 10.7 15.94
```

需要检查整段节奏时可先生成 8 fps 的低清样片。最终版以 30 fps 输出，破水与落水段提高时间采样。示例声音单独生成，可按需要省略。

```powershell
python "$video" render "$scene" work/draft.mp4 --size 600x270 --fps 8 --frames 128
python work/breach/sound.py work/sea.wav
python "$video" render "$scene" outputs/breach.mp4 --size 3840x1728 --fps 30 --frames 480 --samples 5 --boost 4.18:5.67:7 --boost 9.58:11.84:7 --crf 16.5 --audio work/sea.wav
python "$video" check outputs/breach.mp4 --size 3840x1728 --fps 30 --frames 480 --audio --sheet work/check.jpg --at 0 2.2 4.45 5.3 7.5 9.6 10.12 10.8 15.94
```

## 按改动定位文件

| 目标 | 文件和入口 |
|---|---|
| 变速、轨迹、躯干弯曲、胸鳍姿态 | `whale.py` 的 `clock`、`origin`、`pose`、`frames`、`local` |
| 相机、投影、曝光时间与帧内采样 | `scene.py` 的 `camera`、`Scene.frame` 和 `base.glsl` |
| 表皮、喉褶、口线、逆光 | `animal.glsl`、`skin.glsl`、`post.glsl` |
| 光源、云层和波浪频谱 | `base.glsl`、`cloud.glsl`、`ocean.py` |
| 海面、倒影、白沫和余浪 | `waves.glsl`、`water.glsl`、`wake.glsl` |
| 水流成束、离体位置及飞沫 | `jets.py`、`spray.py`、`foamvert.glsl`、`foamfrag.glsl` |
| 接触处水层的抬升与破碎 | `splash.glsl`、`splashfrag.glsl` |
| 破水、撞击和收尾声音 | `sound.py`，按成片秒数对齐 |

改变主体路径或速度时，同步核对水层中心、喷射起点和声音。仅改画幅时，先检查近侧胸鳍、尾部和地平线。仅改声音时复用已渲染的视频流。
