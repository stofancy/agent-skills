"""按环境变量、PATH 和常见安装目录定位 FFmpeg 及 ffprobe。"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

# Known install locations to probe after PATH misses. Add more if needed.
_KNOWN_DIRS = [
    r"C:\ffmpeg\bin",
    "/usr/bin",
    "/usr/local/bin",
    "/opt/homebrew/bin",
]


def _find(name: str, env_var: str) -> str:
    override = os.environ.get(env_var)
    if override and Path(override).exists():
        return override

    found = shutil.which(name)
    if found:
        return found

    exe = name + (".exe" if os.name == "nt" else "")
    for d in _KNOWN_DIRS:
        cand = Path(d) / exe
        if cand.exists():
            return str(cand)

    raise FileNotFoundError(
        f"{name} not found. Install it, put it on PATH, or set {env_var}. "
    )


def find_ffmpeg() -> str:
    return _find("ffmpeg", "MEDIAGEN_FFMPEG")


def find_ffprobe() -> str:
    return _find("ffprobe", "MEDIAGEN_FFPROBE")


def probe_duration(path: str) -> float:
    """Return media duration in seconds (float). Used so we never hardcode 6s."""
    import json
    import subprocess

    out = subprocess.run(
        [find_ffprobe(), "-v", "quiet", "-print_format", "json",
         "-show_format", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(out.stdout)["format"]["duration"])


def probe_fps(path: str) -> float:
    """Return video frame rate as a float. xfade/concat need a constant rate."""
    import json
    import subprocess

    out = subprocess.run(
        [find_ffprobe(), "-v", "quiet", "-print_format", "json",
         "-select_streams", "v:0", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    )
    rate = json.loads(out.stdout)["streams"][0].get("r_frame_rate", "24/1")
    num, _, den = rate.partition("/")
    den = den or "1"
    return float(num) / float(den) if float(den) else 24.0
