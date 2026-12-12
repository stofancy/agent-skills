#!/usr/bin/env python3
"""Turn a solid-background image/video into one with a transparent (alpha) background.

Why this exists: mmx outputs JPG/MP4 only — no alpha channel at all. The gap test
proved a "desktop pet" comes out as a fox in a white box. This is the #1 missing
capability for pets / stickers / meme emotes. mmx cannot do it; this script can.

What it does (deterministic, no LLM):
  - IMAGE (jpg/png -> png): key out a near-solid background color, write RGBA PNG.
  - VIDEO (mp4 -> webm/mov): same keying via ffmpeg colorkey, write VP9+alpha webm
    (or prores4444 mov with --mov) so the transparency survives.

The background color is auto-detected from the image corners unless you pass
--color. Generation prompts should ask for a "plain solid background" (a flat
green #00b140 or white) so keying is clean — see references, this pairs with it.

Usage:
  python transparent.py in.jpg --out out.png
  python transparent.py in.jpg --out out.png --color 00b140 --tolerance 0.12
  python transparent.py in.mp4 --out out.webm
  python transparent.py in.mp4 --out out.mov --mov          # prores4444 alpha

Notes:
  - --tolerance 0..1 (default 0.10). Raise if edges keep background fringe;
    lower if parts of the subject disappear.
  - Image keying uses Pillow (pip install pillow) if available; falls back to
    ffmpeg if Pillow is missing.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from _ffmpeg import find_ffmpeg

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".avi"}


def _auto_color_pillow(img) -> tuple[int, int, int]:
    """Sample the four corners, return the most common corner color."""
    from collections import Counter

    w, h = img.size
    pts = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    colors = [img.getpixel(p)[:3] for p in pts]
    return Counter(colors).most_common(1)[0][0]


def key_image(src: Path, out: Path, color: str | None, tol: float) -> None:
    try:
        from PIL import Image
    except ImportError:
        # Fallback: let ffmpeg handle the still image.
        key_video(src, out if out.suffix == ".png" else out.with_suffix(".png"),
                  color, tol, mov=False, single_frame=True)
        return

    img = Image.open(src).convert("RGBA")
    if color:
        target = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    else:
        target = _auto_color_pillow(img)

    thresh = tol * 441.673  # max RGB euclidean distance = sqrt(3*255^2)
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            dist = ((r - target[0]) ** 2 + (g - target[1]) ** 2 + (b - target[2]) ** 2) ** 0.5
            if dist <= thresh:
                px[x, y] = (r, g, b, 0)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    print(f"wrote {out} (keyed color #{target[0]:02x}{target[1]:02x}{target[2]:02x})")


def _auto_color_ffmpeg(src: Path) -> str:
    """Sample the top-left corner pixel via ffmpeg, return hex like 'c9de73'.

    Used when Pillow is missing. The forward test proved the hardcoded green
    default keys nothing when the real background is some other near-solid color
    (mmx / gpt-image produce olive, off-white, etc.). Read the actual pixel.
    """
    ff = find_ffmpeg()
    # Extract the full first frame as raw RGB to a temp file, then read the
    # top-left pixel (first 3 bytes). Notes from debugging this on Windows:
    #   - piping rawvideo to stdout fails (-22)
    #   - a `crop=1:1` filter before rawvideo also fails (-22)
    #   - a full-frame rawvideo dump works, so do that and slice byte 0..3.
    import tempfile

    tmp = Path(tempfile.gettempdir()) / f"_mgkey_{os.getpid()}.raw"
    try:
        subprocess.run(
            [ff, "-y", "-i", str(src), "-frames:v", "1",
             "-f", "rawvideo", "-pix_fmt", "rgb24", str(tmp)],
            capture_output=True, check=True,
        )
        raw = tmp.read_bytes()[:3]
    finally:
        tmp.unlink(missing_ok=True)
    if len(raw) < 3:
        return "00b140"  # fall back to green screen if the read failed
    return f"{raw[0]:02x}{raw[1]:02x}{raw[2]:02x}"


def key_video(src: Path, out: Path, color: str | None, tol: float,
              mov: bool, single_frame: bool = False) -> None:
    color = color or _auto_color_ffmpeg(src)  # detect real bg color, don't assume green
    ff = find_ffmpeg()
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = f"colorkey=0x{color}:{tol}:0.1,format=rgba"
    cmd = [ff, "-y", "-i", str(src), "-vf", vf]
    if single_frame:
        cmd += ["-frames:v", "1", "-update", "1", str(out)]
    elif mov or out.suffix == ".mov":
        cmd += ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(out)]
    else:
        cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", str(out)]
    subprocess.run(cmd, check=True)
    print(f"wrote {out}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Solid background -> transparent (alpha).")
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--color", help="hex bg color like 00b140 or ffffff (image auto-detects if omitted)")
    ap.add_argument("--tolerance", type=float, default=0.10, help="0..1, default 0.10")
    ap.add_argument("--mov", action="store_true", help="video: prores4444 .mov instead of vp9 .webm")
    args = ap.parse_args()

    src = Path(args.input)
    out = Path(args.out)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr)
        return 1

    ext = src.suffix.lower()
    if ext in IMAGE_EXT:
        key_image(src, out, args.color, args.tolerance)
    elif ext in VIDEO_EXT:
        key_video(src, out, args.color, args.tolerance, args.mov)
    else:
        print(f"error: unsupported input type {ext}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
