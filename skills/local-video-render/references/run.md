# 运行方式

以下为 Windows PowerShell 示例。在当前任务目录执行，所有临时文件放在 `work`。按实际环境设置路径。先复用已有兼容的 Python 环境。

```powershell
$homeOfCodex = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skill = Join-Path $homeOfCodex 'skills/local-video-render'
$video = Join-Path $skill 'scripts/video.py'
New-Item -ItemType Directory -Force -Path work,outputs | Out-Null
python "$video" --help
```

预览和验片用 Pillow。编码优先用 PATH 里的 FFmpeg，找不到时用 imageio-ffmpeg 自带的二进制。鲸跃示例另需 ModernGL、NumPy 和 SciPy。只在缺少依赖且允许下载时安装所需项。工作目录已有依赖时，只设置当前终端的 PYTHONPATH。

```powershell
python -m pip install --target work/deps --only-binary=:all: pillow imageio-ffmpeg moderngl numpy scipy
$env:PYTHONPATH = (Resolve-Path work/deps).Path
```

## 编写和渲染场景

只加载自己编写或已确认可信的 Python 场景文件。脚本会执行其中的代码。场景在构造器 `Scene(width, height)` 中一次性建模、分配缓冲并加载资源。`frame(t, dt, samples)` 返回紧密排列、从上到下、长度为 `width * height * 3` 的 RGB24 字节串。OpenGL 读回行的顺序需要翻转一次。

- `t` 是成片帧中心的秒数，`dt` 是帧间隔，`samples` 是该帧的时间采样预算。场景负责实现采样和合成，脚本只分配预算。若相机和材质以秒为单位，同一场景可换帧率试片。
- 随机种子和模型参数应支持按时间重复取帧。递推模拟先烘焙，或顺序推进到目标时间。预览会跳帧访问。
- `--at` 选择包含该秒数的帧。预览与验片均可用，时间点小于片长。预览拼图会缩小单帧。查细节时直接用场景的 `frame` 取原尺寸，或从成片截取原图。
- `--boost 起秒:止秒:样本数` 可重复，按帧中心时间匹配左闭右开区间。只给运动快、亮点密集、轮廓易闪的段落追加采样。
- `render` 目标文件需为新路径，编码失败不会替换已有成片。音轨从第零秒开始，长于画面的部分会截掉。音效有时长要求时单独核对尾部。无声片省略 `--audio`。

以下 6 秒示例假设已写好 `work/scene.py`。镜头规格和时间点按实际项目替换。

```powershell
python "$video" preview work/scene.py work/preview.jpg --size 960x540 --at 0 1.3 2.7 3 4.2 5.95
python "$video" render work/scene.py outputs/clip.mp4 --size 1920x1080 --fps 30 --frames 180 --samples 3 --boost 2.4:3.3:5
python "$video" check outputs/clip.mp4 --size 1920x1080 --fps 30 --frames 180 --sheet work/check.jpg --at 0 1.3 2.7 3 4.2 5.95
```

`check` 面向恒定帧率交付，按首条视频流计帧。读取完整视频并缩小逐帧比较，内存只保留相邻帧和选中的画面。视频尺寸、帧数、帧率和音轨要求不符时返回非零状态。可变帧率素材应另按时间戳检查。音量数据只用于判断音轨是否有信号或接近削波。

## 用量记录

`render` 记录场景初始化到编码完成的墙钟耗时及采样预算。工作目录和交付目录分别按文件大小求和，生成多个版本时区分主片和总量。硬件使用以运行日志为准。

仅在用户需要用量时读对应会话的计数事件。先按时间定位制作视频的任务，避免把后续追问算进去。

```powershell
python "$skill/scripts/turn_cost.py" --list
python "$skill/scripts/turn_cost.py" --turn <turn_id>
```

把 `<turn_id>` 换成列表中对应标识。默认只在当前会话中找已结束的任务，不指定标识时取最近完成的一轮。也可用 `--log` 明确指定相应的本地 rollout 文件。当前任务尚未写入完成事件时，不能把上一轮统计当成本轮总额。

按任务首尾累计量之差计算。总量包括命中缓存的输入，推理属于输出。用 1 M = 1,000,000 tokens。未记录的费用、电量和显存峰值留空或注明未知。用户要简报时，在半屏内列时间、Token、缓存命中率、渲染量、文件大小和实际可知的费用。
