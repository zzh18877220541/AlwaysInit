# 按主对话模型选择协作方式（GPT-6.3 Astra / Gemini 4 Neon）

本文件是模型分工、等待回收与子代理复用的**唯一出处**。[GEMINI.md](../../GEMINI.md)、[codex.md](codex.md) 只写各自模型的行为纠偏并链接到这里；L3 审查的视角选配与模型路由见 [loop-review.md](../../.agents/skills/review/references/loop-review.md)；「执行者 ≠ 审计者」最低红线见 [independent-review.md](../independent-review.md)。

---

## 1. 角色与标识

| 模型 | `providerInstanceId` / `model` | effort 参数 | 长板 | 短板 |
| --- | --- | --- | --- | --- |
| **Astra**（主导实现或受托审查） | `codex` / `gpt-6.3-astra` | `reasoningEffort` | 调研深入、防御性强，善抓隐含假设与边界死角 | 贵且慢；直接问「能不能做」易全盘否定；易滥开子代理、`sleep` 空等 |
| **Neon**（执行 / 起草） | `antigravity` / `gemini-4-neon` | `thought_level` | 表达清晰、实现与验证快、额度充足 | 防御性弱，易自信同意方案、漏掉冷门边界 |

- **按主对话分工**：以直接承接用户当前任务的顶层模型为准，由它整合、验证与交付。Astra 主导时走 §2.2，Neon 主导时走 §2.1。子任务只向派发方汇报，收到审查请求的 Astra 不接管 Neon 的任务。
- **单跳上限**：只有顶层主对话可以委派。每个派发 Prompt 必须写明「你是被委托的子执行者/审查者，严禁再调用 `delegate_task` 或启动任何下级子代理」。

---

## 2. 何时委派

### 2.1 Neon → Astra

| 场景 | 条件 | 动作 |
| --- | --- | --- |
| **可行性红队** | 跨模块设计、公共契约变更、核心训练/仿真链路或高返工方案，准备回答「可行」前 | 派 Astra 只读拷问，合并「原方案 + 风险清单 + 修正结论」后再答复 |
| **L3 独立审查** | Tier 2/3 改动过 L1 + L2 后 | 按 [loop-review.md](../../.agents/skills/review/references/loop-review.md) 把 `Lens A / D`（及核心热路径 `Lens C`）派给 Astra |
| **排障卡壳** | 同一 Bug 或性能瓶颈连改 2 轮仍未定位根因 | 停止盲试，打包现象、日志与关键路径交 Astra 只读诊断，Neon 据结论修复验证 |

### 2.2 Astra 主导（试行）

- **全程只用 Astra**：主对话自行完成调研、设计、实现、测试、返修和文档。任务规模、文件数和验证耗时均不触发外包。不得向 Neon 新派或续派任务，也不得将它用作降级路径。
- **讨论阶段**：提问、讨论和方案评估由主对话直接回答，不委派。需要新增实验或大量实现才能回答时，先说明范围和预计耗时，由用户决定。
- **独立审查**：需要 L3 时，按 [loop-review.md §1.1](../../.agents/skills/review/references/loop-review.md) 另开独立只读 Astra 会话。存量专项审计、各分片、复审和 L4 回归复审同样适用。

---

## 3. 怎么派发

- **T3 委派首次核验**：首次委派前按可用入口各调 1 次 `orchestrator_capabilities`，禁止无限重试。目标模型因截断未列出（有 `omittedModels`）时，允许再做 1 次定向检索，区分「未列出」与「不可用」。
  - **Antigravity 入口顺序**：先 `call_mcp_tool(ServerName="t3-code", ToolName="...")`（Lazy MCP），无 MCP 但有 `T3_ACP_MCP_NODE` 时走 `acp-mcp-call`。严禁因顶层工具表不可见而跳过核验，严禁用原生 `invoke_subagent` 冒充 Astra。
- **显式传 effort**（T3 用 `target.options`，原生审查用 `reasoning_effort`，避免继承主对话的高开销档位）：
  - Astra：默认 `reasoningEffort: "high"`（含 L3 审查）；可行性红队、卡壳根因诊断用 `max`；`ultra` / `persistent` 仅在用户明确要求时使用（`persistent` 会注入 24 小时预算并要求持续自我加码）。
  - Neon：`thought_level` 用默认 `high`；纯机械改动或起草可降为 `medium`。
- **显式降级（仅 3 种情况）**：① 调用入口全部缺失；② 核验确认目标 Provider / 模型不可用；③ `delegate_task` 实际派发报错。此时立即停止重试并降级，严禁静默换成其他未约定模型。L3 优先降级为符合主对话模型分工的本机原生独立只读子代理并在回执注明实际模型与原因；无符合条件的子代理时按 [independent-review.md](../independent-review.md) 标 `Unavailable`；非 L3 场景注明已降级为单模型执行。

---

## 4. 派发之后的等待与回收

T3 子任务的完成通知送达时，**父线程空闲时会自动开启新 turn 处理**，结束 turn 不会丢结果。

- **先并行干活**：派发后立即做自己能做的部分（读上下游、准备验收清单、跑不冲突的测试），不要干等。
- **T3 无事可做就结束 turn**：回复写明「已派发 `<taskId>` / 目标 / 待验收项」，把对话交还用户，等完成通知自动唤醒。**禁止用 `sleep` 占住 turn 等结果**：占住期间用户无法插话（2026-12-13 实测 Astra 155 次 `sleep` 共占住 turn 135 分钟）。
- **T3 短任务可阻塞**：预期 ≤ 45 秒的委派用 `mode:"wait"` + `timeoutMs:45000`（工具上限 45 秒，超时不取消子任务）。
- **禁止轮询**：不做 `sleep` → `task_status` 循环。Codex 原生审查用 `wait_agent` 等待通知。
- **一次派齐**：相互独立的任务或审查视角在同一轮并行派发，不逐个串行等待（并发槽位不足时可分批，在回执留痕）。
- **回收核对**：终态（`completed` / `failed` / `cancelled`）；实际执行模型（`executedModel` 与目标不一致须在回执披露）；只读审查前后有无异常写入（跨 Provider 只能行为只读，核查方式见 [independent-review.md](../independent-review.md) 第 1 条）。

---

## 5. 子代理复用（Prompt Cache）

每新开一个子代理都要重读仓库和规则，缓存无法命中。

- **默认复用**：仅在 §2 允许委派且原线程模型符合当前分工时复用。后续任务与已有子代理**串行、同仓库/模块/主题**时，必须发回原线程续做：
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
- **L3 审查派发骨架**：见 [loop-review.md §2](../../.agents/skills/review/references/loop-review.md)。
