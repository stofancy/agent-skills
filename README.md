# Agent Skills

按需安装的个人技能集。点击技能名可查看使用说明和依赖。

| 技能 | 用途 |
| --- | --- |
| [fdm-model](skills/fdm-model/SKILL.md) | 设计适合 FDM 打印的零件，检查悬空、装配公差和 STL 网格。附 Blender 脚本。 |
| [bambu-print](skills/bambu-print/SKILL.md) | 用 Windows 版 Bambu Studio 为拓竹 P2S 切片。设备查询和打印另需 Ubuntu WSL 与 [bambuprint](https://github.com/stofancy/bambuprint/tree/fix/ams-filament-id-tiebreak)。 |
| [local-video-render](skills/local-video-render/SKILL.md) | 在本地渲染三维动画，编码并检查 MP4。附 ModernGL 鲸跃示例。 |
| [media-gen](skills/media-gen/SKILL.md) | 用 LiteLLM 或 MiniMax 生成素材，用 FFmpeg 和 Python 处理透明背景、循环和多镜头拼接。 |
| [tech-doc-writing](skills/tech-doc-writing/SKILL.md) | 撰写或评审技术文档，核对事实、梳理结构，并从目标读者的角度检查可读性。 |
| [code-review-flow](skills/code-review-flow/SKILL.md) | 梳理 PR 的变更和风险，给出有证据的评审意见，可导出 HTML 或 PNG。 |
| [deploy-preflight](skills/deploy-preflight/SKILL.md) | 检查部署条件、SSH 连接和备份，规划可回退的上线验证。 |
| [llm-latency-benchmark](skills/llm-latency-benchmark/SKILL.md) | 用相同题集比较模型的首个响应片段延迟、生成速度和总耗时，输出图表与报告。 |
| [zcode-session-rename](skills/zcode-session-rename/SKILL.md) | 按会话 ID 修改 Linux 版 ZCode 3.16.3 的本地会话标题，支持预演。 |
| [feishu-im-send](skills/feishu-im-send/SKILL.md) | 用 Lark CLI 预览消息、核对身份和收件人，经确认后发送。 |
| [results-first-persona](skills/results-first-persona/SKILL.md) | 撰写结论在前、行动明确的协作消息。 |
| [searxng-web-search](skills/searxng-web-search/SKILL.md) | 通过 SearXNG CLI 搜索网页，选择引擎、翻页和去重。 |
| [searxng-web-read](skills/searxng-web-read/SKILL.md) | 提取公开网页的可读正文。 |
| [searxng-web-source-evaluation](skills/searxng-web-source-evaluation/SKILL.md) | 检查来源权威性、时效性和证据质量。 |
| [searxng-web-research](skills/searxng-web-research/SKILL.md) | 组合多次检索，交叉核对不同来源并撰写带引用的调研结果。 |
| [skill-governance](skills/skill-governance/SKILL.md) | 审查技能的职责、触发条件、引用和执行权限。 |
| [team-lead](skills/team-lead/SKILL.md) | 在明确要求多代理协作时，拆分任务、分配工作和验收结果。 |

## 安装

将 `skills/` 下需要的整个目录复制或链接到所用工具的技能目录。例如，安装 `fdm-model` 时，保留同目录下的 `SKILL.md`、`references/`、`agents/` 和 `scripts/`。

## 配置与安全

- 不提交 token、Cookie、API key、用户/群组 ID、profile 名、私有地址或本地运行记录。
- **提交前跑 `scripts/leak-check.sh`**（`scripts/leak-check.sh <rev>` 可检查某个提交）：命中组织/项目标识、内部服务名、本地绝对路径、私有知识库路径、真实工单号与测试计数、凭据与身份中任意一条即失败。先改写成通用表述或占位符，再提交。
- `feishu-im-send` 的 profile、身份和收件人需由使用者在安全配置中维护，并在执行时显式提供。
- SearXNG Skill 的 `.searxng-cli.json` 使用占位 package 名；替换为你的 CLI 包或按你的运行时规范删除该元数据。
- `team-lead` 仅保留 harness 中立的控制面；组织专用模型路由和外部执行器适配器不随仓库发布。

## 许可证

本仓库中原创内容采用 [MIT License](LICENSE)。外部工具、服务和品牌名称归其各自权利人所有。

`code-review-flow` 内嵌 Noto Sans SC 子集（常用汉字，© 2014-2021 Adobe，SIL Open Font License 1.1），许可全文见 [OFL.txt](skills/code-review-flow/assets/OFL.txt)。
