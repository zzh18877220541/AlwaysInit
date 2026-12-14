# 跨模型协作协议（Gemini 4 Neon ↔ GPT-6.3 Astra）

本文件是跨模型委派、等待回收与子代理复用的**唯一出处**。[GEMINI.md](../../GEMINI.md)、[codex.md](codex.md) 只写各自模型的行为纠偏并链接到这里；L3 审查的视角选配与模型路由见 [loop-review.md](../../.agents/skills/review/references/loop-review.md)；「执行者 ≠ 审计者」最低红线见 [independent-review.md](../independent-review.md)。

---

## 1. 角色与标识

| 模型 | `providerInstanceId` / `model` | effort 参数 | 长板 | 短板 |
| --- | --- | --- | --- | --- |
| **Astra**（审计 / 红队 / 方案把关） | `codex` / `gpt-6.3-astra` | `reasoningEffort` | 调研深入、防御性强，善抓隐含假设与边界死角 | 贵且慢；直接问「能不能做」易全盘否定；易滥开子代理、`sleep` 空等 |
| **Neon**（执行 / 起草） | `antigravity` / `gemini-4-neon` | `thought_level` | 表达清晰、实现与验证快、额度充足 | 防御性弱，易自信同意方案、漏掉冷门边界 |

- **总负责人**：用户默认与 Astra 对话，Astra 是主力；Neon 主要作为被委派的执行者。谁承接用户当前对话，谁就统一整合、验证与交付（用户直接与 Neon 对话时由 Neon 负责）；子任务只向它汇报。
- **单跳上限**：跨模型委派最大深度 = 1。每个派发 Prompt 必须写明「你是被委托的子执行者/审查者，严禁再调用 `delegate_task` 或启动任何下级子代理」。

---

## 2. 何时委派

### 2.1 Neon → Astra

| 场景 | 条件 | 动作 |
| --- | --- | --- |
| **可行性红队** | 跨模块设计、公共契约变更、核心训练/仿真链路或高返工方案，准备回答「可行」前 | 派 Astra 只读拷问，合并「原方案 + 风险清单 + 修正结论」后再答复 |
| **L3 独立审查** | Tier 2/3 改动过 L1 + L2 后 | 按 [loop-review.md](../../.agents/skills/review/references/loop-review.md) 把 `Lens A / D`（及核心热路径 `Lens C`）派给 Astra |
| **排障卡壳** | 同一 Bug 或性能瓶颈连改 2 轮仍未定位根因 | 停止盲试，打包现象、日志与关键路径交 Astra 只读诊断，Neon 据结论修复验证 |

### 2.2 Astra → Neon

- **讨论阶段不委派**：用户在提问、讨论问题或评估方案时，Astra 自己读代码、查资料并直接回答，**不派 Neon 做任何事**，只读调研再多也自己做。要跑实验或大量实现才能回答时，先说明要做什么、预计多久，由用户决定。只有用户明确确认方案、进入实现后，才按下表外包。

| 场景 | 条件 | 动作 |
| --- | --- | --- |
| **实现外包** | 方案敲定后进入多文件编码、批量重构、补单测或跑完整 L1/L2/L4 链路 | Astra 写精确规格与验收命令派给 Neon；完成后 Astra 做规格终审，**规格终审不能替代独立 Review** |
| **长文 / `human/` 简版** | 需要面向人的长篇讲解或简版 | Neon 起草，Astra 复核事实与边界 |

- **实现阶段的自做例外**：改动总量 ≤ 200 行（新增 + 修改）、涉及 ≤ 3 个文件且不改公共契约的改动，以及纯只读调研，Astra 直接自做，不委派。此例外只针对实现外包，不豁免 L3 审查按 loop-review 派给 Neon 的视角。用户明确发起的只读专项审计不算讨论阶段，按 review Skill 分片派发，各分片的模型路由同 loop-review §1.1。委派要经过「写规格 → 派发 → 等实现 → 回读验收」四步串行，小改动自做更快。

---

## 3. 怎么派发

- **会话首次核验**：首次委派前按可用入口各调 1 次 `orchestrator_capabilities`，禁止无限重试。目标模型因截断未列出（有 `omittedModels`）时，允许再做 1 次定向检索，区分「未列出」与「不可用」。
  - **Antigravity 入口顺序**：先 `call_mcp_tool(ServerName="t3-code", ToolName="...")`（Lazy MCP），无 MCP 但有 `T3_ACP_MCP_NODE` 时走 `acp-mcp-call`。严禁因顶层工具表不可见而跳过核验，严禁用原生 `invoke_subagent` 冒充 Astra。
- **显式传 effort**（`target.options`，否则子任务继承父线程档位）：
  - Astra：默认 `reasoningEffort: "high"`（含 L3 审查）；可行性红队、卡壳根因诊断用 `max`；`ultra` / `persistent` 仅在用户明确要求时使用（`persistent` 会注入 24 小时预算并要求持续自我加码）。
  - Neon：`thought_level` 用默认 `high`；纯机械改动或起草可降为 `medium`。
- **显式降级（仅 3 种情况）**：① 调用入口全部缺失；② 核验确认目标 Provider / 模型不可用；③ `delegate_task` 实际派发报错。此时立即停止重试并降级，严禁静默换成其他未约定模型。L3 优先降级为本机原生独立只读子代理并在回执注明实际模型与原因；原生子代理也不可用时按 [independent-review.md](../independent-review.md) 标 `Unavailable`；非 L3 场景注明已降级为单模型执行。

---

## 4. 派发之后：等待与回收

子任务完成时，T3 会把完成通知作为一条新消息投递给父线程，**父线程空闲时会自动开启新 turn 处理**，结束 turn 不会丢结果。

- **先并行干活**：派发后立即做自己能做的部分（读上下游、准备验收清单、跑不冲突的测试），不要干等。
- **无事可做就结束 turn**：回复写明「已派发 `<taskId>` / 目标 / 待验收项」，把对话交还用户，等完成通知自动唤醒。**禁止用 `sleep` 占住 turn 等结果**：占住期间用户无法插话（2026-12-13 实测 Astra 155 次 `sleep` 共占住 turn 135 分钟）。
- **短任务可阻塞**：预期 ≤ 45 秒的委派用 `mode:"wait"` + `timeoutMs:45000`（工具上限 45 秒，超时不取消子任务）。
- **禁止轮询**：不做 `sleep` → `task_status` 循环。
- **一次派齐**：相互独立的任务或审查视角在同一轮并行派发，不逐个串行等待（并发槽位不足时可分批，在回执留痕）。
- **回收核对**：终态（`completed` / `failed` / `cancelled`）；实际执行模型（`executedModel` 与目标不一致须在回执披露）；只读审查前后有无异常写入（跨 Provider 只能行为只读，核查方式见 [independent-review.md](../independent-review.md) 第 1 条）。

---

## 5. 子代理复用（Prompt Cache）

每新开一个子代理都要重读仓库和规则，缓存无法命中。

- **默认复用**：后续任务与已有子代理**串行、同仓库/模块/主题**时，必须发回原线程续做：
  - 跨模型子线程：`t3_thread_send`（`threadId` 取 `task_status` 返回的 `childThreadId`；子线程已结束时会以原上下文开新任务并返回新 `taskId`）。Antigravity 下它不在直连工具表里：先 `call_mcp_tool(ServerName="t3-code", ToolName="tool_search")` 查到它，再经 `ToolName="tool_call"` 传 `{name:"t3_thread_send", arguments:{...}}` 调用；
  - Codex 原生子代理：`followup_task`（目标空闲时会触发新 turn；`send_message` 只投递消息、不触发 turn）；
  - Antigravity 原生子代理：`send_message`（可唤醒空闲子代理并下发新指令）。
- **只在以下情况新建**：① 任务真正并行且相互独立；② 切换到无关仓库，或原线程上下文已明显污染。
- **审查不复用（例外）**：L3 每一轮的每个视角都新建 Reviewer 会话，Prompt 逐字沿用 Round 1，不得透露上一轮的结果或修复（见 [loop-review.md §2](../../.agents/skills/review/references/loop-review.md) 第 5 条）。实现/调研线程也严禁兼任 Reviewer。

---

## 6. 提问法与 Prompt 骨架

- **问 Astra**：不空问「能不能做」，改问「假设必须达成 X，按此方案会在哪几个具体位置失效？每条要成立的最小前提是什么？」。`Blocking / High` 须附 `File:Line` 与触发路径，无实证的担忧标 `Suspected` 或 `Low`。
- **约束 Neon**：拍板架构、改公共接口、宣称 Bug 根治或证伪 `Suspected`，只认实跑证据或 Astra 反方核验。
- **僵持**：双方在架构或方案上僵持时记为 `Disputed`，列出双方证据交用户裁决。L3 审查中的分歧按 [loop-review.md §3](../../.agents/skills/review/references/loop-review.md) 处理（作者的证伪证据直接采信）。
- **Neon → Astra（只读红队 / 诊断）**：`你是独立只读审查者（严禁修改文件、严禁再调用 delegate_task 或启动下级子代理）。工作树绝对路径：<abs_path>；范围：<files/refs>；目标与方案摘要：<要审视的目标与方案>。请回答：① 假设必须达成目标，最可能在哪些位置（File:Line + 触发路径）失效？② 最小成立前提是什么？③ 缺乏证据的担忧标 Suspected。`
- **Astra → Neon（规格实现）**：`你是本次任务执行者（严禁再调用 delegate_task 或启动下级子代理）。工作树绝对路径：<abs_path>；目标：<一句话>；涉及文件：<清单>；边界约束：<清单>；必跑验收命令：<L1/L2 命令>。只在给定工作树内改动，不提交、不新开 worktree，独立审查由派发方负责。完成后返回改动摘要、命令输出与任何偏差。`
- **L3 审查派发骨架**：见 [loop-review.md §2](../../.agents/skills/review/references/loop-review.md)。
