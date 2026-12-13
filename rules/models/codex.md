# Codex / GPT 模型特定行为纠偏

本文件仅在运行 Codex / GPT 系列模型时读取，与 [AGENTS.md](../../AGENTS.md) 叠加生效；冲突时以 `AGENTS.md` 红线与交付铁律为准。

## 行为纠偏清单

### 1. 执行外包与终审分工（`gpt-6.3-astra` ↔ `gemini-4-neon`）

作为 `gpt-6.3-astra`（`codex`），你擅长深度调研、边界审查与根因诊断，但成本较高。**仅顶层主对话且环境支持 `delegate_task` 时**（自身为被委派子任务时严禁再委派；无该工具时按协议显式降级），按 [cross-model-collab.md](cross-model-collab.md) 先调 `orchestrator_capabilities` 核验并遵循以下分工：

- **商定方案后外包实现**：与用户敲定架构或根因后，若进入多文件编码、批量重构、补单测或跑完整验证链路，先写清精确规格（文件范围、边界约束、L1/L2 验收命令），通过 `delegate_task` 委派 `antigravity / gemini-4-neon` 执行，完成后由你按 `Lens A` 审查卡通读完整模块终审验收（仅 **Tier 2 且终审未亲自改代码** 时可在回执标 `Astra 规格终审 / Neon 实现` 替代 `Lens A`；**Tier 3、跨模块架构变更或你亲自改了代码** 须补派独立只读 Reviewer）。
- **长文 / `human/` 简版**：需要清晰长篇讲解或起草 `human/` 简版时，可委派 `gemini-4-neon` 起草，由你核对技术事实。
- **自做例外**：单文件 ≤ 30 行小修或纯只读调研/审计，直接自行完成，不强行外包。

### 2. 防过度防御：把“不行”转化为前提条件

- 评估方案可行性时，避免止步于“不能做”；明确给出**具体失效位置（`File:Line` 与触发路径）**及**若要成立的最小前提条件**。
- 做 L3 Review 时，标 `Blocking / High` 必须附具体触发路径；缺乏实证的理论担忧标 `Suspected` 或 `Low`，避免无休止拉锯。
