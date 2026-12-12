#!/usr/bin/env python3
"""
模型基准测试脚本 v3.1
- 实时写入结果（增量保存）
- 支持中断恢复
- 模型间并行，模型内串行
- 完整测试覆盖
"""

# ============================================================================
# 单位说明
# ============================================================================
"""
时间单位（所有时间相关字段均为毫秒）：
- ttft_ms: 毫秒 (ms) - Time To First Token，首 token 延迟
- e2e_latency_ms: 毫秒 (ms) - End-to-End 端到端延迟
- generation_time_ms: 毫秒 (ms) - 纯生成时间（last_token - first_token）
- tpot_ms: 毫秒/token - Time Per Output Token，每 token 延迟

吞吐量单位：
- user_tps: tokens/秒 (tokens/s) - 用户感知吞吐量

Token 单位：
- output_tokens: 个 (使用 tiktoken 精确计算)
"""

import os
import sys
import json
import yaml
import time
import uuid
import asyncio
import aiohttp
import tiktoken
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import argparse

from config_loader import get_abnormality_rules


# ============================================================================
# Token 计数函数（使用 tiktoken 精确计算）
# ============================================================================

def count_tokens(text: str, model: str = None) -> int:
    """
    使用 tiktoken 精确计算 token 数

    Args:
        text: 要计算 token 数的文本
        model: 模型名称（可选，用于选择合适的 encoding）

    Returns:
        token 数
    """
    if not text:
        return 0

    try:
        # 尝试根据模型名自动选择 encoding
        if model:
            try:
                enc = tiktoken.encoding_for_model(model)
            except KeyError:
                # 如果模型不在白名单，使用 cl100k_base
                enc = tiktoken.get_encoding("cl100k_base")
        else:
            # 默认使用 cl100k_base（GPT-4/3.5/Qwen 等都使用这个）
            enc = tiktoken.get_encoding("cl100k_base")

        return len(enc.encode(text))
    except Exception as e:
        # fallback：估算（平均 1 token ≈ 4 字符）
        return len(text) // 4


# ============================================================================
# 异常值判定标准（从 config.yaml 统一管理）
# ============================================================================

# 注意：具体规则从 config_loader.get_abnormality_rules() 动态获取
# 此处保留仅用于类型标注和向后兼容


# ============================================================================
# 数据结构
# ============================================================================

@dataclass
class TestResult:
    """单次测试结果"""
    model_id: str
    model_name: str
    template_id: str
    level: str
    round_num: int
    timestamp: str
    ttft_ms: float = 0.0
    e2e_latency_ms: float = 0.0
    generation_time_ms: float = 0.0
    output_tokens: int = 0
    user_tps: float = 0.0
    tpot_ms: float = 0.0
    success: bool = True
    error_message: str = ""
    is_abnormal: bool = False  # 是否异常数据


def is_abnormal(result: TestResult) -> bool:
    """
    判断测试结果是否异常

    异常判定标准（从 config.yaml 统一管理）：
    - e2e > 120 秒 → 异常
    - 输出少于配置中的最小 token 数时排除
    """
    rules = get_abnormality_rules()

    # e2e 超长
    if result.e2e_latency_ms > rules.get('e2e_max_ms', 120000):
        return True

    # 按配置排除空响应
    if result.output_tokens < rules.get('tokens_min', 0):
        return True

    return False



# ============================================================================
# Provider 配置
# ============================================================================

PROVIDERS = {
    "bailian": {
        "base_url": "https://coding.dashscope.aliyuncs.com/v1",
        "api_type": "openai",
        "env_key": "BAILIAN_API_KEY"
    },
    "minimax-portal": {
        "base_url": "https://api.minimaxi.com/anthropic",
        "api_type": "anthropic",
        "env_key": "MINIMAX_API_KEY"
    },
    # Mock provider for testing
    "mock": {
        "base_url": "http://localhost:9999/v1",
        "api_type": "openai",
        "env_key": "MOCK_API_KEY"
    }
}


# ============================================================================
# 进度管理
# ============================================================================

class ProgressTracker:
    """进度追踪器 - 支持中断恢复"""

    def __init__(self, progress_file: Path):
        self.progress_file = progress_file
        self.completed_tests: set = set()
        self._load_progress()

    def _load_progress(self):
        if self.progress_file.exists():
            try:
                with open(self.progress_file, 'r') as f:
                    data = json.load(f)
                    self.completed_tests = set(data.get('completed_tests', []))
                print(f"[进度] 已加载 {len(self.completed_tests)} 个已完成测试")
            except Exception as e:
                print(f"[警告] 加载进度失败: {e}")
                self.completed_tests = set()

    def _save_progress(self):
        with open(self.progress_file, 'w') as f:
            json.dump({
                'completed_tests': list(self.completed_tests),
                'updated_at': datetime.now().isoformat()
            }, f, indent=2)

    def is_completed(self, test_key: str) -> bool:
        return test_key in self.completed_tests

    def mark_completed(self, test_key: str):
        self.completed_tests.add(test_key)
        self._save_progress()

    def get_test_key(self, model_id: str, template_id: str, level: str, round_num: int) -> str:
        return f"{model_id}|{template_id}|{level}|{round_num}"

    def reset(self):
        """重置进度（用于测试）"""
        self.completed_tests = set()
        if self.progress_file.exists():
            self.progress_file.unlink()


# ============================================================================
# 结果管理
# ============================================================================

class ResultWriter:
    """结果写入器 - 实时增量保存"""

    def __init__(self, results_dir: Path):
        self.results_dir = results_dir
        self.results_file = results_dir / 'results.jsonl'
        self.summary_file = results_dir / 'summary.json'
        self.results_dir.mkdir(parents=True, exist_ok=True)

        if not self.summary_file.exists():
            self._init_summary()

    def _init_summary(self):
        summary = {
            'start_time': datetime.now().isoformat(),
            'status': 'running',
            'total_tests': 0,
            'completed_tests': 0,
            'failed_tests': 0,
            'abnormal_tests': 0,  # 异常数据计数
            'normal_tests': 0,    # 正常数据计数
            'models': {},
            'abnormality_rules': get_abnormality_rules()  # 记录异常判定规则
        }
        with open(self.summary_file, 'w') as f:
            json.dump(summary, f, indent=2)

    def append_result(self, result: TestResult):
        with open(self.results_file, 'a') as f:
            f.write(json.dumps(asdict(result)) + '\n')
        self._update_summary(result)

    def _update_summary(self, result: TestResult):
        try:
            with open(self.summary_file, 'r') as f:
                summary = json.load(f)
        except:
            summary = {'models': {}}

        summary['completed_tests'] = summary.get('completed_tests', 0) + 1
        summary['total_tests'] = summary['completed_tests']
        if not result.success:
            summary['failed_tests'] = summary.get('failed_tests', 0) + 1
        elif result.is_abnormal:
            summary['abnormal_tests'] = summary.get('abnormal_tests', 0) + 1
        else:
            summary['normal_tests'] = summary.get('normal_tests', 0) + 1

        if result.model_id not in summary.get('models', {}):
            summary['models'][result.model_id] = {
                'name': result.model_name,
                'total_tokens': 0,
                'total_ttft_ms': 0,
                'test_count': 0,
                'success_count': 0,
                'abnormal_count': 0,
                'normal_count': 0
            }

        model_stats = summary['models'][result.model_id]
        model_stats['test_count'] += 1
        if result.success:
            model_stats['success_count'] += 1
            model_stats['total_tokens'] += result.output_tokens
            model_stats['total_ttft_ms'] += result.ttft_ms
            if result.is_abnormal:
                model_stats['abnormal_count'] += 1
            else:
                model_stats['normal_count'] += 1

        summary['last_updated'] = datetime.now().isoformat()

        with open(self.summary_file, 'w') as f:
            json.dump(summary, f, indent=2)

    def finalize(self):
        try:
            with open(self.summary_file, 'r') as f:
                summary = json.load(f)
            summary['status'] = 'completed'
            summary['end_time'] = datetime.now().isoformat()
            with open(self.summary_file, 'w') as f:
                json.dump(summary, f, indent=2)
        except:
            pass

    def get_results(self) -> List[Dict]:
        """获取所有结果（用于测试）"""
        results = []
        if self.results_file.exists():
            with open(self.results_file, 'r') as f:
                for line in f:
                    if line.strip():
                        results.append(json.loads(line))
        return results


# ============================================================================
# API 调用
# ============================================================================

class ModelCaller:
    """模型调用器"""

    def __init__(self, custom_providers: Dict = None):
        self.timeout = 120
        self.providers = {**PROVIDERS, **(custom_providers or {})}
        self._load_api_keys()

    def _load_api_keys(self):
        self.api_keys = {}
        for provider, config in self.providers.items():
            key = os.getenv(config.get('env_key', ''), '')
            if key:
                self.api_keys[provider] = key

    def set_api_key(self, provider: str, key: str):
        """设置 API Key（用于测试）"""
        self.api_keys[provider] = key

    async def call_stream(
        self,
        model_id: str,
        messages: List[Dict],
        temperature: float = 0.7,
        max_tokens: int = 1024
    ) -> Tuple[float, float, float, int, bool, str]:
        """流式调用模型"""
        provider = self._get_provider(model_id)
        model_name = self._get_model_name(model_id)
        api_key = self.api_keys.get(provider, "")

        if not api_key:
            return 0, 0, 0, 0, False, f"API Key not found for provider: {provider}"

        if provider not in self.providers:
            return 0, 0, 0, 0, False, f"Unknown provider: {provider}"

        provider_config = self.providers[provider]
        t_request = time.time()
        t_first = None
        t_last = None
        output_tokens = 0

        try:
            if provider_config["api_type"] == "openai":
                ttft, e2e, gen, tokens, success, error = await self._call_openai_stream(
                    provider_config, api_key, model_name, messages, temperature, max_tokens
                )
            elif provider_config["api_type"] == "anthropic":
                ttft, e2e, gen, tokens, success, error = await self._call_anthropic_stream(
                    provider_config, api_key, model_name, messages, temperature, max_tokens
                )
            else:
                return 0, 0, 0, 0, False, f"Unknown API type: {provider_config['api_type']}"

            return ttft, e2e, gen, tokens, success, error

        except asyncio.TimeoutError:
            return 0, 0, 0, 0, False, "Request timeout"
        except Exception as e:
            return 0, 0, 0, 0, False, str(e)

    async def _call_openai_stream(
        self, provider_config: Dict, api_key: str, model: str,
        messages: List[Dict], temperature: float, max_tokens: int
    ) -> Tuple[float, float, float, int, bool, str]:
        url = f"{provider_config['base_url']}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }

        # 使用 perf_counter 获得更高精度（秒级浮点数）
        t_request = time.perf_counter()
        t_first = None
        t_last = None
        full_content = ""  # 收集完整内容用于 token 计数

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, headers=headers, json=payload,
                timeout=aiohttp.ClientTimeout(total=self.timeout)
            ) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return 0, 0, 0, 0, False, f"HTTP {resp.status}: {error[:100]}"

                async for line in resp.content:
                    line = line.decode('utf-8').strip()
                    if not line or line == 'data: [DONE]':
                        continue
                    if line.startswith('data: '):
                        try:
                            chunk = json.loads(line[6:])
                            if 'choices' in chunk and chunk['choices']:
                                delta = chunk['choices'][0].get('delta', {})
                                content = delta.get('content', '')
                                if content:
                                    if t_first is None:
                                        t_first = time.perf_counter()
                                    t_last = time.perf_counter()
                                    full_content += content  # 收集内容
                        except:
                            continue

        # 如果没有收到任何 content，使用 t_request 作为基准
        if t_first is None:
            t_first = t_request
        if t_last is None:
            t_last = t_first

        # 转为毫秒（保留 3 位小数）
        ttft = round((t_first - t_request) * 1000, 3)
        e2e = round((t_last - t_request) * 1000, 3)
        gen = round((t_last - t_first) * 1000, 3)

        # 使用 tiktoken 精确计算 token 数
        output_tokens = count_tokens(full_content, model)

        return ttft, e2e, gen, output_tokens, True, ""

    async def _call_anthropic_stream(
        self, provider_config: Dict, api_key: str, model: str,
        messages: List[Dict], temperature: float, max_tokens: int
    ) -> Tuple[float, float, float, int, bool, str]:
        url = f"{provider_config['base_url']}/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "anthropic-version": "2023-06-01"
        }
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": True
        }

        t_request = time.time()
        t_first = None
        t_last = None
        full_content = ""  # 收集完整内容用于 token 计数

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, headers=headers, json=payload,
                timeout=aiohttp.ClientTimeout(total=self.timeout)
            ) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return 0, 0, 0, 0, False, f"HTTP {resp.status}: {error[:100]}"

                async for line in resp.content:
                    line = line.decode('utf-8').strip()
                    if not line or not line.startswith('data: '):
                        continue
                    try:
                        event = json.loads(line[6:])
                        if event.get('type') == 'content_block_delta':
                            delta = event.get('delta', {})
                            # Handle both text_delta (normal responses) and thinking_delta (reasoning models like MiniMax-M2)
                            content = delta.get('text', '') or delta.get('thinking', '')
                            if content:
                                if t_first is None:
                                    t_first = time.time()
                                t_last = time.time()
                                full_content += content  # 收集内容
                    except:
                        continue

        if t_first is None:
            t_first = time.time()
        if t_last is None:
            t_last = time.time()

        ttft = (t_first - t_request) * 1000
        e2e = (t_last - t_request) * 1000
        gen = (t_last - t_first) * 1000

        # 使用 tiktoken 精确计算 token 数（Anthropic 模型也使用 cl100k_base）
        output_tokens = count_tokens(full_content, model)

        return ttft, e2e, gen, output_tokens, True, ""

    def _get_provider(self, model_id: str) -> str:
        return model_id.split('/')[0]

    def _get_model_name(self, model_id: str) -> str:
        return model_id.split('/')[-1]


# ============================================================================
# 测试执行器
# ============================================================================

class BenchmarkRunner:
    """基准测试执行器 - 支持模型间并行，模型内串行"""

    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.base_dir = self.config_path.parent
        self._load_config()

        self.caller = ModelCaller()
        self.results_dir: Optional[Path] = None
        self.result_writer: Optional[ResultWriter] = None
        self.progress: Optional[ProgressTracker] = None

    def _load_config(self):
        with open(self.config_path, 'r') as f:
            self.config = yaml.safe_load(f)

    def get_templates(self, level: str) -> List[Dict]:
        template_path = self.base_dir / 'templates' / f'{level}.json'
        with open(template_path, 'r') as f:
            return json.load(f)

    def setup_results_dir(self, results_dir: Path = None):
        """设置结果目录（用于测试）"""
        if results_dir:
            self.results_dir = results_dir
        else:
            # 优先使用 config 中的 output.results_dir
            output_config = self.config.get('output', {})
            configured_results_dir = output_config.get('results_dir')
            if configured_results_dir:
                self.results_dir = Path(configured_results_dir)
            else:
                self.results_dir = self.base_dir / 'results' / datetime.now().strftime('%Y-%m-%d_%H%M%S')

        self.result_writer = ResultWriter(self.results_dir)
        self.progress = ProgressTracker(self.results_dir / 'progress.json')

    async def run_single_test(
        self,
        model: Dict,
        template: Dict,
        level: str,
        round_num: int
    ) -> Optional[TestResult]:
        """运行单次测试"""
        model_id = model['id']
        model_name = model['name']
        template_id = template['id']

        # 检查是否已完成
        test_key = self.progress.get_test_key(model_id, template_id, level, round_num)
        if self.progress.is_completed(test_key):
            print(f"  [跳过] {model_name} - {level} - {template_id} - R{round_num} (已完成)")
            return None

        # 处理 prompt
        messages = []
        for msg in template['messages']:
            content = msg['content']
            content = content.replace('{{random}}', str(uuid.uuid4())[:8])
            content = content.replace('{{timestamp}}', datetime.now().isoformat())
            messages.append({'role': msg['role'], 'content': content})

        # 调用模型
        model_params = self.config.get('model_params', {})
        temperature = model_params.get('temperature', 0.7)

        # 使用按难度级别的 max_tokens 限制
        max_tokens_by_level = model_params.get('max_tokens_by_level', {})
        max_tokens = max_tokens_by_level.get(level, model_params.get('max_tokens', 1024))

        print(f"  [测试] {model_name} - {level} - {template_id} - R{round_num} ... ", end='', flush=True)

        ttft_ms, e2e_ms, gen_time_ms, tokens, success, error = await self.caller.call_stream(
            model_id, messages, temperature, max_tokens
        )

        # 计算指标
        # TPS: tokens / 秒
        # 注意：
        # 1. gen_time_ms < 1ms 时精度不足，TPS=0
        # 2. 设置上限 500 tokens/s，避免极小 gen_time 导致 TPS 溢出
        if gen_time_ms < 1.0 or tokens <= 0:
            user_tps = 0.0
        elif tokens > 0:
            raw_tps = tokens / (gen_time_ms / 1000)
            user_tps = min(raw_tps, 500.0)  # 上限 500 tokens/s
        else:
            user_tps = 0.0

        # TPOT: ms/token - 使用 max(tokens-1, 1) 避免除零
        tpot_ms = gen_time_ms / max(tokens - 1, 1) if tokens > 0 else 0.0

        result = TestResult(
            model_id=model_id,
            model_name=model_name,
            template_id=template_id,
            level=level,
            round_num=round_num,
            timestamp=datetime.now().isoformat(),
            ttft_ms=ttft_ms,
            e2e_latency_ms=e2e_ms,
            generation_time_ms=gen_time_ms,
            output_tokens=tokens,
            user_tps=user_tps,
            tpot_ms=tpot_ms,
            success=success,
            error_message=error
        )

        # 判定是否异常
        result.is_abnormal = is_abnormal(result) if success else False

        # 实时写入结果
        self.result_writer.append_result(result)
        self.progress.mark_completed(test_key)

        if success:
            print(f"✓ TTFT={ttft_ms:.0f}ms, e2e={e2e_ms:.0f}ms, tokens={tokens}, TPS={user_tps:.1f}")
        else:
            print(f"✗ {error[:50]}")

        return result

    async def run_model_tests(self, model: Dict) -> List[TestResult]:
        """
        运行单个模型的所有测试（串行）
        这是模型内部的测试，必须串行执行
        """
        model_id = model['id']
        model_name = model['name']

        test_params = self.config.get('test_params', {})
        levels = test_params.get('levels', ['low', 'medium', 'high'])
        rounds = test_params.get('rounds_per_level', 3)

        results = []
        print(f"\n[{model_name}] 开始测试...")

        # 获取 RPM 保护间隔配置
        delays = test_params.get('delays', {})
        request_delay = delays.get('request_delay', 0)  # 请求间隔（秒）
        round_delay = delays.get('round_delay', 0)      # 轮次间隔（秒）

        # 模型内部串行执行
        for level in levels:
            templates = self.get_templates(level)
            for template in templates:
                for round_num in range(1, rounds + 1):
                    result = await self.run_single_test(model, template, level, round_num)
                    if result:
                        results.append(result)

                    # 添加请求间隔（每次 API 调用后等待）
                    if request_delay > 0:
                        await asyncio.sleep(request_delay)

                    # 添加轮次间隔（每轮测试后等待）
                    if round_delay > 0 and round_num < rounds:
                        await asyncio.sleep(round_delay)

        print(f"[{model_name}] 完成! 共 {len(results)} 个测试")
        return results

    async def run_all_tests(self, models: List[Dict] = None, parallel: bool = True):
        """
        运行所有测试

        Args:
            models: 要测试的模型列表
            parallel: 是否模型间并行（默认True）
        """
        if models is None:
            models = self.config.get('models', [])

        # 设置结果目录
        if self.results_dir is None:
            self.setup_results_dir()

        test_params = self.config.get('test_params', {})
        levels = test_params.get('levels', ['low', 'medium', 'high'])
        rounds = test_params.get('rounds_per_level', 3)

        # 计算总测试数
        total_tests = len(models) * sum(len(self.get_templates(level)) for level in levels) * rounds

        print("=" * 60)
        print("模型基准测试 v3.1 (模型间并行 + 实时写入)")
        print("=" * 60)
        print(f"测试模型: {len(models)} 个")
        print(f"并行模式: {'模型间并行' if parallel else '完全串行'}")
        print(f"测试轮次: {rounds} × {len(levels)} 级别")
        print(f"总测试数: {total_tests}")
        print(f"结果目录: {self.results_dir}")
        print("=" * 60)

        start_time = time.time()

        if parallel:
            # 模型间并行，模型内串行
            tasks = [self.run_model_tests(model) for model in models]
            all_results = await asyncio.gather(*tasks)
        else:
            # 完全串行
            all_results = []
            for model in models:
                results = await self.run_model_tests(model)
                all_results.append(results)

        end_time = time.time()

        self.result_writer.finalize()

        # 统计结果
        total_completed = sum(len(r) for r in all_results)
        total_success = sum(1 for r in all_results for x in r if x.success)

        print(f"\n{'=' * 60}")
        print(f"测试完成!")
        print(f"总耗时: {end_time - start_time:.1f} 秒")
        print(f"完成测试: {total_completed}")
        print(f"成功: {total_success}, 失败: {total_completed - total_success}")
        print(f"结果保存在: {self.results_dir}")
        print("=" * 60)

        return all_results


# ============================================================================
# 主函数
# ============================================================================

async def main():
    parser = argparse.ArgumentParser(description='模型基准测试 v3.1')
    parser.add_argument('--config', '-c', default='config.yaml', help='配置文件')
    parser.add_argument('--models', '-m', nargs='+', help='指定模型')
    parser.add_argument('--list-models', '-l', action='store_true', help='列出模型')
    parser.add_argument('--serial', action='store_true', help='完全串行模式（默认并行）')
    parser.add_argument('--resume', '-r', type=str, help='恢复指定目录的测试')

    args = parser.parse_args()

    config_path = Path(__file__).parent / args.config
    runner = BenchmarkRunner(str(config_path))

    if args.list_models:
        print("可用模型:")
        for model in runner.config.get('models', []):
            print(f"  - {model['id']} ({model['name']})")
        return

    models = runner.config.get('models', [])
    if args.models:
        models = [m for m in models if m['id'] in args.models]
        if not models:
            print(f"错误: 未找到模型 {args.models}")
            return

    await runner.run_all_tests(models, parallel=not args.serial)


if __name__ == '__main__':
    asyncio.run(main())
