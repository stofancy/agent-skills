#!/usr/bin/env python3
"""
配置加载器 - 统一管理配置和共享工具函数

职责：
- 加载 config.yaml 并提供配置访问接口
- 统一的异常判定规则
- 共享工具函数：load_results(), find_latest_results()
"""

import json
import yaml
from pathlib import Path
from typing import Dict, List, Tuple

# ============================================================================
# 配置加载（单例模式）
# ============================================================================

_config = None


def load_config() -> Dict:
    """
    加载配置（单例）

    Returns:
        配置字典
    """
    global _config
    if _config is None:
        config_path = Path(__file__).parent / "config.yaml"
        with open(config_path, 'r', encoding='utf-8') as f:
            _config = yaml.safe_load(f)
    return _config


def reload_config():
    """强制重新加载配置"""
    global _config
    _config = None
    return load_config()


# ============================================================================
# 异常判定
# ============================================================================

def get_abnormality_rules() -> Dict:
    """
    获取异常规则（从配置读取，支持默认值）

    Returns:
        {'e2e_max_ms': 120000, 'tokens_min': 0}
    """
    rules = load_config().get('abnormality_rules', {})
    return {
        'e2e_max_ms': rules.get('e2e_max_ms', 120000),
        'tokens_min': rules.get('tokens_min', 0)
    }


def is_abnormal(result: Dict) -> Tuple[bool, str]:
    """
    统一的异常判定

    判定规则：
    - success=False 不算异常（由调用方单独统计 failed_tests）
    - e2e > 120s 算异常
    - tokens < 0 算异常

    Args:
        result: 测试结果字典

    Returns:
        (is_abnormal: bool, reason: str)
    """
    rules = get_abnormality_rules()

    # 失败不计入异常（由调用方统计 failed_tests）
    if not result.get('success', True):
        return False, ""

    e2e = result.get('e2e_latency_ms', 0)
    tokens = result.get('output_tokens', 0)

    if e2e > rules.get('e2e_max_ms', 120000):
        return True, f"e2e 异常: {e2e:.0f}ms"
    if tokens < rules.get('tokens_min', 0):
        return True, f"Tokens 异常: {tokens}"

    return False, ""


def filter_abnormal(results: List[Dict]) -> Tuple[List[Dict], int]:
    """
    过滤异常数据

    Args:
        results: 测试结果列表

    Returns:
        (正常结果列表, 异常数量)
    """
    normal, abnormal_count = [], 0
    for r in results:
        if not r.get('success', True) or is_abnormal(r)[0]:
            abnormal_count += 1
        else:
            normal.append(r)
    return normal, abnormal_count


# ============================================================================
# 结果加载
# ============================================================================

def load_results(results_path: Path) -> Tuple[List[Dict], Dict]:
    """
    加载 results.jsonl

    Args:
        results_path: results.jsonl 文件路径

    Returns:
        (results列表, summary字典)
    """
    results = []
    with open(results_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                results.append(json.loads(line))

    summary_path = results_path.parent / "summary.json"
    summary = {}
    if summary_path.exists():
        with open(summary_path, 'r', encoding='utf-8') as f:
            summary = json.load(f)

    return results, summary


def find_latest_results(results_dir: Path = None) -> Path:
    """
    查找最新的结果目录

    Args:
        results_dir: 结果目录路径，默认为 benchmark/results

    Returns:
        最新结果目录的 Path
    """
    if results_dir is None:
        results_dir = Path(__file__).parent / "results"

    # 优先查找 results/latest/ 下有 results.jsonl 的目录
    latest_base = results_dir / "latest"
    if latest_base.exists():
        model_dirs = [d for d in latest_base.iterdir() if d.is_dir() and (d / "results.jsonl").exists()]
        if model_dirs:
            # 返回 latest 下第一个有结果的模型目录
            return model_dirs[0]

    # 回退：查找日期目录
    date_dirs = [d for d in results_dir.iterdir() if d.is_dir() and d.name[0].isdigit()]
    if not date_dirs:
        raise FileNotFoundError(f"No result directories found in {results_dir}")

    return max(date_dirs, key=lambda d: d.name)


# ============================================================================
# 图表配置
# ============================================================================

def get_chart_config() -> Dict:
    """
    获取图表配置

    Returns:
        {
            'colors': [...],
            'figsize': [18, 6],
            'dpi': 150,
            'grid_alpha': 0.3,
            'font_size': 11
        }
    """
    chart_config = load_config().get('chart', {})
    return {
        'colors': chart_config.get('colors', ['#2E86AB', '#E94F37', '#28A745', '#FFC107', '#6F42C1', '#17A2B8']),
        'figsize': tuple(chart_config.get('figsize', [18, 6])),
        'dpi': chart_config.get('dpi', 150),
        'grid_alpha': chart_config.get('grid_alpha', 0.3),
        'font_size': chart_config.get('font_size', 11)
    }
