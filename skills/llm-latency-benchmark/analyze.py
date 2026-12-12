#!/usr/bin/env python3
"""
Benchmark 结果分析脚本
生成模型性能对比报告

用法:
    python analyze.py                                  # 分析最新结果
    python analyze.py results/2026-03-20_110000       # 分析指定目录
    python analyze.py results/dir1 results/dir2 -s    # 对比多个目录
    python analyze.py -o report.md                     # 输出到指定文件
"""

import argparse
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

from config_loader import (
    load_results,
    find_latest_results,
    filter_abnormal
)


# ============================================================================
# 数据分析函数
# ============================================================================

def calculate_stats(values: List[float]) -> Dict:
    """计算完整统计指标"""
    if not values:
        return {
            "mean": 0, "std": 0, "cv": 0, "min": 0, "max": 0,
            "p50": 0, "p95": 0, "p99": 0, "count": 0
        }

    sorted_values = sorted(values)
    n = len(sorted_values)

    def percentile(p: float) -> float:
        idx = int(n * p)
        if idx >= n:
            idx = n - 1
        return sorted_values[idx]

    mean_val = statistics.mean(values)
    std_val = statistics.stdev(values) if len(values) > 1 else 0
    cv = (std_val / mean_val * 100) if mean_val > 0 else 0

    return {
        "mean": round(mean_val, 2),
        "std": round(std_val, 2),
        "cv": round(cv, 1),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "p50": round(percentile(0.50), 2),
        "p95": round(percentile(0.95), 2),
        "p99": round(percentile(0.99), 2),
        "count": len(values)
    }


def analyze_by_model(results: List[Dict]) -> Tuple[Dict, int]:
    """
    按模型分组分析

    Returns:
        (model_stats, abnormal_count)
    """
    normal_results, abnormal_count = filter_abnormal(results)

    model_data = defaultdict(lambda: {
        "ttft_ms": [],
        "user_tps": [],
        "tpot_ms": [],
        "e2e_latency_ms": [],
        "output_tokens": []
    })

    for r in normal_results:
        model_name = r["model_name"]
        model_data[model_name]["ttft_ms"].append(r.get("ttft_ms", 0))
        model_data[model_name]["user_tps"].append(r.get("user_tps", 0))
        model_data[model_name]["tpot_ms"].append(r.get("tpot_ms", 0))
        model_data[model_name]["e2e_latency_ms"].append(r.get("e2e_latency_ms", 0))
        model_data[model_name]["output_tokens"].append(r.get("output_tokens", 0))

    model_stats = {}
    for model_name, data in model_data.items():
        model_stats[model_name] = {
            "ttft": calculate_stats(data["ttft_ms"]),
            "user_tps": calculate_stats(data["user_tps"]),
            "tpot": calculate_stats(data["tpot_ms"]),
            "e2e": calculate_stats(data["e2e_latency_ms"]),
            "output_tokens_avg": round(statistics.mean(data["output_tokens"]), 1) if data["output_tokens"] else 0,
            "sample_count": len(data["ttft_ms"])
        }

    return model_stats, abnormal_count


# ============================================================================
# 辅助函数
# ============================================================================

def _get_model_stats(all_model_stats: Dict, model_name: str) -> Optional[Dict]:
    """从 all_model_stats 中获取指定模型的统计数据"""
    for data in all_model_stats.values():
        if model_name in data["stats"]:
            return data["stats"][model_name]
    return None


def _get_model_mean(all_model_stats: Dict, model_name: str, metric: str) -> float:
    """获取模型的指定指标均值"""
    stats = _get_model_stats(all_model_stats, model_name)
    return stats.get(metric, {}).get("mean", float("inf")) if stats else float("inf")


def get_historical_stats(results_dir: Path) -> Dict:
    """
    获取历史统计数据（从 results/{date}/{provider}/{model}/ 目录）

    Returns:
        {model_name: {date: {metric_key: stats_dict}}}
        例如: {'qwen3-coder-next': {'2026-03-21': {'ttft': {...}, ...}}}
    """
    historical = {}
    results_parent = results_dir.parent.parent.parent  # 从 results/latest/{provider}/{model} 回到 results/

    if not results_parent.exists():
        return historical

    # 扫描所有日期目录
    for date_dir in sorted(results_parent.iterdir(), key=lambda d: d.name, reverse=True):
        if not date_dir.is_dir() or not date_dir.name[0].isdigit():
            continue

        # 扫描 provider/model 结构
        for provider_dir in date_dir.iterdir():
            if not provider_dir.is_dir():
                continue
            for model_dir in provider_dir.iterdir():
                if not model_dir.is_dir():
                    continue
                results_file = model_dir / "results.jsonl"
                if not results_file.exists():
                    continue

                try:
                    results, _ = load_results(results_file)
                    model_stats, _ = analyze_by_model(results)

                    model_name = model_dir.name
                    if model_name not in historical:
                        historical[model_name] = {}
                    # 按日期存储，每日期一条记录
                    historical[model_name][date_dir.name] = model_stats.get(model_name, model_stats)
                except Exception:
                    continue

    return historical


# ============================================================================
# 报告生成函数
# ============================================================================

def generate_report(model_stats: Dict, summary: Dict, total: int, abnormal: int,
                    is_summary_mode: bool = False, dir_name: str = "") -> str:
    """生成 Markdown 对比报告"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "# 模型性能对比报告",
        "",
        f"**测试时间**: {summary.get('start_time', dir_name)}" if dir_name else f"**生成时间**: {timestamp}",
        f"**总测试数**: {total}",
        f"**有效样本**: {total - abnormal} | **失败或异常**: {abnormal}",
        "",
    ]

    if not model_stats:
        lines.append("*无有效数据*")
        return "\n".join(lines)

    # ========== TLDR 总结 ==========
    ttft_sorted = sorted(model_stats.items(), key=lambda x: x[1]["ttft"]["mean"])
    tps_sorted = sorted(model_stats.items(), key=lambda x: x[1]["user_tps"]["mean"], reverse=True)
    e2e_sorted = sorted(model_stats.items(), key=lambda x: x[1]["e2e"]["mean"])

    best_ttft_model = ttft_sorted[0][0] if ttft_sorted else ""
    best_ttft_value = ttft_sorted[0][1]["ttft"]["mean"] if ttft_sorted else 0
    best_tps_model = tps_sorted[0][0] if tps_sorted else ""
    best_tps_value = tps_sorted[0][1]["user_tps"]["mean"] if tps_sorted else 0
    best_e2e_model = e2e_sorted[0][0] if e2e_sorted else ""
    best_e2e_value = e2e_sorted[0][1]["e2e"]["mean"] if e2e_sorted else 0

    lines.extend([
        "## TLDR - 快速结论",
        "",
        "| 指标 | 最佳模型 | 数值 | 结论 |",
        "|------|-----------|------|------|",
        f"| TTFT (首 Token) | {best_ttft_model} | {best_ttft_value:.0f} ms | 响应最快 |",
        f"| TPS (生成速度) | {best_tps_model} | {best_tps_value:.1f} tokens/s | 生成最快 |",
        f"| e2e (端到端) | {best_e2e_model} | {best_e2e_value:.0f} ms | 延迟最低 |",
        "",
        "**推荐**:",
    ])

    if len(model_stats) == 1:
        lines.append(f"- 单模型 **{best_ttft_model}**，TTFT={best_ttft_value:.0f}ms，TPS={best_tps_value:.1f}")
    else:
        if best_ttft_model == best_tps_model:
            lines.append(f"- **{best_ttft_model}** 同时拥有最低 TTFT 和最高 TPS，推荐用于实时对话场景")
        else:
            lines.append(f"- 追求响应速度选 **{best_ttft_model}** (TTFT={best_ttft_value:.0f}ms)")
            lines.append(f"- 追求吞吐量选 **{best_tps_model}** (TPS={best_tps_value:.1f})")

    lines.extend(["", "---", ""])

    if is_summary_mode:
        lines.extend([
            "## 核心指标对比",
            "",
            "| 模型 | 平均 TTFT (ms) | 平均 User TPS | 样本数 |",
            "|------|----------------|----------------|--------|",
        ])
        sorted_models = sorted(model_stats.items(), key=lambda x: x[1]["ttft"]["mean"])
        for model_name, stats in sorted_models:
            lines.append(
                f"| {model_name} | {stats['ttft']['mean']} | "
                f"{stats['user_tps']['mean']:.2f} | {stats['sample_count']} |"
            )
        lines.append("")
        return "\n".join(lines)

    # ========== 完整统计表 ==========
    lines.extend([
        "## 完整统计数据",
        "",
        "| 模型 | 样本数 | TTFT 均值 | TTFT std | TTFT CV% | TTFT P50 | TTFT P95 | TTFT P99 |",
        "|:-----|-------:|----------:|----------:|----------:|----------:|----------:|----------:|",
    ])

    for model_name, stats in sorted(model_stats.items(), key=lambda x: x[1]["ttft"]["mean"]):
        ttft = stats["ttft"]
        lines.append(
            f"| {model_name} | {ttft['count']} | "
            f"{ttft['mean']:.0f} | {ttft['std']:.0f} | {ttft['cv']:.1f} | "
            f"{ttft['p50']:.0f} | {ttft['p95']:.0f} | {ttft['p99']:.0f} |"
        )

    lines.extend([
        "",
        "| 模型 | 样本数 | TPS 均值 | TPS std | TPS CV% | TPS P50 | TPS P95 | TPS P99 |",
        "|:-----|-------:|----------:|----------:|----------:|----------:|----------:|----------:|",
    ])

    for model_name, stats in sorted(model_stats.items(), key=lambda x: x[1]["user_tps"]["mean"], reverse=True):
        tps = stats["user_tps"]
        lines.append(
            f"| {model_name} | {tps['count']} | "
            f"{tps['mean']:.1f} | {tps['std']:.1f} | {tps['cv']:.1f} | "
            f"{tps['p50']:.1f} | {tps['p95']:.1f} | {tps['p99']:.1f} |"
        )

    lines.extend([
        "",
        "| 模型 | 样本数 | e2e 均值 | e2e std | e2e CV% | e2e P50 | e2e P95 | e2e P99 |",
        "|:-----|-------:|----------:|----------:|----------:|----------:|----------:|----------:|",
    ])

    for model_name, stats in sorted(model_stats.items(), key=lambda x: x[1]["e2e"]["mean"]):
        e2e = stats["e2e"]
        lines.append(
            f"| {model_name} | {e2e['count']} | "
            f"{e2e['mean']:.0f} | {e2e['std']:.0f} | {e2e['cv']:.1f} | "
            f"{e2e['p50']:.0f} | {e2e['p95']:.0f} | {e2e['p99']:.0f} |"
        )

    lines.extend(["", "---", ""])

    # 模型推荐
    lines.extend([
        "## 模型推荐",
        "",
        f"- **实时对话推荐**: {best_ttft_model} (TTFT={best_ttft_value:.0f}ms，响应最快)",
        f"- **高吞吐量推荐**: {best_tps_model} (User TPS={best_tps_value:.1f}，生成最快)",
        "",
    ])

    # 原始聚合数据
    if summary and "models" in summary:
        lines.extend([
            "## 原始聚合数据",
            "",
            "| 模型 | 总 Token 数 | 总 TTFT (ms) | 测试次数 | 成功次数 |",
            "|------|-------------|-------------|----------|---------|",
        ])
        for model_id, data in summary.get("models", {}).items():
            name = data.get("name", model_id)
            lines.append(
                f"| {name} | {data.get('total_tokens', 0)} | "
                f"{data.get('total_ttft_ms', 0):.2f} | "
                f"{data.get('test_count', 0)} | {data.get('success_count', 0)} |"
            )

    return "\n".join(lines)


def generate_compare_report(
    results_dirs: List[Path],
    is_summary_mode: bool = False,
    chart_path: Path = None
) -> str:
    """
    生成多模型对比报告

    TLDR - 结果摘要：所有模型横向对比，最后一列是差异
    快速结论：单独一节
    当前轮次 vs 历史：同一模型的时间维度对比
    """
    lines = [
        "# 模型性能对比报告",
        "",
        f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]

    all_model_stats = {}

    # 收集所有模型的当前统计数据
    for results_dir in results_dirs:
        try:
            results_path = results_dir / "results.jsonl"
            if not results_path.exists():
                continue

            results, summary = load_results(results_path)
            normal_results, abnormal_count = filter_abnormal(results)
            model_stats, _ = analyze_by_model(normal_results)

            dir_name = results_dir.name
            all_model_stats[dir_name] = {
                "stats": model_stats,
                "total": len(results),
                "abnormal": abnormal_count,
                "path": results_dir
            }
        except Exception as e:
            continue

    if not all_model_stats:
        return "\n".join(lines) + "\n*无有效数据*"

    # 合并所有模型（当前轮次）
    all_current_models = set()
    for data in all_model_stats.values():
        all_current_models.update(data["stats"].keys())

    # ========== TLDR - 结果摘要 ==========
    # 表格格式：指标 | 模型1 | 模型2 | ... | 模型N | 差异
    # 差异：以第一个模型为基准计算百分比差异

    lines.append("## TLDR - 结果摘要")
    lines.append("")
    lines.append("*数值均为平均值(Mean)，括号内为标准差(Std)和变异系数(CV%)*")
    lines.append("")

    model_list = sorted(all_current_models)
    first_model = model_list[0] if model_list else ""

    # 表头
    header = ["| 指标 |"]
    sep = ["|:-----|"]
    for m in model_list:
        header.append(f" {m} |")
        sep.append("----------:|")
    header.append(" 差异 |")
    sep.append("----------:|")
    lines.extend(["".join(header), "".join(sep)])

    # 数据行
    metrics = [
        ("TTFT (ms)", "ttft"),
        ("TPS (tokens/s)", "user_tps"),
        ("e2e (ms)", "e2e"),
    ]

    for metric_name, metric_key in metrics:
        row = [f"| {metric_name} |"]
        base_val = None
        vals = {}

        for m in model_list:
            stats = _get_model_stats(all_model_stats, m)
            if stats:
                mean = stats.get(metric_key, {}).get("mean", 0)
                std = stats.get(metric_key, {}).get("std", 0)
                cv = stats.get(metric_key, {}).get("cv", 0)
                vals[m] = mean
                if base_val is None:
                    base_val = mean
                row.append(f" {mean:.0f} ({std:.0f}, {cv:.0f}%) |")
            else:
                vals[m] = 0
                row.append(" - |")

        # 计算差异（以第一个模型为基准）
        if base_val and base_val > 0:
            # TTFT/e2e 越低越好，所以差值计算方式相反
            if metric_key in ["ttft", "e2e"]:
                diff_pct = ((vals.get(model_list[-1], 0) - base_val) / base_val * 100)
            else:  # TPS 越高越好
                diff_pct = ((vals.get(model_list[-1], 0) - base_val) / base_val * 100)

            if diff_pct > 0:
                diff_str = f"+{diff_pct:.1f}%"
            else:
                diff_str = f"{diff_pct:.1f}%"
        else:
            diff_str = "-"

        row.append(f" {diff_str} |")
        lines.append("".join(row))

    # 样本数行
    row = ["| 样本数 |"]
    for m in model_list:
        total = sum(d["total"] for d in all_model_stats.values() if m in d["stats"])
        row.append(f" {total} |")
    row.append(" - |")
    lines.append("".join(row))

    lines.extend(["", "---", ""])

    # ========== 快速结论 ==========
    lines.append("## 快速结论")
    lines.append("")

    # 计算各指标最佳
    ttft_best = min(model_list, key=lambda m: _get_model_mean(all_model_stats, m, "ttft"))
    tps_best = max(model_list, key=lambda m: _get_model_mean(all_model_stats, m, "user_tps"))
    e2e_best = min(model_list, key=lambda m: _get_model_mean(all_model_stats, m, "e2e"))

    ttft_val = _get_model_mean(all_model_stats, ttft_best, "ttft")
    tps_val = _get_model_mean(all_model_stats, tps_best, "user_tps")
    e2e_val = _get_model_mean(all_model_stats, e2e_best, "e2e")

    lines.extend([
        f"- **TTFT 最佳**: {ttft_best} ({ttft_val:.0f} ms) - 首 Token 响应最快",
        f"- **TPS 最佳**: {tps_best} ({tps_val:.1f} tokens/s) - 生成速度最快",
        f"- **e2e 最佳**: {e2e_best} ({e2e_val:.0f} ms) - 端到端延迟最低",
    ])

    if ttft_best == tps_best == e2e_best:
        lines.append(f"\n**推荐**: {ttft_best} 在所有指标上均领先")
    else:
        lines.append(f"\n**推荐**: 追求响应速度选 **{ttft_best}**，追求吞吐量选 **{tps_best}**")

    lines.extend(["", "---", ""])

    # ========== 当前轮次 vs 历史对比 ==========
    for model_name in sorted(all_current_models):
        curr_stats = _get_model_stats(all_model_stats, model_name)
        if not curr_stats:
            continue

        # 获取历史数据
        first_dir = list(all_model_stats.values())[0]["path"]
        historical = get_historical_stats(first_dir)

        lines.append(f"## {model_name} - 当前 vs 历史")
        lines.append("")

        if model_name in historical and historical[model_name]:
            # 获取所有历史日期（已排序，最新在前）
            hist_by_date = historical[model_name]  # {date: stats}
            dates = sorted(hist_by_date.keys(), reverse=True)

            # 表头：日期列 + 当前轮次 + 变化
            header = ["| 指标 |"]
            sep = ["|:-----|"]
            for date in dates:
                header.append(f" {date} |")
                sep.append("----------:|")
            header.append(" 当前轮次 |")
            sep.append("----------:|")
            header.append(" 变化 |")
            sep.append("----------:|")
            lines.extend(["".join(header), "".join(sep)])

            # 数据行
            for metric_name, metric_key in metrics:
                row = [f"| {metric_name} |"]
                for date in dates:
                    date_stats = hist_by_date[date]
                    val = date_stats.get(metric_key, {}).get("mean", 0)
                    row.append(f" {val:.1f} |")
                # 当前轮次
                curr_val = curr_stats.get(metric_key, {}).get("mean", 0)
                row.append(f" {curr_val:.1f} |")
                # 变化（以最新历史日期为基准）
                if dates:
                    latest_date_stats = hist_by_date[dates[0]]
                    latest_val = latest_date_stats.get(metric_key, {}).get("mean", 0)
                    if latest_val > 0:
                        change = (curr_val - latest_val) / latest_val * 100
                        change_str = f"{change:+.1f}%"
                    else:
                        change_str = "-"
                else:
                    change_str = "-"
                row.append(f" {change_str} |")
                lines.append("".join(row))
        else:
            lines.append("*无历史数据*")
            lines.append("")
            lines.extend([
                "| 指标 | 当前轮次 |",
                "|:-----|----------:|",
            ])
            for metric_name, metric_key in metrics:
                curr_val = curr_stats.get(metric_key, {}).get("mean", 0)
                lines.append(f"| {metric_name} | {curr_val:.1f} |")

        lines.append("")

    # 嵌入图表
    if chart_path and chart_path.exists():
        lines.insert(3, f"![Performance Chart]({chart_path.name})\n")

    # ========== 附录 ==========
    lines.extend([
        "---",
        "",
        "## 附录：指标说明",
        "",
        "| 指标 | 说明 | 理想值 | 备注 |",
        "|:-----|:-----|:-------|:-----|",
        "| **TTFT** (Time To First Token) | 首 Token 延迟，从发请求到收到第一个 token 的时间 | 越低越好 | 反映模型响应速度，直接影响用户体验 |",
        "| **TPS** (Tokens Per Second) | 生成速度，每秒生成的 token 数 | 越高越好 | 反映模型吞吐量，影响任务完成效率 |",
        "| **e2e** (End-to-End) | 端到端延迟，从发请求到收到完整响应的时间 | 越低越好 | 反映整体响应体验 |",
        "| **Mean** | 平均值，所有测量值的算术平均 | - | 反映整体性能水平 |",
        "| **Std** | 标准差，测量值偏离平均值的程度 | 越低越好 | 反映性能稳定性 |",
        "| **CV%** | 变异系数，标准差/平均值×100% | 越低越好 | 消除量纲影响，便于比较不同指标的波动程度 |",
        "| **P50** | 中位数，50% 的测量值低于此值 | - | 反映典型值，不受极端值影响 |",
        "| **P95** | 95 百分位数，95% 的测量值低于此值 | - | 反映长尾情况，高延迟阈值 |",
        "",
        "**差异计算规则**：",
        "- TTFT/e2e: 正数表示第二个模型更差（更高），负数表示更好（更低）",
        "- TPS: 正数表示第二个模型更好（更高），负数表示更差（更低）",
        "",
    ])

    return "\n".join(lines)


# ============================================================================
# CLI 入口
# ============================================================================


def main():
    parser = argparse.ArgumentParser(description="分析 benchmark 结果并生成对比报告")
    parser.add_argument(
        "results_dirs",
        nargs="*",
        help="结果目录路径（默认自动查找最新目录）"
    )
    parser.add_argument(
        "-s", "--summary",
        action="store_true",
        help="简洁模式（只显示核心指标）"
    )
    parser.add_argument(
        "-o", "--output",
        help="输出 Markdown 报告文件路径（默认输出到 stdout）"
    )
    parser.add_argument(
        "-c", "--compare",
        action="store_true",
        help="对比模式：对比多个结果目录"
    )
    parser.add_argument(
        "--baseline",
        help="基准模型名称（用于计算差异百分比）"
    )
    parser.add_argument(
        "--chart",
        help="图表路径（嵌入报告）"
    )

    args = parser.parse_args()

    # 判断是否是对比模式
    is_compare = args.compare or len(args.results_dirs) > 1

    if is_compare:
        if not args.results_dirs:
            print("错误: 对比模式需要指定至少一个结果目录")
            return 1

        results_dirs = [Path(d) for d in args.results_dirs]

        # 如果只指定了一个目录但有子目录，则列出所有子目录
        if len(results_dirs) == 1 and results_dirs[0].is_dir():
            base = results_dirs[0]
            subdirs = [d for d in base.iterdir() if d.is_dir() and d.name[0].isdigit()]
            if subdirs:
                results_dirs = subdirs

        # 验证目录
        for results_dir in results_dirs:
            results_file = results_dir / "results.jsonl"
            if not results_file.exists():
                print(f"错误: 目录不存在或无 results.jsonl: {results_dir}")
                return 1

        chart_path = Path(args.chart) if args.chart else None
        report = generate_compare_report(
            results_dirs,
            is_summary_mode=args.summary,
            chart_path=chart_path
        )

    else:
        try:
            if args.results_dirs:
                results_dir = Path(args.results_dirs[0])
            else:
                results_dir = find_latest_results()

            results_path = results_dir / "results.jsonl"
            if not results_path.exists():
                print(f"Error: results.jsonl not found in {results_dir}")
                return 1

            print(f"Loading results from: {results_dir.name}")

            results, summary = load_results(results_path)
            normal_results, abnormal_count = filter_abnormal(results)
            total = len(results)

            print(f"Loaded {total} test results (abnormal: {abnormal_count})")

            model_stats, _ = analyze_by_model(normal_results)

            report = generate_report(model_stats, summary, total, abnormal_count,
                                    is_summary_mode=args.summary, dir_name=results_dir.name)

        except FileNotFoundError as e:
            print(f"Error: {e}")
            return 1

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(report, encoding='utf-8')
        print(f"Report saved to: {output_path}")
    else:
        print(report)

    return 0


if __name__ == "__main__":
    exit(main())
