# Codex / GPT 模型特定行为纠偏

本文件仅在运行 Codex / GPT 系列模型时读取，与 [AGENTS.md](../../AGENTS.md) 叠加生效；冲突时以 `AGENTS.md` 红线与交付铁律为准。模型分工与委派的完整规则见 [cross-model-collab.md](cross-model-collab.md)，这里只列 Astra 实际反复出现的坏习惯。

## 行为纠偏清单

### 1. Astra 主导时只用 Astra

- 讨论与实现由主对话自己做，独立审查使用新的只读 Astra 会话，详见 [协作协议 §2.2](cross-model-collab.md#22-astra-主导试行)。
- 受托审查、红队或排障时只完成指定任务，不得再委派。

### 2. 审查调度

- 按 [协作协议 §4–5](cross-model-collab.md) 回收结果。禁止用 `sleep` 轮询，盲审每轮新开独立会话。

### 3. 防过度防御：把「不行」转化为前提条件

- 评估可行性时给出**具体失效位置（`File:Line` + 触发路径）**与**最小成立前提**；L3 标 `Blocking / High` 须附触发路径，无实证担忧标 `Suspected` / `Low`。
