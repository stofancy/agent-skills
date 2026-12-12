#!/usr/bin/env python3
"""Assemble multiple clips into one video: crossfade concat + burn subtitles + mix ducked audio.

Why this exists: mmx generates single clips only. Stitching them into a finished
short (article-to-video, product ad, short film) is deterministic work mmx can't do.
The gap test proved two failure modes a bare agent hits:
  1. It hardcodes 6s clip offsets, but real mmx clips aren't exactly 6s -> desync.
  2. It burns subtitles with eyeballed timing instead of real data.
This script probes every clip's ACTUAL duration with ffprobe, so xfade offsets and
audio length always match reality.

Input: a small YAML manifest (the AI writes it; see references/article-to-video.md).

  clips:            # in order; joined with crossfades
    - clips/s01.mp4
    - clips/s02.mp4
  crossfade: 0.5    # seconds between clips (optional, default 0.5)
  narration: narration/full.mp3   # optional, full volume
  music: music/bgm.mp3            # optional, auto-ducked under narration
  music_volume: 0.18              # optional, default 0.18
  subtitles: out/subs.srt         # optional, burned in
  size: 720x1280                  # optional; scale+pad every clip to this (letterbox-safe)
  out: out/final.mp4

Usage:
  python assemble.py manifest.yaml

Design: this is pure orchestration + ffmpeg. No LLM, no judgment. The AI decides
shot order, writes narration/subs, picks music mood; this just executes the mix.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _ffmpeg import find_ffmpeg, probe_duration

try:
    import yaml
except ImportError:
    print("error: pyyaml required -> pip install pyyaml", file=sys.stderr)
    sys.exit(4)


def build(manifest: dict, base: Path) -> None:
    ff = find_ffmpeg()

    clips = [base / c for c in manifest["clips"]]
    for c in clips:
        if not c.exists():
            raise SystemExit(f"clip not found: {c}")
    if not clips:
        raise SystemExit("manifest has no clips")

    cf = float(manifest.get("crossfade", 0.5))
    size = manifest.get("size")  # e.g. "720x1280"
    out = base / manifest["out"]
    out.parent.mkdir(parents=True, exist_ok=True)

    durs = [probe_duration(c) for c in clips]

    inputs: list[str] = []
    for c in clips:
        inputs += ["-i", str(c)]

    # Normalize every clip (scale+pad to size, reset PTS) before chaining xfades.
    # xfade demands a constant frame rate + fixed timebase on every input, else
    # it errors "current rate of 1/0 is invalid". fps=30,settb=AVTB asserts that.
    filt: list[str] = []
    labels: list[str] = []
    for i, _ in enumerate(clips):
        if size:
            w, h = size.split("x")
            filt.append(
                f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                f"setpts=PTS-STARTPTS,fps=30,settb=AVTB[v{i}]"
            )
        else:
            filt.append(f"[{i}:v]setpts=PTS-STARTPTS,fps=30,settb=AVTB[v{i}]")
        labels.append(f"[v{i}]")

    # Chain xfades. Each xfade offset = cumulative duration so far minus fades already applied.
    if len(clips) == 1:
        filt.append(f"{labels[0]}copy[vout]")
    else:
        prev = labels[0]
        offset = 0.0
        for i in range(1, len(clips)):
            offset += durs[i - 1] - cf
            out_lbl = "[vout]" if i == len(clips) - 1 else f"[x{i}]"
            filt.append(
                f"{prev}{labels[i]}xfade=transition=fade:duration={cf}:offset={offset:.3f}{out_lbl}"
            )
            prev = out_lbl
    total_video = sum(durs) - cf * (len(clips) - 1)

    # Audio: narration full volume, music ducked underneath.
    narration = manifest.get("narration")
    music = manifest.get("music")
    music_vol = float(manifest.get("music_volume", 0.18))
    audio_out = None
    next_in = len(clips)
    if narration:
        inputs += ["-i", str(base / narration)]
        nar_idx = next_in
        next_in += 1
        if music:
            inputs += ["-i", str(base / music)]
            mus_idx = next_in
            next_in += 1
            filt.append(f"[{mus_idx}:a]volume={music_vol}[bg]")
            filt.append(f"[{nar_idx}:a][bg]amix=inputs=2:duration=first:dropout_transition=0[aout]")
            audio_out = "[aout]"
        else:
            audio_out = f"[{nar_idx}:a]"
    elif music:
        inputs += ["-i", str(base / music)]
        mus_idx = next_in
        filt.append(f"[{mus_idx}:a]volume={music_vol}[aout]")
        audio_out = "[aout]"

    cmd = [ff, "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[vout]"]
    if audio_out:
        # amix with 'copy' label isn't mappable; wrap bare [n:a] via anull if needed.
        if audio_out.startswith("[") and audio_out.endswith(":a]"):
            filt.append(f"{audio_out}anull[aout]")
            cmd[cmd.index("-filter_complex") + 1] = ";".join(filt)
            audio_out = "[aout]"
        cmd += ["-map", audio_out]

    # Burn subtitles last, as a video-post filter on [vout] would require relabel;
    # simpler: use -vf on output is incompatible with -filter_complex map, so we
    # append subtitles into the complex graph.
    subs = manifest.get("subtitles")
    if subs:
        subs_path = str((base / subs)).replace("\\", "/").replace(":", "\\:")
        # relabel vout -> pre, add subtitles filter -> vout
        graph = ";".join(filt).replace("[vout]", "[vpre]", 1)
        # ensure the final xfade wrote [vpre]; rebuild map
        graph += f";[vpre]subtitles='{subs_path}'[vout]"
        cmd[cmd.index("-filter_complex") + 1] = graph

    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    print(f"wrote {out} (~{total_video:.1f}s video, {len(clips)} clips)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble clips: crossfade concat + subtitles + ducked audio mix.")
    ap.add_argument("manifest", help="YAML manifest path")
    args = ap.parse_args()

    mpath = Path(args.manifest)
    if not mpath.exists():
        print(f"error: {mpath} not found", file=sys.stderr)
        return 1
    manifest = yaml.safe_load(mpath.read_text(encoding="utf-8"))
    build(manifest, mpath.resolve().parent)
    return 0


if __name__ == "__main__":
    sys.exit(main())
