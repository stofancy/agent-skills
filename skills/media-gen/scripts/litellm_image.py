#!/usr/bin/env python3
"""通过兼容 OpenAI 的 LiteLLM 网关请求图片并保存结果。网关模型名由 --model 指定。"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.request
from pathlib import Path


def _load_key() -> str:
    key = os.environ.get("LITELLM_API_KEY") or os.environ.get("LITELLM_MASTER_KEY")
    if not key:
        raise SystemExit(
            "error: set LITELLM_API_KEY (or LITELLM_MASTER_KEY) to your gateway key."
        )
    return key


def _post(url: str, payload: dict, key: str, timeout: int) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate(model: str, prompt: str, out: Path, size: str | None, timeout: int,
             seed: int | None = None) -> None:
    base = os.environ.get("LITELLM_BASE_URL", "http://localhost:4000").rstrip("/")
    key = _load_key()
    payload: dict = {"model": model, "prompt": prompt, "n": 1}
    if size:
        payload["size"] = size
    if seed is not None:
        payload["seed"] = seed

    body = _post(f"{base}/v1/images/generations", payload, key, timeout)
    if not body.get("data"):
        raise SystemExit(f"error: no image in response: {json.dumps(body)[:400]}")

    item = body["data"][0]
    out.parent.mkdir(parents=True, exist_ok=True)

    if item.get("b64_json"):
        out.write_bytes(base64.b64decode(item["b64_json"]))
    elif item.get("url"):
        with urllib.request.urlopen(item["url"], timeout=timeout) as r:
            out.write_bytes(r.read())
    else:
        raise SystemExit(f"error: response had neither b64_json nor url: {json.dumps(item)[:400]}")

    print(f"wrote {out} (model={model})")


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate an image via local LiteLLM gateway.")
    ap.add_argument("--model", required=True,
                    help="网关配置的图片模型名")
    ap.add_argument("--prompt", required=True,
                    help="for transparency, include 'transparent background, cutout PNG'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", help="e.g. 1024x1024, 1024x1536 (optional)")
    ap.add_argument("--seed", type=int,
                    help="fixed seed for reproducible/consistent multi-image sets (L2)")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    generate(args.model, args.prompt, Path(args.out), args.size, args.timeout, args.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
