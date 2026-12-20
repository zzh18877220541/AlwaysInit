# Gemini / Neon（工作区补充）

先遵守 [AGENTS.md](AGENTS.md) 与全局 `~/.gemini/GEMINI.md`。

- **代码改动审查**：仅本任务实际改动可执行代码时，按 [review Skill](.agents/skills/review/SKILL.md) 执行分级验证；纯文档、配置参数与资产照常验证，免派审、免回执。
- **跨模型核验（Astra）**：按 [cross-model-collab.md](rules/models/cross-model-collab.md) 仅在高 ROI 场景（排障卡壳、高返工架构拍板、Tier 3 核心终审）按需调用，不把 Astra 当常规改动的必经安检门，严禁多轮拉扯空转。
- **审查硬上限**：Tier 1 免 L3；Tier 2 仅 1 轮；Tier 3 最多 2 轮。判断权归主 Agent，只修影响当前目标的真实阻塞，Medium/Low 与防御加固建议不触发新一轮；命中上限即自主收口并优先用真实运行（L4）验证。
