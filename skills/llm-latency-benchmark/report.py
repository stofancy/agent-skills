#!/usr/bin/env python3
"""
Benchmark 报告生成脚本
生成图文并茂的完整报告

用法:
    python report.py results/latest                           # 单模型报告
    python report.py results/latest -o report.md            # 指定输出文件
    python report.py results/latest --chart-only            # 只生成图表
    python report.py results/latest --markdown-only          # 只生成文字报告
    python report.py results/ --latest                      # 对比所有模型的最新运行
"""

import argparse
from pathlib import Path

from config_loader import load_results, find_latest_results, filter_abnormal
from analyze import analyze_by_model, generate_report, generate_compare_report
from generate_chart import prepare_chart_data, generate_comparison_chart


def generate_full_report(
    results_dir: Path,
    output_path: Path = None,
    chart_path: Path = None,
    is_compare: bool = False,
    is_summary_mode: bool = False
) -> str:
    """生成完整报告（Markdown + 图表）"""
    if chart_path is None:
        chart_path = output_path.parent / "chart.png" if output_path else Path("chart.png")

    results_path = results_dir / "results.jsonl"
    if not results_path.exists():
        raise FileNotFoundError(f"results.jsonl not found in {results_dir}")

    results, summary = load_results(results_path)
    normal_results, abnormal_count = filter_abnormal(results)
    total = len(results)

    print(f"Loaded {total} test results (abnormal: {abnormal_count})")

    chart_data, model_names = prepare_chart_data([results_dir])
    if chart_data:
        title = f"Performance Comparison: {', '.join(model_names)}"
        generate_comparison_chart(chart_data, model_names, chart_path, title)
    else:
        print("警告: 没有足够的数据生成图表")

    if is_compare:
        report = generate_compare_report([results_dir], is_summary_mode)
    else:
        model_stats, _ = analyze_by_model(normal_results)
        report = generate_report(model_stats, summary, total, abnormal_count, is_summary_mode=is_summary_mode, dir_name=results_dir.name)

    if chart_path.exists():
        chart_relative_path = chart_path.name
        report = f"![Performance Chart]({chart_relative_path})\n\n{report}"

    if output_path:
        output_path.write_text(report, encoding='utf-8')
        print(f"Report saved to: {output_path}")

    return report


def _find_model_dirs_in_latest(latest_base: Path) -> list:
    """在 results/latest/ 下查找所有模型目录"""
    model_dirs = []
    if not latest_base.exists():
        return model_dirs

    for provider_dir in latest_base.iterdir():
        if provider_dir.is_dir():
            for model_dir in provider_dir.iterdir():
                if model_dir.is_dir() and (model_dir / "results.jsonl").exists():
                    model_dirs.append(model_dir)
    return model_dirs


def main():
    parser = argparse.ArgumentParser(description="生成 Benchmark 完整报告（Markdown + 图表）")
    parser.add_argument("results_dirs", nargs="*", help="结果目录路径（默认自动查找最新目录）")
    parser.add_argument("-o", "--output", help="输出 Markdown 报告文件路径")
    parser.add_argument("--chart-path", help="图表输出路径（默认与报告同目录下 chart.png）")
    parser.add_argument("-s", "--summary", action="store_true", help="简洁模式（只显示核心指标）")
    parser.add_argument("-c", "--compare", action="store_true", help="对比模式：对比多个结果目录")
    parser.add_argument("--chart-only", action="store_true", help="只生成图表")
    parser.add_argument("--markdown-only", action="store_true", help="只生成 Markdown 报告")
    parser.add_argument("--latest", action="store_true", help="使用每个模型的最新运行进行对比")

    args = parser.parse_args()

    is_compare = args.compare or args.latest or len(args.results_dirs) > 1

    if is_compare:
        if not args.results_dirs:
            print("错误: 对比模式需要指定至少一个结果目录")
            return 1

        results_dirs = [Path(d) for d in args.results_dirs]

        if args.latest:
            if len(results_dirs) == 1 and results_dirs[0].name == "results":
                latest_base = results_dirs[0] / "latest"
                model_dirs = _find_model_dirs_in_latest(latest_base)
                if model_dirs:
                    results_dirs = model_dirs
                    print(f"发现 {len(model_dirs)} 个模型，将使用最新运行进行对比")
            else:
                latest = results_dirs[0] / "latest"
                if latest.exists() and (latest / "results.jsonl").exists():
                    results_dirs = [latest]
        else:
            if len(results_dirs) == 1 and results_dirs[0].is_dir():
                base = results_dirs[0]
                subdirs = [d for d in base.iterdir() if d.is_dir() and (d / "results.jsonl").exists()]
                if subdirs:
                    results_dirs = subdirs
                    print(f"发现 {len(subdirs)} 个结果目录，将进行对比")

        for results_dir in results_dirs:
            results_file = results_dir / "results.jsonl"
            if not results_file.exists():
                print(f"错误: 目录不存在或无 results.jsonl: {results_dir}")
                return 1
    else:
        if args.results_dirs:
            results_dir = Path(args.results_dirs[0])
        else:
            results_dir = find_latest_results()
        results_dirs = [results_dir]

    output_path = Path(args.output) if args.output else None
    chart_path = Path(args.chart_path) if args.chart_path else None

    # 当使用 --latest 且未指定输出路径时，默认保存到 results/ 目录
    if args.latest and not output_path and is_compare:
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = Path("results") / f"{timestamp}_comparison.md"
        chart_path = Path("results") / f"{timestamp}_chart.png"

    if chart_path is None and output_path:
        chart_path = output_path.parent / "chart.png"
    elif chart_path is None:
        chart_path = Path("chart.png")

    try:
        if args.chart_only:
            if is_compare and len(results_dirs) > 1:
                chart_data, model_names = prepare_chart_data(results_dirs)
                if chart_data:
                    title = f"Performance Comparison: {', '.join(model_names)}"
                    generate_comparison_chart(chart_data, model_names, chart_path, title)
                    print(f"Chart saved to: {chart_path}")
                else:
                    print("警告: 没有足够的数据生成图表")
            else:
                for results_dir in results_dirs:
                    chart_data, model_names = prepare_chart_data([results_dir])
                    if chart_data:
                        chart_file = Path(f"chart_{results_dir.name}.png")
                        title = f"Comparison: {', '.join(model_names)}"
                        generate_comparison_chart(chart_data, model_names, chart_file, title)
                        print(f"Chart saved to: {chart_file}")
            return 0

        elif args.markdown_only:
            if is_compare:
                report = generate_compare_report(results_dirs, is_summary_mode=args.summary)
            else:
                results_dir = results_dirs[0]
                results, summary = load_results(results_dir / "results.jsonl")
                normal_results, abnormal_count = filter_abnormal(results)
                total = len(results)
                model_stats, _ = analyze_by_model(normal_results)
                report = generate_report(model_stats, summary, total, abnormal_count, is_summary_mode=args.summary, dir_name=results_dir.name)

            if output_path:
                output_path.write_text(report, encoding='utf-8')
                print(f"Report saved to: {output_path}")
            else:
                print(report)
            return 0

        else:
            if is_compare and len(results_dirs) > 1:
                chart_data, model_names = prepare_chart_data(results_dirs)
                if chart_data:
                    title = f"Performance Comparison: {', '.join(model_names)}"
                    generate_comparison_chart(chart_data, model_names, chart_path, title)
                    print(f"Chart saved to: {chart_path}")

                report = generate_compare_report(results_dirs, is_summary_mode=args.summary, chart_path=chart_path)

                if output_path:
                    output_path.write_text(report, encoding='utf-8')
                    print(f"Report saved to: {output_path}")
                else:
                    print(report)
            else:
                results_dir = results_dirs[0]
                report = generate_full_report(results_dir, output_path=output_path, chart_path=chart_path, is_compare=False, is_summary_mode=args.summary)
                if not output_path:
                    print(report)
            return 0

    except FileNotFoundError as e:
        print(f"Error: {e}")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
