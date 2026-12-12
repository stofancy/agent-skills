"""本地预览、编码与成片检查。按需导入各场景使用的依赖。"""
from pathlib import Path
import argparse
import importlib.util
import math
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

sys.dont_write_bytecode = True


def encoder():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    from imageio_ffmpeg import get_ffmpeg_exe
    return get_ffmpeg_exe()


def dimensions(s):
    w, h = map(int, s.lower().split("x"))
    if min(w, h) <= 0 or w % 2 or h % 2:
        raise ValueError("宽高须为正偶数")
    return w, h


def open_scene(src, size):
    src = src.resolve()
    sys.path.insert(0, str(src.parent))
    spec = importlib.util.spec_from_file_location("video_scene", src)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.Scene(*size)


def get_pixels(scene, t, fps, samples, size):
    pixels = scene.frame(t, 1 / fps, samples)
    if len(pixels) != size[0] * size[1] * 3:
        raise ValueError("frame() 返回数据与 RGB24 尺寸不符")
    return pixels


def sheet(items, dest):
    from PIL import Image, ImageDraw
    if not items:
        raise ValueError("没有可用的抽帧")
    cols = min(len(items), 3)
    w, h = items[0][1].size
    page = Image.new("RGB", (cols*w, math.ceil(len(items)/cols)*h))
    for i, (sec, picture) in enumerate(items):
        ImageDraw.Draw(picture).text((6, 5), f"{sec:.3f}s", fill="white",
                                     stroke_width=2, stroke_fill="black")
        page.paste(picture, (i % cols * w, i // cols * h))
    page.save(dest, quality=93)
    print(dest)


def preview(a):
    from PIL import Image
    scene = open_scene(a.scene, a.size)
    items = []
    for sec in a.at:
        frame = int(sec * a.fps)
        t = (frame + .5) / a.fps
        im = Image.frombytes("RGB", a.size, get_pixels(scene, t, a.fps, a.samples, a.size))
        im.thumbnail((512, 384), Image.Resampling.LANCZOS)
        items.append((frame / a.fps, im))
    sheet(items, a.out)


def render(a):
    bands = []
    for band in a.boost:
        lo, hi, count = band.split(":")
        if float(lo) >= float(hi) or int(count) < 1:
            raise ValueError(band)
        bands.append((float(lo), float(hi), int(count)))
    w, h = a.size
    cmd = [encoder(), "-nostdin", "-v", "error", "-n", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(a.fps), "-i", "pipe:0"]
    if a.audio:
        cmd += ["-i", str(a.audio), "-map", "0:v:0", "-map", "1:a:0",
                "-c:a", "aac", "-b:a", "256k", "-t", str(a.frames/a.fps)]
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v", "libx264", "-crf", str(a.crf), "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart"]
    start = time.perf_counter()
    scene = open_scene(a.scene, a.size)
    count = 0
    with tempfile.TemporaryDirectory(dir=a.out.parent) as root:
        tmp = Path(root) / "clip.mp4"
        with sp.Popen(cmd + [str(tmp)], stdin=sp.PIPE) as proc:
            for i in range(a.frames):
                t = (i + .5) / a.fps
                k = max([a.samples] + [n for lo, hi, n in bands if lo <= t < hi])
                proc.stdin.write(get_pixels(scene, t, a.fps, k, a.size))
                count += k
                if (i+1) % max(30, round(a.fps*3)) == 0:
                    print(f"{i+1}/{a.frames}", flush=True)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError(f"FFmpeg 编码失败 {proc.returncode}")
        tmp.rename(a.out)
    print(f"{a.frames} frames | {count} samples | {time.perf_counter()-start:.2f}s | "
          f"{a.out.stat().st_size/1e6:.2f} MB | {a.out}")


def check(a):
    from PIL import Image, ImageChops, ImageStat
    cmd = [encoder(), "-nostdin", "-hide_banner", "-nostats", "-xerror", "-i", str(a.video)]
    info = sp.run(cmd + ["-map", "0:v:0", "-frames:v", "0", "-f", "null", "-"],
                  capture_output=True, check=True).stderr.decode("utf-8", "replace").split("Output #")[0]
    video = next(line for line in info.splitlines() if "Video:" in line)
    audio = next((line for line in info.splitlines() if "Audio:" in line), None)
    size = tuple(map(int, re.search(r"\b([1-9]\d*)x([1-9]\d*)\b", video).groups()))
    fps = float(re.search(r"([\d.]+) fps", video)[1])
    # 一次解码，内存仅保留相邻两帧和选中的缩略图。
    scale = min(480 / size[0], 360 / size[1], 1.)
    w, h = [max(2, round(x*scale/2)*2) for x in size]
    args = cmd + ["-map", "0:v:0", "-vf", f"scale={w}:{h}:flags=area",
                  "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    if audio:
        args += ["-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-"]
    picks = {int(t * fps) for t in a.at}
    images, static, black = [], [], []
    prev, peak, i = None, (-1., 0), 0
    with tempfile.TemporaryFile() as log:
        with sp.Popen(args, stdout=sp.PIPE, stderr=log) as proc:
            while data := proc.stdout.read(w*h*3):
                im = Image.frombytes("RGB", (w, h), data)
                if i in picks:
                    images.append((i/fps, im))
                luma = im.convert("L")
                if luma.getextrema()[1] <= 8:
                    black.append(i)
                if prev is not None:
                    diff = ImageStat.Stat(ImageChops.difference(luma, prev)).mean[0]
                    if diff < .06:
                        static.append(i)
                    peak = max(peak, (diff, i))
                prev = luma
                i += 1
            code = proc.wait()
        log.seek(0)
        logs = log.read().decode("utf-8", "replace")
    if code or not i:
        raise RuntimeError(logs[-1000:])
    print(f"{size[0]}x{size[1]} | {fps} fps | {i} frames | {i/fps:.3f}s | "
          f"{a.video.stat().st_size/1e6:.2f} MB")
    print(f"近黑帧 {len(black)} {black[:4]}  近静止帧 {len(static)} {static[:4]}  "
          f"最大亮度变化在第 {peak[1]} 帧（从 0 计）")
    print(audio.strip() if audio else "无音轨")
    for line in logs.splitlines():
        if "mean_volume:" in line or "max_volume:" in line:
            print(line.split("]")[-1].strip())
    if a.sheet:
        sheet(images, a.sheet)
    if (a.size and size != a.size) or (a.frames and i != a.frames) or (
            a.fps and abs(fps - a.fps) > .005) or (a.audio and not audio):
        raise ValueError("实际视频规格与要求不一致")
    if picks and max(picks) >= i:
        raise ValueError("抽帧时间超出片长")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    for name in ("preview", "render", "check"):
        p = modes.add_parser(name)
        if name == "check":
            p.add_argument("video", type=Path)
            p.add_argument("--frames", type=int)
            p.add_argument("--audio", action="store_true", help="要求存在音轨")
            p.add_argument("--sheet", type=Path)
        else:
            p.add_argument("scene", type=Path)
            p.add_argument("out", type=Path)
            p.add_argument("--samples", type=int, default=1)
        p.add_argument("--fps", type=float, default=None if name == "check" else 30)
        p.add_argument("--size", type=dimensions, required=name != "check")
        if name == "render":
            p.add_argument("--frames", type=int, required=True)
            p.add_argument("--audio", type=Path)
            p.add_argument("--boost", action="append", default=[], metavar="START:END:SAMPLES")
            p.add_argument("--crf", type=float, default=17)
        else:
            p.add_argument("--at", nargs="+", type=float, default=[], required=name == "preview")
    a = parser.parse_args()
    for k in ("samples", "fps", "frames"):
        if getattr(a, k, None) is not None and getattr(a, k) <= 0:
            parser.error(f"{k} 必须为正")
    if any(t < 0 for t in getattr(a, "at", [])):
        parser.error("时间须为非负秒数")
    if a.action == "check" and bool(a.sheet) != bool(a.at):
        parser.error("--sheet 与 --at 须一起使用")
    if a.action == "render" and a.out.exists():
        parser.error(f"目标已存在，请换名 {a.out}")
    {"preview": preview, "render": render, "check": check}[a.action](a)


if __name__ == "__main__":
    main()
