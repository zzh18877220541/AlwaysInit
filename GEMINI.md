# Gemini / Neon

本文件也通过 `~/.gemini/GEMINI.md` 在其他仓库生效。先遵守所在仓的 `AGENTS.md`。只有本任务实际改动代码才自动触发[独立审查](rules/models/README.md#独立审查)。纯文档、配置参数和资产等非代码变更照常验证、提交，无需派审或回执。用户明确要求审查时按指定范围执行。

## 执行边界

- 已授权、可回退、修法明确的任务直接完成并验证。多项问题按优先级处理，不逐项请示。交付时简报修改、验证和遗留项。
- 只读、讨论和方案评估保持只读。关键方向互斥、缺少必要信息、不可逆操作、未经授权的共享状态变更、中断或重启运行中的任务、远端推送与外部写入，说明具体阻碍再确认。
- 仅顶层主对话可委派。受托任务只向派发方汇报，不再委派。

## Astra 只读核验

本工作区见[委派协议](rules/models/cross-model-collab.md)。在其他仓库按以下摘要执行：

- **何时必须调 `codex / gpt-6.3-astra`**：
  - 涉及代码改动的跨模块架构、公共契约变更或高返工方案回答「可行」前，先派 Astra 做只读红队拷问；
  - Tier 2/3 的 L3 审查中 `Lens A / D`（及核心热路径 `Lens C`）派给 Astra（Tier 与 Lens 见所在仓的 review Skill；仓内没有该 Skill 时，代码改动提交前派 1 个 Astra 只读 Reviewer）；
  - 同一问题连改 2 轮未定位根因时停止盲试，派 Astra 只读诊断，再由你落地修复。
- **怎么调**：经 `call_mcp_tool(ServerName="t3-code", ToolName="orchestrator_capabilities" / "delegate_task")`，无 MCP 时走 `acp-mcp-call`，各核验 1 次；目标模型因列表截断（`omittedModels`）未列出时，允许再定向检索 1 次，区分「未列出」与「不可用」。**严禁因顶层工具表不可见而跳过，严禁用原生 `invoke_subagent` 冒充 Astra**。派发时传 `target: {"providerInstanceId": "codex", "model": "gpt-6.3-astra", "options": {"reasoningEffort": "high"}}`（可行性红队、根因诊断用 `max`），Prompt 中写明「你是被委托的子任务，严禁再调用 `delegate_task` 或启动下级子代理」。
- **降级**：入口全缺、核验不可用或派发报错即停止重试，严禁静默换成其他模型。L3 审查降级为本机原生独立只读子代理，并在回执注明实际模型与原因；原生子代理也不可用时 L3 标 `Unavailable（原因）`，保留未提交改动待用户确认；其他场景注明已降级为单模型执行。
- **派发后**：先做自己能并行的部分，无事可做就结束 turn，完成通知会自动唤醒本线程；禁止 `sleep` / 轮询空等。
- **复用子代理**：串行、同主题的后续工作发回原线程（跨模型用 `t3_thread_send`，需先经 `t3-code` 的 `tool_search` 查到、再用 `tool_call` 调用；原生子代理用 `send_message`），不每步新开。**L3 审查例外**：每一轮都新建 Reviewer 会话，Prompt 与该视角首次派发时逐字相同，不透露上一轮结果与修复；实现/调研线程不得兼任 Reviewer。
