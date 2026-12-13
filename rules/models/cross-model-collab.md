# 跨模型双向互补协作协议（Gemini 4 Neon ↔ GPT-6.3 Astra）

本协议为 AlwaysInit 跨模型协作的单一事实来源，供 [GEMINI.md](../../GEMINI.md)、[codex.md](codex.md) 与 [L3 Loop Review](../../.agents/skills/review/references/loop-review.md) 共同引用。目标：**让每个模型在自然工作流中主动识别自身短板，通过跨 Provider 委派调用对方能力补位**。

---

## 1. 精确模型标识与环境前提（T3 Code）

| 角色定位 | `providerInstanceId` | `model` | 核心长板 | 典型短板 |
| --- | --- | --- | --- | --- |
| **执行 / 沟通主驾（Neon）** | `antigravity` | `gemini-4-neon` | 沟通顺滑、表达清晰、实现与验证快、额度充足 | 防御性偏弱，易自信同意方案、漏掉冷门边界 |
| **审计 / 红队闸门（Astra）** | `codex` | `gpt-6.3-astra` | 调研深入、防御性强、极擅长抓隐含假设与边界死角 | 偏贵；直接问“能不能做”时易因谨慎给出全盘否定 |

- **派发前核验与有限尝试**：每个会话首次跨模型委派前，按可用入口依次各核验 1 次 `orchestrator_capabilities`（禁止无条件死循环重试），确认目标 `providerInstanceId` 与 `model` 可用后再通过 `delegate_task`（传入 `target: {"providerInstanceId": "...", "model": "..."}`）派发。
  - **Antigravity (`gemini-4-neon`) 入口顺序**：优先 `call_mcp_tool(ServerName="t3-code", ToolName="...")`（Lazy MCP 工具）；若无 MCP 但存在 `T3_ACP_MCP_NODE` 则走 `acp-mcp-call`。**严禁因顶层工具列表未直接声明就跳过核验，严禁用原生 `invoke_subagent` 冒充 `gpt-6.3-astra`**。
- **显式降级（合法退出条件）**：当①可用调用入口全部缺失、② `orchestrator_capabilities` 核验目标 Provider / 模型不可用、或③ `delegate_task` 实际派发报错失败时，立即停止重试并降级，且**严禁静默切换为其他未约定模型**。L3 审查优先降级为**本机原生独立只读子代理**并在回执中显式注明实际模型与降级原因；若连独立子代理也不可用，按 [review/SKILL.md](../../.agents/skills/review/SKILL.md) 显式声明未执行独立子代理 Review；非 L3 场景（如方案红队/实现外包）则在回复中注明已降级为单模型执行。

---

## 2. 双向自调用触发矩阵

### 2.1 `gemini-4-neon` → 主动调用 `gpt-6.3-astra`

| 触发场景 | 具体条件 | 委派动作 |
| --- | --- | --- |
| **架构 / 可行性反方红队** | 用户询问方案/架构是否可行，且涉及跨模块设计、公共契约变更、核心训练/仿真链路或高返工成本，Neon 准备给出肯定结论前 | 派发 `codex / gpt-6.3-astra`（只读）做可行性拷问，合并「原方案 + Astra 风险清单 + 修正结论」后再答复 |
| **L3 独立只读 Review** | Tier 2 / Tier 3 代码改动通过 L1 + L2 后 | 按 [loop-review.md](../../.agents/skills/review/references/loop-review.md) 将 `Lens A / D`（及核心热路径 `Lens C`、关键复审）派给 `gpt-6.3-astra` |
| **排障 2 轮卡壳熔断** | 同一 Bug 或性能瓶颈连改 2 轮仍未定位根因 | 暂停盲试，打包复现现象、日志与关键路径交由 `gpt-6.3-astra` 只读根因诊断，拿到结论后由 Neon 修复验证 |

### 2.2 `gpt-6.3-astra` → 主动调用 `gemini-4-neon`

| 触发场景 | 具体条件 | 委派动作 |
| --- | --- | --- |
| **商定方案后的实现外包** | 与用户敲定架构或根因后进入多文件编码、批量重构、补回归单测或跑完整 L1/L2/L4 链路 | Astra 写出精确规格（目标文件、边界约束、必跑验证命令、避坑清单），委派 `antigravity / gemini-4-neon` 实施与自测；完成后由 **Astra 亲自通读完整模块终审验收**（仅 **Tier 2 且终审过程 Astra 未直接改代码** 时，按 `Lens A` 审查卡出账并在回执注明 `Astra 规格终审 / Neon 实现`；**Tier 3、跨模块架构变更或 Astra 亲自改了代码** 严禁豁免，须补派独立只读 Reviewer） |
| **长篇说明 / `human/` 简版** | 需要产出面向人读的 `human/` 简版或清晰长文讲解 | 委派 `gemini-4-neon` 起草，Astra 复核关键事实与技术边界 |

- **Astra 自做例外**：单文件小修（≤ 30 行）、纯只读调研/审计，直接由 `gpt-6.3-astra` 自行完成，不强行外包。

---

## 3. 三条防翻车护栏（硬约束）

1. **单跳硬上限（禁止套娃）**：跨模型 `delegate_task` **最大深度 = 1**。每次派发 Prompt 必须明文写明：「你是被委托的子执行者/审查者，严禁再调用 `delegate_task` 或拉起任何下级子代理」，杜绝 `Neon → Astra → Neon` 无限乒乓。
2. **主从单一交付与 `Disputed` 出口**：谁承接用户当前对话，谁就是总负责人（Orchestrator），统一整合验证并交付；若双方在架构或 Review 结论上僵持，按 [loop-review.md](../../.agents/skills/review/references/loop-review.md) 记为 `Disputed`，列出双方客观证据交由用户裁决。
3. **防过度防御 / 防过度乐观提问法**：
   - **问 Astra**：不空泛问“能不能做”，改问「**假设必须达成 X，按此方案落地会在哪几个具体位置失效？每条若要成立，最小前置条件是什么？**」；Review 中标 `Blocking / High` 须附 `File:Line` 与具体触发路径，纯理论担忧标 `Suspected` 或 `Low`。
   - **约束 Neon**：架构拍板、改公共接口、宣称 Bug 根治或证伪 `Suspected`，只认实跑证据或 Astra 反方核验，不凭口头自信直接定案。

---

## 4. 标准委派 Prompt 骨架

- **Neon → Astra（方案红队 / 根因诊断，只读）**：
  > 你是独立只读审查者（严禁修改文件、严禁再调用 `delegate_task` 或启动任何下级子代理）。请基于仓库现状审视以下方案/问题：`<目标与方案摘要>`。请回答：① 假设必须达成该目标，最可能在哪些具体位置（附 `File:Line` 与触发路径）失效？② 每项风险若要绕过，最小成立前提是什么？③ 哪些担忧目前缺乏证据（标 `Suspected`）？
- **Astra → Neon（规格驱动实现）**：
  > 你是本次任务的执行者（严禁再调用 `delegate_task` 或启动任何下级子代理）。请严格按以下规格实施改动并自测：目标 `<一句话>`；涉及文件 `<清单>`；必须守住的边界与约束 `<清单>`；必跑验收命令 `<L1/L2 命令>`。完成后返回改动摘要、实际命令输出与任何发现的边界偏差，由我进行终审验收。
