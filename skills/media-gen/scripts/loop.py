#!/usr/bin/env python3
"""Make a video loop seamlessly by cross-fading its tail back into its head.

Why this exists: mmx has no loop flag. The gap test proved an agent can only
write "looping" into the prompt and hope — the first and last frames don't match,
so the loop visibly jumps. Desktop pets, meme emotes, loading animations all need
a real seamless loop. This is deterministic post-processing; mmx can't do it.

How it works (ffmpeg xfade): take the last `--crossfade` seconds of the clip and
blend them over the first `--crossfade` seconds. The result is `crossfade` seconds
shorter but its end flows perfectly back into its start.

Usage:
  python loop.py in.mp4 --out loop.mp4
  python loop.py in.mp4 --out loop.mp4 --crossfade 0.5

ORDER MATTERS (forward test proved this): ffmpeg's xfade filter does NOT support
an alpha channel. Looping a transparent .webm silently drops its transparency.
So for a pet/emote that needs BOTH loop and transparency, do it in this order:
  1. mmx -> opaque .mp4
  2. loop.py  on the opaque .mp4   (this script)
  3. transparent.py  keys the looped mp4 -> transparent .webm   (LAST)
Never loop after keying.

Notes:
  - --crossfade defaults to 0.5s. Longer = smoother but eats more of the clip.
  - Input should be opaque (mp4). Do transparency AFTER looping, not before.
  - Duration is probed with ffprobe, so it works on any clip length.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _ffmpeg import find_ffmpeg, probe_duration, probe_fps


def make_loop(src: Path, out: Path, crossfade: float) -> None:
    ff = find_ffmpeg()
    dur = probe_duration(src)
    if crossfade >= dur:
        raise SystemExit(f"crossfade {crossfade}s >= clip {dur:.2f}s; pick a smaller --crossfade")

    fps = probe_fps(src)
    offset = dur - crossfade
    has_alpha = src.suffix.lower() in {".webm", ".mov"}

    # Split into [body | tail], xfade the tail over the head of a delayed copy.
    # Standard seamless-loop filter: fade the last `cf` sec into the first `cf` sec.
    # xfade requires constant frame rate; trim drops that metadata, so re-assert
    # fps + a fixed timebase on both branches before xfade.
    vf = (
        f"[0]split[a][b];"
        f"[a]trim=0:{offset},setpts=PTS-STARTPTS,fps={fps},settb=AVTB[main];"
        f"[b]trim={offset},setpts=PTS-STARTPTS,fps={fps},settb=AVTB[tail];"
        f"[main][tail]xfade=transition=fade:duration={crossfade}:offset={offset - crossfade}[v]"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ff, "-y", "-i", str(src), "-filter_complex", vf, "-map", "[v]", "-an"]
    if has_alpha:
        if src.suffix.lower() == ".webm":
            cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p"]
        else:
            cmd += ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
    cmd.append(str(out))
    subprocess.run(cmd, check=True)
    print(f"wrote {out} (seamless, {dur - crossfade:.2f}s)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Make a video loop seamlessly (tail cross-fades into head).")
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--crossfade", type=float, default=0.5, help="seconds, default 0.5")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr)
        return 1
    make_loop(src, Path(args.out), args.crossfade)
    return 0


if __name__ == "__main__":
    sys.exit(main())
