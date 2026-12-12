"""只汇总指定 Codex 会话的计数事件，默认选当前会话最近完成的一轮。"""
import argparse
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--log", type=Path, help="明确指定一个本地 rollout 文件")
parser.add_argument("--turn", help="task_started 事件中的 turn_id")
parser.add_argument("--list", action="store_true", help="只列本轮会话的完成时间和标识")
args = parser.parse_args()
log = args.log
if not log:
    if not os.environ.get("CODEX_THREAD_ID"):
        parser.error("缺少 CODEX_THREAD_ID，请指定 --log")
    thread = uuid.UUID(os.environ["CODEX_THREAD_ID"])
    root = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"sessions"
    files = list(root.glob(f"*/*/*/rollout-*-{thread}.jsonl"))
    if len(files) != 1:
        parser.error("当前会话日志无法唯一定位，请指定 --log")
    log = files[0]

last, active, result = {}, None, None
with log.open("rb") as f:
    for line in f:
        if not any(s in line for s in (b'"task_started"', b'"task_complete"', b'"token_count"')):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            if not line.endswith(b"\n"):
                break
            raise
        if event.get("type") != "event_msg":
            continue
        p = event["payload"]
        kind = p.get("type")
        if kind == "task_started":
            active = p.get("turn_id")
            start = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
            base, calls, reset = last, 0, False
        elif kind == "token_count":
            now = (p.get("info") or {}).get("total_token_usage")
            if not now or now == last:
                continue
            if active:
                calls += 1
                reset |= now["total_tokens"] < last.get("total_tokens", 0)
            last = now
        elif kind == "task_complete" and active and p.get("turn_id") == active:
            end = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
            if args.list:
                print(end.astimezone().isoformat(timespec="seconds"), active)
            elif args.turn in (None, active):
                result = (active, (end-start).total_seconds(), calls, reset,
                          {k: v-base.get(k, 0) for k, v in last.items() if isinstance(v, int)})
                if args.turn:
                    break
            active = None
if args.list:
    raise SystemExit()
if not result:
    parser.error("没有匹配的已完成任务")
turn, seconds, calls, reset, u = result
if reset or not calls or not u.get("input_tokens") or "cached_input_tokens" not in u:
    raise SystemExit("累计计数重置或记录不全，无法准确统计")
hit = u["cached_input_tokens"]
incoming = u["input_tokens"]
print(f"{turn} | {seconds:.1f}s | 计数更新 {calls} 次")
print(f"Token {u['total_tokens']/1e6:.4f} M | 输入缓存命中 {hit/incoming:.2%} | "
      f"未缓存输入 {(incoming-hit)/1e6:.4f} M | 输出 {u['output_tokens']/1e6:.4f} M")
if "reasoning_output_tokens" in u:
    print(f"输出中推理 {u['reasoning_output_tokens']/1e6:.4f} M")
