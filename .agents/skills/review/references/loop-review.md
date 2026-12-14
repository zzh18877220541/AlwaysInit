# L3 独立只读 Loop Review（主 Agent 调度协议）

本文件仅面向**主 Agent（Orchestrator）**，规定 L3 多视角审查的派发、并发限量、台账状态机与收敛停机规则。各视角的具体核验清单与输出模板独立沉淀在 `../lenses/` 中，直接供只读 Reviewer 子代理读取（无需给子代理喂本文件）。

---

## 1. 视角审查卡索引与选配规则

| 视角 | 审查卡（直接发给子代理读） | 适用触发条件 |
| --- | --- | --- |
| **Lens A（正确性与边界）** | [correctness.md](../lenses/correctness.md) | Tier 2 / Tier 3 默认必选 |
| **Lens B（代码品味与地基）** | [code-taste.md](../lenses/code-taste.md) | Tier 2（修 Bug / 重构 / 跨模块）必选；Tier 3 默认必选 |
| **Lens C（性能与系统瓶颈）** | [performance.md](../lenses/performance.md) | 按需：训练、评测、采集/预处理、渲染/仿真、重型批处理或性能优化 |
| **Lens D（对抗性红队）** | [adversarial.md](../lenses/adversarial.md) | 可选：仅高风险 Tier 3，或 Round 1 暴露多处地基缺陷时启用 |

- **Tier 1（轻量文档/小配置/独立脚本）**：仅派 1 个只读 Reviewer 核查规范一致性、相对链接/字段契约与明显逻辑/红线疏漏，不拆多视角。
- **Lens D 落位规则（严守每轮并发 ≤ 3 路）**：
  - 非性能链路高风险 Tier 3：Round 1 直接并行 `Lens A + B + D`（共 3 路）；
  - 性能链路高风险 Tier 3（R1 已满 `A + B + C`）或 R1 暴露多处地基缺陷：Lens D 延后至 Round 2 与单兵复审并行（共 2 路）；若 R1 检出 0 个 `Blocking / High / Suspected` 但仍需红队兜底，可单跑 1 路 Lens D 收尾（仍 ≤ 3 轮）。

### 1.1 默认模型路由（`gemini-4-neon` ↔ `gpt-6.3-astra`）

当运行环境支持跨 Provider 委派（经 `orchestrator_capabilities` 确认可用）时，按 [cross-model-collab.md](../../../../rules/models/cross-model-collab.md) 路由 L3 子代理模型：

| 档位 / 视角 | 默认模型（`providerInstanceId / model`） | 说明 |
| --- | --- | --- |
| **Tier 1 轻量审查** | `antigravity / gemini-4-neon` | 文档、小配置、独立脚本由 Neon 独立只读子代理完成 |
| **Tier 2 / 3 `Lens A`（正确性与边界）** | `codex / gpt-6.3-astra` | 利用 Astra 高防御性深挖边界条件与隐含假设 |
| **Tier 2 / 3 `Lens B`（代码品味与地基）** | `antigravity / gemini-4-neon` | 分层、命名、文档跟随等规则清晰项由 Neon 并行覆盖 |
| **Tier 3 `Lens C`（性能与系统瓶颈）** | 核心热路径 `codex / gpt-6.3-astra`；常规数据核查 `antigravity / gemini-4-neon` | 按风险选配 |
| **Tier 3 `Lens D`（对抗性红队）** | `codex / gpt-6.3-astra` | 专职唱反调与边界攻防 |
| **Round 2~3 单兵复审** | 历轮累计存在任一 `Blocking / High / Suspected`（含 R2 延后 `Lens D` 新检出项） → `codex / gpt-6.3-astra`；其余 → `antigravity / gemini-4-neon` | 仅核查台账未闭环项（含修复与 `Verified-Safe` 证伪证据）与新退化 |

- **派发、等待、复用与降级**：核验、effort 选择（审查默认 `high`）、派发后的等待方式、审查线程复用边界与 3 条降级条件，统一遵循 [cross-model-collab.md](../../../../rules/models/cross-model-collab.md) §3~§5。并发槽位不足时允许按视角分批执行并在回执留痕。
- 外包实现场景下作者的规格终审不能替代独立 Reviewer，见 [independent-review.md](../../../../rules/independent-review.md) 第 1 条。

---

## 2. 子代理派发规范与防膨胀约束

1. **权限隔离与严禁套娃**：优先使用技术只读子代理；跨 Provider `delegate_task` 无法强制技术只读时按行为只读执行（回执显式披露，主 Agent 在审查前后核查 `git status --short` 确认无异常写入）。严禁任何 Reviewer 再调用 `delegate_task` 或拉起下级 subagent。
2. **同轮并发、严格限量**：Round 1 选定视角优先**一次性并行派发**（并发槽位不足时可分批独立执行并留痕）；数量硬上限：**Tier 1 = 1；Tier 2 = 1~2；Tier 3 = 2~3**。
3. **不继承作者辩护、精确锚定审查对象**：主 Agent 派发 Prompt 必须传入**目标工作树绝对路径、基线 SHA、当前 HEAD SHA 或工作区状态、受影响文件清单、L1/L2 结果以及对应审查卡路径**（严禁仅传仓库名/分支名导致跨 worktree 或漏检已暂存/未跟踪/已提交改动）。Reviewer 组合核查 `git status --short`、`git diff`、`git diff --cached`、未跟踪文件与提交区间（`<base>..<head>`），严格遵守 [io-and-network.md](../../../../rules/io-and-network.md)。
4. **标准派发 Prompt 骨架**：
   > 你是独立只读 Reviewer（严禁修改文件、严禁再调用 `delegate_task` 或启动任何下级子代理）。请先完整读取 `<审查卡路径>`，严格按其中的铁律、Checklist 与输出模板审查工作树 `<绝对路径>`（分支 `<branch>`，基线 `<base_sha>`，当前状态 `<head_sha 或未提交改动>`，涉及文件 `<清单>`）。任务目标：`<一句话目标>`；L1/L2 结果：`<摘要>`。
   > *(注：Tier 1 轻量审查与 R2~R3 单兵复审不拆独立审查卡，直接传入精确审查范围/未闭环台账，并保留只读与严禁再委派/嵌套子代理铁律。)*

---

## 3. Finding Ledger 与分阶段收敛 Loop（单周期硬上限 3 轮）

*(注：若为**只读专项审计模式**，仅执行 Round 1 并行深挖 + 建账并输出完整报告与待验证项，**不进入第 3.2 节修复循环**；仅在获明确授权修复后启动收敛 Loop。)*

### 3.1 统一台账与状态准入
主 Agent 将 Round 1 各路返回合并为统一 **Finding Ledger**：
`ID | Lens | 级别 | File:Line | 摘要 | 状态(Open / Fixed / Verified-Safe / Disputed / Deferred)`

- **阻断闭环级别**：`Blocking`、`High`、`Suspected`（三者均必须闭环，除第 3.3 节超范围既有大缺陷外，**严禁标为 `Deferred`**）。
- **`Suspected` 处理规则**：主 Agent 必须通过跑单测/小冒烟/运行态核查给出客观证伪证据（标 `Verified-Safe`），或坐实后修复（标 `Fixed`）。
- **`Deferred` 准入**：仅限 `Medium / Low` 或第 3.3 节的超范围既有大缺陷，且须在交付回执中注明理由。

### 3.2 收敛节奏
1. **Round 1（并行深挖 + 建账）**：并行派发选定 Lens → 合并台账与各 Lens Checklist 摘要。若 `Blocking / High / Suspected` 全为 0 且无需延后补跑 Lens D，处理完有效小建议并过回归即可停机（1 轮通过）。
2. **修复与证伪**：主 Agent 修复所有 `Blocking / High`，对所有 `Suspected` 给出证伪或修复，随后重跑受影响的 **L1 + L2**。
3. **Round 2~3（单兵复核，硬上限 3 轮）**：
   - 派发 **1 个**独立只读 Reviewer 做 **Scoped Re-Review**，优先用 `t3_thread_send` 发回 Round 1 同模型的审查线程（同模型有多个时优先发回 `Lens A` 线程，没有则发回任一同模型线程），只有需要换模型时才新建（只核对两件事：① 台账中所有未闭环的 `Blocking / High / Suspected` 项，含主 Agent 声称已 `Fixed` / `Verified-Safe` 的改动与证伪证据是否扎实；② 本次修复是否引入新退化）。**禁止**翻找新的风格类 `Medium / Low` Nitpick 拉长 Loop。
   - 若命中 Lens D 延后条件，Round 2 可额外并行 1 路 Lens D（共 2 路）。

### 3.3 停机、升级与超范围缺陷
- **通过停机与 L4 回归重开**：单周期内台账 `Blocking / High / Suspected` 全部闭环（或仅剩 `Medium / Low`）→ **立即停机通过**（未采纳项写明理由）。若后续 L4 闭环触发实质性代码修复，**必须**开启 **1 次受控 L4 回归复审周期（≤ 2 轮）**；仍未闭环则按僵持升级交用户裁决。
- **僵持升级**：满 3 轮仍未收敛，或作者对某条 `Blocking / High / Suspected` 给出客观反证/证伪证据仍与复审僵持（记 `Disputed`）→ **立即停机，在回执中显式高亮分歧交由用户裁决**。
- **超范围既有大缺陷**：若审查暴露超出当前任务范围的既有大缺陷/跨模块重构、直接改风险过高，标为 `Deferred` 并在回执中列明（位置、根因、严重度、建议方案），禁止静默忽略；确可安全闭环的拆分为独立原子 commit（见 [git-worktree.md](../../../../rules/git-worktree.md)）。
