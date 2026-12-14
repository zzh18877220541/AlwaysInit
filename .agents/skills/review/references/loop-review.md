# L3 独立只读 Loop Review（主 Agent 调度协议）

本文件仅面向**主 Agent（Orchestrator）**，规定 L3 多视角审查的派发、并发限量、台账状态机与收敛停机规则。各视角的具体核验清单与输出模板独立沉淀在 `../lenses/` 中，直接供只读 Reviewer 子代理读取（无需给子代理喂本文件）。

---

## 1. 视角审查卡索引与选配规则

| 视角 | 审查卡（直接发给子代理读） | 适用触发条件 |
| --- | --- | --- |
| **Lens A（正确性与边界）** | [correctness.md](../lenses/correctness.md) | Tier 2 / Tier 3 默认必选 |
| **Lens B（代码品味与地基）** | [code-taste.md](../lenses/code-taste.md) | Tier 2（修 Bug / 重构 / 跨模块）必选；Tier 3 默认必选 |
| **Lens C（性能与系统瓶颈）** | [performance.md](../lenses/performance.md) | 按需：训练、评测、采集/预处理、渲染/仿真、重型批处理或性能优化 |
| **Lens D（对抗性红队）** | [adversarial.md](../lenses/adversarial.md) | 可选：仅 Tier 3，高风险时启用，或 Round 1 暴露多处地基缺陷时追加 |

- **Tier 1（轻量文档/小配置/独立脚本）**：仅派 1 个只读 Reviewer 核查规范一致性、相对链接/字段契约与明显逻辑/红线疏漏，不拆多视角。
- **视角组合在 Round 1 定下，之后每轮不变**（每轮并发 ≤ 3 路）：高风险 Tier 3 在 Round 1 直接选 `Lens A + B + D`（性能链路为 `A + B + C`）。唯一例外（仅 Tier 3）：Round 1 暴露多处地基缺陷且组合不足 3 路时，可从 Round 2 起追加 `Lens D`，此后各轮保留；组合已满 3 路（如性能链路 `A + B + C`）时不追加，在回执注明。

### 1.1 按主对话选择审查模型

按 [协作协议 §2](../../../../rules/models/cross-model-collab.md) 确定主对话模型。审查档位、视角数量、各轮盲审和验收标准保持不变。

- **Astra 主导**：Tier 1 和所有 Lens 均使用独立只读的 `gpt-6.3-astra`。优先用明确继承该模型且不继承对话的原生子代理（`fork_turns="none"`），或通过 T3 指定 `codex / gpt-6.3-astra`。没有可用 Astra 审查者时按 [独立审查规则](../../../../rules/independent-review.md) 处理，不得自审或改派其他模型。
- **Neon 主导**：保留下表的原有分工。其他模型主导时沿用原有默认表。

| 档位 / 视角 | 默认模型（`providerInstanceId / model`） | 说明 |
| --- | --- | --- |
| **Tier 1 轻量审查** | `antigravity / gemini-4-neon` | 文档、小配置、独立脚本由 Neon 独立只读子代理完成 |
| **Tier 2 / 3 `Lens A`（正确性与边界）** | `codex / gpt-6.3-astra` | 利用 Astra 高防御性深挖边界条件与隐含假设 |
| **Tier 2 / 3 `Lens B`（代码品味与地基）** | `antigravity / gemini-4-neon` | 分层、命名、文档跟随等规则清晰项由 Neon 并行覆盖 |
| **Tier 3 `Lens C`（性能与系统瓶颈）** | 核心热路径 `codex / gpt-6.3-astra`；常规数据核查 `antigravity / gemini-4-neon` | 按风险选配 |
| **Tier 3 `Lens D`（对抗性红队）** | `codex / gpt-6.3-astra` | 专职唱反调与边界攻防 |

- **各轮模型不变**：Round 2~3 每个视角沿用 Round 1 的模型，重新派发。

- **派发、等待、复用与降级**：核验、effort 选择（审查默认 `high`）、派发后的等待方式与 3 条降级条件，统一遵循 [cross-model-collab.md](../../../../rules/models/cross-model-collab.md) §3~§5。并发槽位不足时允许按视角分批执行并在回执留痕。

---

## 2. 子代理派发规范与防膨胀约束

1. **权限隔离与严禁套娃**：优先使用技术只读子代理；经 `delegate_task` 派发审查时用 `isolation:"shared"`（`worktree` 隔离不带未提交改动，会审到旧代码）；跨 Provider `delegate_task` 无法强制技术只读时按行为只读执行（回执显式披露，并按 [independent-review.md](../../../../rules/independent-review.md) 第 1 条核查有无异常写入）。严禁任何 Reviewer 再调用 `delegate_task` 或拉起下级 subagent。
2. **同轮并发、严格限量**：Round 1 选定视角优先**一次性并行派发**（并发槽位不足时可分批独立执行并留痕）；数量硬上限：**Tier 1 = 1；Tier 2 = 1~2；Tier 3 = 2~3**。
3. **不继承作者辩护、精确锚定审查对象**：主 Agent 派发 Prompt 必须传入**目标工作树绝对路径、基线 SHA、审查范围、L1/L2 命令（会变的按第 5 条放进文件）以及对应审查卡路径**（严禁仅传仓库名/分支名导致跨 worktree 或漏检已暂存/未跟踪/已提交改动）。审查范围一律写成「基线 `<base_sha>` 至工作树当前状态（含已提交、暂存与未跟踪改动）」，不写 HEAD SHA 或写死的文件清单，以免后续轮次漏掉修复引入的新提交与新文件。Reviewer 组合核查 `git status --short`、`git diff <base_sha>`、`git diff --cached`、未跟踪文件与提交区间（`<base_sha>..HEAD`），严格遵守 [io-and-network.md](../../../../rules/io-and-network.md)。
4. **标准派发 Prompt 骨架**：
   > 你是独立只读 Reviewer（严禁修改文件、严禁再调用 `delegate_task` 或启动任何下级子代理）。请先完整读取 `<审查卡路径>`，严格按其中的铁律、Checklist 与输出模板审查工作树 `<绝对路径>`（分支 `<branch>`）中基线 `<base_sha>` 至工作树当前状态（含已提交、暂存与未跟踪改动）的全部改动，文件以 `git diff <base_sha>` 与未跟踪文件为准，并通读完整模块与上下游。任务目标：`<一句话目标>`；L1/L2 命令：`<固定命令>`。
   > *(注：Tier 1 轻量审查不拆独立审查卡，审查范围按第 3 条写法传入，并保留只读与严禁再委派/嵌套子代理铁律。)*
5. **每轮新会话、Prompt 不变（盲审）**：每一轮的每个视角都**新建** Reviewer 会话，严禁复用任何上一轮的审查线程。各视角的派发 Prompt 在 Round 1 定稿，此后各轮**逐字复用**，严禁写入上一轮的 Finding、台账、修复说明或「本轮重点核对」之类提示。第 3、4 条的写法保证 Prompt 不含会随修复变化的内容。Reviewer 需要会更新的输入（如 Lens C 的硬件规格与实测日志、新增测试后的 L2 命令）时，Prompt 只引用工作区根目录下 `.scratch/<task>/review-inputs/` 的固定路径文件（不入库、不在审查范围内），内容随代码更新；这些文件只放输入数据，严禁写入 Finding、台账或修复说明。第 4 条骨架中的 L1/L2 命令同理：会变的命令放进该目录的文件，Prompt 只引用路径。中途追加的 `Lens D`，其 Prompt 在首次派发那一轮定稿。修复在审查闭环前不提交（Reviewer 能看到 `git log`，提交信息会泄露上一轮结论）。

---

## 3. Finding Ledger 与分阶段收敛 Loop（单周期硬上限 3 轮）

*(注：若为**只读专项审计模式**，仅执行 Round 1 并行深挖 + 建账并输出完整报告与待验证项，**不进入第 3.2 节修复循环**；仅在获明确授权修复后启动收敛 Loop。)*

### 3.1 统一台账与状态准入
主 Agent 将 Round 1 各路返回合并为统一 **Finding Ledger**：
`ID | Lens | 级别 | File:Line | 摘要 | 状态(Open / Fixed / Verified-Safe / Deferred)`

- **阻断闭环级别**：`Blocking`、`High`、`Suspected`（三者均必须闭环，除第 3.3 节超范围既有大缺陷外，**严禁标为 `Deferred`**）。
- **证伪与修复**：`Blocking / High / Suspected` 条目，主 Agent 须二选一：坐实后修复（标 `Fixed`），或给出可复跑的客观证伪证据（标 `Verified-Safe`），能写成仓内测试的优先写成测试。**作者的证伪证据直接采信**，不另做独立复核，但须在回执中逐条列出条目与证据，供用户事后抽查。
- **`Deferred` 准入**：仅限 `Medium / Low` 或第 3.3 节的超范围既有大缺陷，且须在交付回执中注明理由。

### 3.2 收敛节奏
1. **每一轮（Round 1~3 相同）**：按第 2 节第 5 条，用 Round 1 定稿的 Prompt 新建会话、并行派发同一组视角。台账只由主 Agent 维护，**不发给任何 Reviewer**。
2. **对账**：主 Agent 把本轮输出逐条并入台账。判定「对应已有条目」须同根因且同文件，映射关系写进回执；拿不准的一律按新条目记 `Open`。新条目记 `Open`；已 `Fixed` 的条目复现，说明修复无效，重新打开；已 `Verified-Safe` 的条目复现，保持 `Verified-Safe`；已按第 3.3 节记 `Deferred` 的超范围缺陷复现，保持 `Deferred`。
3. **判定本轮是否通过**：本轮输出的 `Blocking / High / Suspected` 全部对应台账中的 `Verified-Safe` 或 `Deferred` 条目（或一条都没有），即判定通过并停机；`Medium / Low` 处理有效建议即可，不阻断。
4. **未通过则修复与证伪**：对所有 `Open` 的 `Blocking / High / Suspected` 修复或证伪，重跑受影响的 **L1 + L2**，进入下一轮。

### 3.3 停机、升级与超范围缺陷
- **通过停机与 L4 回归重开**：按第 3.2 节第 3 条判定通过后停机（未采纳的 `Medium / Low` 写明理由）。若后续 L4 闭环触发实质性代码修复，**必须**开启 **1 次受控 L4 回归复审周期（≤ 2 轮，仍用 Round 1 定稿的 Prompt 新建会话）**；仍未闭环则按僵持升级交用户裁决。
- **僵持升级**：第 3 轮仍判定未通过 → **立即停机，不再修复后自行判通过**；在回执中列出未闭环项交用户裁决。停机后做的修复或证伪均未经审查，须经用户确认，不算闭环、不得提交。
- **超范围既有大缺陷**：若审查暴露超出当前任务范围的既有大缺陷/跨模块重构、直接改风险过高，标为 `Deferred` 并在回执中列明（位置、根因、严重度、建议方案），禁止静默忽略；确可安全闭环的拆分为独立原子 commit（见 [git-worktree.md](../../../../rules/git-worktree.md)）。
