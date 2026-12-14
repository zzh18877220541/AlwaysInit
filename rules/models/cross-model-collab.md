# Neon 委派与审查

Neon 主对话负责实现、验证与交付。仅顶层主对话可委派，派发时写明禁止再委派。先按[模型入口](README.md#独立审查)判断是否需要独立审查，触发后按 [Loop Review](../../.agents/skills/review/references/loop-review.md) 执行。

## 1. 模型标识

| 模型 | `providerInstanceId` / `model` | effort 参数 |
| --- | --- | --- |
| Neon | `antigravity` / `gemini-4-neon` | `thought_level` |
| Astra | `codex` / `gpt-6.3-astra` | `reasoningEffort` |

## 2. 何时请 Astra 只读核验

| 场景 | 条件 | 动作 |
| --- | --- | --- |
| **可行性红队** | 代码改动涉及跨模块设计、公共契约、核心训练/仿真链路或高返工方案，准备回答「可行」前。纯讨论、写方案不触发 | 派 Astra 只读拷问，合并「原方案 + 风险清单 + 修正结论」后再答复 |
| **L3 独立审查** | Tier 2/3 改动过 L1 + L2 后 | 按 [loop-review.md](../../.agents/skills/review/references/loop-review.md) 把 `Lens A / D`（及核心热路径 `Lens C`）派给 Astra |
| **排障卡壳** | 同一 Bug 或性能瓶颈连改 2 轮仍未定位根因 | 停止盲试，打包现象、日志与关键路径交 Astra 只读诊断，Neon 据结论修复验证 |

## 3. 怎么派发

- **T3 委派首次核验**：首次委派前按可用入口各调 1 次 `orchestrator_capabilities`，禁止无限重试。目标模型因截断未列出（有 `omittedModels`）时，允许再做 1 次定向检索，区分「未列出」与「不可用」。
  - **Antigravity 入口顺序**：先 `call_mcp_tool(ServerName="t3-code", ToolName="...")`（Lazy MCP），无 MCP 但有 `T3_ACP_MCP_NODE` 时走 `acp-mcp-call`。严禁因顶层工具表不可见而跳过核验，严禁用原生 `invoke_subagent` 冒充 Astra。
- **显式传 effort**（T3 用 `target.options`）：
  - Astra：默认 `reasoningEffort: "high"`（含 L3 审查）；可行性红队、卡壳根因诊断用 `max`；`ultra` / `persistent` 仅在用户明确要求时使用（`persistent` 会注入 24 小时预算并要求持续自我加码）。
  - Neon：`thought_level` 用默认 `high`；纯机械改动或起草可降为 `medium`。
- **显式降级（仅 3 种情况）**：① 调用入口全部缺失；② 核验确认目标 Provider / 模型不可用；③ `delegate_task` 实际派发报错。此时立即停止重试并降级，严禁静默换成其他未约定模型。L3 优先降级为本机原生独立只读子代理并在回执注明实际模型与原因；无符合条件的子代理时按 [independent-review.md](../independent-review.md) 标 `Unavailable`；非 L3 场景注明已降级为单模型执行。

---

## 4. 等待与回收

- 独立任务同轮并行派发，槽位不足时分批并留痕。先做不冲突的工作。预计 45 秒内可完成时可用 `mode:"wait"` 和 `timeoutMs:45000`，超时不取消任务。
- 无事可做时回复任务 ID、目标与待验收项，结束本轮。T3 完成通知会唤醒主线程，禁止用 `sleep` 或轮询空等。
- 回收时核对终态、实际模型和[只读边界](../independent-review.md)。模型不符须在回执中披露。

## 5. 线程复用

- 同主题串行返修优先复用原执行线程。Antigravity 原生用 `send_message`。T3 从 `task_status` 取 `childThreadId`，经 `tool_search` 查 `t3_thread_send`，再用 `tool_call` 调用并保留新 `taskId`。
- 独立并行、切换无关仓库或上下文污染时可新建线程。L3 每轮每视角新建独立会话，详见 [盲审规则](../../.agents/skills/review/references/loop-review.md)。

## 6. 提问法与 Prompt 骨架

- **问 Astra**：不空问「能不能做」，改问「假设必须达成 X，按此方案会在哪几个具体位置失效？每条要成立的最小前提是什么？」。`Blocking / High` 须附 `File:Line` 与触发路径，无实证的担忧标 `Suspected` 或 `Low`。
- **约束 Neon**：拍板架构、改公共接口、宣称 Bug 根治或证伪 `Suspected`，只认实跑证据或 Astra 反方核验。
- **僵持**：双方在架构或方案上僵持时记为 `Disputed`，列出双方证据交用户裁决。L3 审查中的分歧按 [loop-review.md §3](../../.agents/skills/review/references/loop-review.md) 处理（作者的证伪证据直接采信）。
- **Neon → Astra（只读红队 / 诊断）**：`你是独立只读审查者（严禁修改文件、严禁再调用 delegate_task 或启动下级子代理）。工作树绝对路径：<abs_path>；范围：<files/refs>；目标与方案摘要：<要审视的目标与方案>。请回答：① 假设必须达成目标，最可能在哪些位置（File:Line + 触发路径）失效？② 最小成立前提是什么？③ 缺乏证据的担忧标 Suspected。`
- **L3 审查派发骨架**：见 [loop-review.md §2](../../.agents/skills/review/references/loop-review.md)。
