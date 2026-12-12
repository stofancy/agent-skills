---
name: llm-latency-benchmark
description: 对比百炼和 MiniMax 模型的首个响应片段延迟、生成速度和端到端耗时。用相同的分级题集运行流式测试，按模型生成 Markdown 报告和对比图。适合模型选型、延迟排查和性能复测。
---

# 测量模型响应时间

## 准备测试

1. 将本技能复制到本次测试的独立目录，进入该目录。在当前 Python 环境安装 `aiohttp tiktoken pyyaml numpy matplotlib`。首次使用 tiktoken 可能下载词表。
2. 在 `config.yaml` 中设置 `models`。`id` 写成 `bailian/模型名` 或 `minimax-portal/模型名`，`name` 用于报告展示，`provider` 与前缀一致。两个入口分别使用百炼 Coding 和 MiniMax 的 Anthropic 兼容接口，地址见 `run_benchmark.py` 中的 `PROVIDERS`。核对实际可用模型和接口。
3. 仅通过环境变量提供相应的 `BAILIAN_API_KEY` 或 `MINIMAX_API_KEY`。运行 `python3 run_benchmark.py --list-models` 核对计划。
4. 按 `templates/` 中各难度的题目数、轮次和模型数计算请求量。每次请求都会发送题目并可能计费。先确认测试范围和费用，再运行。少量试测可选 `levels: [low]` 和 `rounds_per_level: 1`。

## 运行和出报告

```bash
python3 run_benchmark.py --serial
python3 report.py results -o results/report.md
```

使用相同的题集、轮次和输出上限比较模型。默认示例串行调用，去掉 `--serial` 可并行测试不同模型。测试会写入 `results/` 下的 `results.jsonl` 和 `summary.json`。新批次使用新的工作副本，避免混入旧结果。

先核对成功数、失败数、异常值和空响应。失败或没有输出的记录不能当作快速响应。检查 `report.md` 与 `chart.png`，列出每种难度的有效样本量和波动。

- TTFT 从发出请求计到收到首个非空内容片段。MiniMax 路径也统计推理片段。
- 端到端延迟计到最后一个内容片段，单位为毫秒。
- TPS 用本地分词计数除以生成秒数。缺少对应分词器时采用估算，脚本对结果设有每秒 500 token 的上限。极短响应和触及上限的结果需单独注明。
