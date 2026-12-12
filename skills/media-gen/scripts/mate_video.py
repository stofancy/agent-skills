#!/usr/bin/env python3
"""Turn an opaque video into a TRANSPARENT looping animation via AI matting.

Why this exists: NO video generation model (mmx/Hailuo, Kling, Seedance, Wan,
Hunyuan, CogVideoX, Runway, Sora, Veo...) outputs an alpha channel — they all
render opaque MP4/H.264. And chroma-key (transparent.py) breaks whenever the
subject shares colors with the background. For a real transparent desktop pet /
animated sticker the industry does per-frame AI matting instead.

Pipeline (deterministic, no LLM): video -> frames -> rembg per-frame alpha ->
optional alpha-safe seamless loop -> VP9+alpha WebM and/or animated WebP.

isnet-anime is purpose-trained for cartoon/anime subjects (clean edges on ears,
tail tips, sticker outlines). Matting needs no green screen and no color guess.

Deps: rembg, onnxruntime, pillow, numpy  ->  pip install "rembg[cpu]"
First run downloads the ~176MB isnet-anime model into the rembg cache.

Usage:
  python mate_video.py in.mp4 --out out.webm
  python mate_video.py in.mp4 --out out.webm --loop 0.4      # seamless loop
  python mate_video.py in.mp4 --out out.webm --webp out.webp # also animated WebP
  python mate_video.py in.mp4 --out out.webm --model u2net   # non-cartoon subject

Notes:
  - --loop SEC alpha-blends the tail SEC into the head SEC on RGBA frames with
    numpy (alpha-safe; ffmpeg xfade CANNOT handle alpha, which is why loop.py is
    for opaque video only). Output is SEC shorter but end flows into start.
  - WebM is VP9 yuva420p (true alpha). WebP is animated 8-bit alpha, smaller.
  - --model defaults to isnet-anime. Use u2net / birefnet-general for realistic
    or non-cartoon subjects.

GOTCHA when verifying the WebM: ffprobe reports the VP9 alpha stream as
'yuv420p' (misleading) and a plain 'ffmpeg -i out.webm ...' DROPS the alpha.
To decode the alpha you MUST put the decoder before the input:
  ffmpeg -c:v libvpx-vp9 -i out.webm ...
The alpha IS there -- this only bit the verification step, not the file. WebP
has no such quirk. Players / browsers / pet shells read the WebM alpha fine.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _ffmpeg import find_ffmpeg, probe_fps


def _extract_frames(ff: str, src: Path, frames_dir: Path) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ff, "-y", "-i", str(src), str(frames_dir / "f_%05d.png")],
        capture_output=True, check=True,
    )


def _mat_frames(frames: list[Path], model: str) -> None:
    """In-place: replace each opaque frame PNG with its RGBA matted version."""
    from rembg import new_session, remove
    from PIL import Image

    session = new_session(model)
    for i, fp in enumerate(frames):
        img = Image.open(fp).convert("RGBA")
        cut = remove(img, session=session)  # RGBA with real alpha
        cut.save(fp, "PNG")
        if (i + 1) % 10 == 0 or i + 1 == len(frames):
            print(f"  matted {i + 1}/{len(frames)} frames", file=sys.stderr)


def _seamless_loop(frames: list[Path], n: int) -> list[Path]:
    """Alpha-safe seamless loop: blend the tail n frames into the head n frames.

    Output keeps frames[0 .. T-n-1]; for output index j < n the head frame fades
    IN while the wrapped tail frame (frames[T-n+j]) fades OUT, so the last output
    frame flows straight into the first. Done on RGBA (incl. alpha) with numpy —
    xfade would drop transparency.
    """
    import numpy as np
    from PIL import Image

    T = len(frames)
    if n <= 0 or n >= T:
        return frames
    L = T - n

    heads = [np.asarray(Image.open(frames[j]).convert("RGBA"), dtype=np.float64) for j in range(n)]
    tails = [np.asarray(Image.open(frames[L + j]).convert("RGBA"), dtype=np.float64) for j in range(n)]

    for j in range(n):
        w = (j + 1) / (n + 1)  # head weight ramps 0->1, avoids full extremes
        blended = heads[j] * w + tails[j] * (1.0 - w)
        arr = np.clip(blended, 0, 255).astype("uint8")
        Image.fromarray(arr, "RGBA").save(frames[j], "PNG")

    return frames[:L]


def _encode_webm(ff: str, frames_dir: Path, count: int, fps: float, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ff, "-y", "-framerate", f"{fps}", "-i", str(frames_dir / "f_%05d.png"),
         "-frames:v", str(count),
         "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-an", str(out)],
        capture_output=True, check=True,
    )
    print(f"wrote {out} (VP9+alpha, {count} frames @ {fps:.3f}fps)")


def _encode_webp(ff: str, frames_dir: Path, count: int, fps: float, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ff, "-y", "-framerate", f"{fps}", "-i", str(frames_dir / "f_%05d.png"),
         "-frames:v", str(count),
         "-c:v", "libwebp", "-pix_fmt", "yuva420p", "-lossless", "0", "-q:v", "80",
         "-loop", "0", "-an", str(out)],
        capture_output=True, check=True,
    )
    print(f"wrote {out} (animated WebP, 8-bit alpha)")


def mate(src: Path, out: Path | None, webp: Path | None, loop: float, model: str) -> None:
    ff = find_ffmpeg()
    fps = probe_fps(src)
    work = Path(tempfile.mkdtemp(prefix="matte_"))
    frames_dir = work / "frames"
    try:
        _extract_frames(ff, src, frames_dir)
        frames = sorted(frames_dir.glob("f_*.png"))
        if not frames:
            raise SystemExit("no frames extracted; is the input a valid video?")

        _mat_frames(frames, model)

        if loop > 0:
            n = round(loop * fps)
            frames = _seamless_loop(frames, n)
            # renumber the surviving frames so the image2 muxer sees a gapless run
            for idx, fp in enumerate(frames, start=1):
                target = frames_dir / f"f_{idx:05d}.png"
                if fp != target:
                    fp.replace(target)

        count = len(frames)
        if out:
            _encode_webm(ff, frames_dir, count, fps, out)
        if webp:
            _encode_webp(ff, frames_dir, count, fps, webp)
        if not out and not webp:
            raise SystemExit("nothing to write: pass --out (webm) and/or --webp")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Opaque video -> transparent looping animation (AI matting).")
    ap.add_argument("input")
    ap.add_argument("--out", help="VP9+alpha WebM output path")
    ap.add_argument("--webp", help="also write an animated WebP here")
    ap.add_argument("--loop", type=float, default=0.0, help="seamless-loop crossfade seconds (0 = off)")
    ap.add_argument("--model", default="isnet-anime",
                    help="rembg model: isnet-anime (cartoon, default) | u2net | birefnet-general")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr)
        return 1
    mate(src, Path(args.out) if args.out else None,
         Path(args.webp) if args.webp else None, args.loop, args.model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
