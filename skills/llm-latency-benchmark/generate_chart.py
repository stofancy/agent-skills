#!/usr/bin/env python3
"""
Benchmark 图表生成脚本
从 results.jsonl 生成性能对比图表

用法:
    python generate_chart.py results/2026-03-21_111013                    # 分析最新结果
    python generate_chart.py results/dir1 results/dir2                     # 对比多个目录
    python generate_chart.py results/xxx --models "Model A" "Model B"    # 指定模型名
    python generate_chart.py results/xxx -o chart.png                    # 指定输出文件
    python generate_chart.py results/xxx --colors red green blue          # 自定义颜色
    python generate_chart.py results/xxx --fig-size 12,4 --dpi 300       # 自定义尺寸
"""

import argparse
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict

from config_loader import (
    load_results,
    find_latest_results,
    filter_abnormal,
    get_chart_config
)

matplotlib.use('Agg')  # 非交互式后端
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial']
plt.rcParams['axes.unicode_minus'] = False


def group_by_model_and_level(results: List[Dict]) -> Dict[str, Dict[str, List[Dict]]]:
    """按模型和级别分组"""
    grouped = defaultdict(lambda: defaultdict(list))
    for r in results:
        model_name = r.get('model_name', 'Unknown')
        level = r.get('level', 'low')
        grouped[model_name][level].append(r)
    return grouped


def calc_metrics(data: List[Dict]) -> Dict:
    """计算单组数据的指标均值"""
    if not data:
        return {'ttft': 0, 'tps': 0, 'tokens': 0, 'e2e': 0}

    ttft_values = [r.get('ttft_ms', 0) for r in data if r.get('success', True)]
    tps_values = [r.get('user_tps', 0) for r in data if r.get('success', True) and r.get('user_tps', 0) > 0]
    token_values = [r.get('output_tokens', 0) for r in data if r.get('success', True)]
    e2e_values = [r.get('e2e_latency_ms', 0) for r in data if r.get('success', True)]

    return {
        'ttft': np.mean(ttft_values) if ttft_values else 0,
        'tps': np.mean(tps_values) if tps_values else 0,
        'tokens': np.mean(token_values) if token_values else 0,
        'e2e': np.mean(e2e_values) if e2e_values else 0
    }


def prepare_chart_data(results_dirs: List[Path], model_names: List[str] = None) -> Tuple[Dict, List[str]]:
    """
    准备图表数据

    Returns:
        (chart_data, model_list)
        chart_data[model][level] = {'ttft': float, 'tps': float, 'tokens': float, 'e2e': float}
    """
    all_results = []

    for results_dir in results_dirs:
        results_path = results_dir / 'results.jsonl'
        if results_path.exists():
            results, _ = load_results(results_path)
            all_results.extend(results)

    # 过滤异常数据
    normal_results, abnormal_count = filter_abnormal(all_results)

    if abnormal_count > 0:
        print(f"Filtered out {abnormal_count} abnormal results")

    # 如果没有指定模型名，从数据中提取
    if model_names is None:
        model_names = list(set(r.get('model_name', 'Unknown') for r in normal_results))
        model_names.sort()

    # 按模型和级别分组计算
    grouped = group_by_model_and_level(normal_results)
    levels = ['low', 'medium', 'high']

    chart_data = {}
    for model in model_names:
        chart_data[model] = {}
        for level in levels:
            data = grouped.get(model, {}).get(level, [])
            chart_data[model][level] = calc_metrics(data)
        # 计算 overall
        all_model_data = []
        for level in levels:
            all_model_data.extend(grouped.get(model, {}).get(level, []))
        chart_data[model]['overall'] = calc_metrics(all_model_data)

    return chart_data, model_names


def generate_comparison_chart(
    chart_data: Dict,
    model_names: List[str],
    output_path: Path,
    title: str = None,
    colors: List[str] = None,
    figsize: Tuple[int, int] = None,
    dpi: int = None,
    grid_alpha: float = None,
    font_size: int = None
):
    """生成对比图表"""
    levels = ['LOW', 'MEDIUM', 'HIGH', 'Overall']
    level_keys = ['low', 'medium', 'high', 'overall']

    # 获取默认配置
    default_config = get_chart_config()

    # 使用参数或默认值
    colors = colors or default_config['colors']
    figsize = figsize or default_config['figsize']
    dpi = dpi or default_config['dpi']
    grid_alpha = grid_alpha if grid_alpha is not None else default_config['grid_alpha']
    font_size = font_size or default_config['font_size']

    model_colors = {model: colors[i % len(colors)] for i, model in enumerate(model_names)}

    x = np.arange(len(levels))
    width = 0.8 / max(len(model_names), 1)

    fig, axes = plt.subplots(1, 3, figsize=figsize)

    if title:
        fig.suptitle(title, fontsize=font_size + 4, fontweight='bold', y=1.02)
    else:
        fig.suptitle('Model Performance Comparison', fontsize=font_size + 4, fontweight='bold', y=1.02)

    # Chart 1: TTFT
    ax1 = axes[0]
    for i, model in enumerate(model_names):
        values = [chart_data[model][lk]['ttft'] / 1000 for lk in level_keys]  # 转为秒
        offset = (i - len(model_names)/2 + 0.5) * width
        ax1.bar(x + offset, values, width, label=model, color=model_colors[model], alpha=0.8)
    ax1.set_ylabel('TTFT (seconds)', fontsize=font_size)
    ax1.set_title('Time To First Token (TTFT)\nLower is Better', fontsize=font_size, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(levels, fontsize=font_size - 1)
    ax1.legend(loc='upper right', fontsize=font_size - 2)
    ax1.grid(axis='y', alpha=grid_alpha, linestyle='--')
    ax1.set_axisbelow(True)

    # Chart 2: TPS
    ax2 = axes[1]
    for i, model in enumerate(model_names):
        values = [chart_data[model][lk]['tps'] for lk in level_keys]
        offset = (i - len(model_names)/2 + 0.5) * width
        ax2.bar(x + offset, values, width, label=model, color=model_colors[model], alpha=0.8)
    ax2.set_ylabel('TPS (tokens/s)', fontsize=font_size)
    ax2.set_title('Generation Speed (TPS)\nHigher is Better', fontsize=font_size, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(levels, fontsize=font_size - 1)
    ax2.legend(loc='upper right', fontsize=font_size - 2)
    ax2.grid(axis='y', alpha=grid_alpha, linestyle='--')
    ax2.set_axisbelow(True)

    # Chart 3: Tokens
    ax3 = axes[2]
    for i, model in enumerate(model_names):
        values = [chart_data[model][lk]['tokens'] for lk in level_keys]
        offset = (i - len(model_names)/2 + 0.5) * width
        ax3.bar(x + offset, values, width, label=model, color=model_colors[model], alpha=0.8)
    ax3.set_ylabel('Tokens Generated', fontsize=font_size)
    ax3.set_title('Output Tokens\nHigher is Better', fontsize=font_size, fontweight='bold')
    ax3.set_xticks(x)
    ax3.set_xticklabels(levels, fontsize=font_size - 1)
    ax3.legend(loc='upper left', fontsize=font_size - 2)
    ax3.grid(axis='y', alpha=grid_alpha, linestyle='--')
    ax3.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(output_path, dpi=dpi, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Chart saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="生成 Benchmark 对比图表")
    parser.add_argument(
        'results_dirs',
        nargs='*',
        help='结果目录路径（默认自动查找最新目录）'
    )
    parser.add_argument(
        '--models', '-m',
        nargs='+',
        help='要对比的模型名称'
    )
    parser.add_argument(
        '--output', '-o',
        default='comparison_chart.png',
        help='输出文件路径（默认 comparison_chart.png）'
    )
    parser.add_argument(
        '--title',
        default='',
        help='图表标题'
    )
    parser.add_argument(
        '--colors',
        nargs='+',
        help='模型颜色列表（覆盖 config.yaml）'
    )
    parser.add_argument(
        '--fig-size',
        default='',
        help='图表尺寸，格式：width,height（覆盖 config.yaml）'
    )
    parser.add_argument(
        '--dpi',
        type=int,
        help='输出 DPI（覆盖 config.yaml）'
    )

    args = parser.parse_args()

    # 解析 figsize
    figsize = None
    if args.fig_size:
        try:
            width, height = map(int, args.fig_size.split(','))
            figsize = (width, height)
        except ValueError:
            print("警告: --fig-size 格式应为 width,height，例如 12,4")
            return 1

    # 确定结果目录
    if args.results_dirs:
        results_dirs = [Path(d) for d in args.results_dirs]
    else:
        # 查找最新的结果目录
        results_dir = Path(__file__).parent / "results"
        latest = find_latest_results(results_dir)
        results_dirs = [latest]
        print(f"Using latest results: {latest.name}")

    # 准备数据并生成图表
    try:
        chart_data, model_names = prepare_chart_data(results_dirs, args.models)

        if not chart_data:
            print("Error: No data found")
            return 1

        title = args.title if args.title else f"Comparison: {', '.join(model_names)}"
        output_path = Path(args.output)

        generate_comparison_chart(
            chart_data, model_names, output_path, title,
            colors=args.colors,
            figsize=figsize,
            dpi=args.dpi
        )
        return 0

    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
