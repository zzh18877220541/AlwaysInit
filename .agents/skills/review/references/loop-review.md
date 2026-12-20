# L3 独立只读审查（主 Agent 调度协议）

本文件面向**主 Agent**。Reviewer 的只读契约与输出模板见 [reviewer-contract.md](reviewer-contract.md) 与 `../lenses/`（直接发给子代理读，无需喂本文件）。

---

## 1. 视角与模型选配

| 视角 | 审查卡 | 默认模型 | 适用场景 |
| --- | --- | --- | --- |
| **Lens A（正确性与边界）** | [correctness.md](../lenses/correctness.md) | Tier 2 默认本机 Neon（高风险边界可用 Astra）；Tier 3 用 Astra | Tier 2/3 默认必选 |
| **Lens B（代码品味与地基）** | [code-taste.md](../lenses/code-taste.md) | 本机 Neon | Tier 3 默认必选 |
| **Lens C（性能与系统瓶颈）** | [performance.md](../lenses/performance.md) | 热路径 Astra / 常规 Neon | Tier 3 性能/训练/渲染链路（可替代 Lens B） |
| **Lens D（对抗性红队）** | [adversarial.md](../lenses/adversarial.md) | Astra | 仅用户指定或极高风险发布前单轮启用 |

- 每轮并发 **≤ 2 路**（Tier 2 = 1 路；Tier 3 = 最多 2 路）。
- 跨模型参数覆盖与降级规则见 [cross-model-collab.md](../../../../rules/models/cross-model-collab.md)。Astra 主对话被用户指定审查时，所有视角均用独立只读 Astra。

---

## 2. 派发规范

1. **独立只读 + 禁嵌套**：优先用技术只读子代理；跨 Provider 无法强制技术只读时按行为只读执行，审查前后比对 `git status --short` 与 `git diff <base_sha> | sha256sum` 确认无异常写入并在回执披露。严禁 Reviewer 再调 `delegate_task` 或拉起下级子代理。
2. **新会话盲审**：如需 Round 2，必须新建会话，不喂上一轮 Finding 或作者辩护（防锚定）；同时不泄露上一轮结论。
3. **必传精确锚点与任务上下文**：Prompt 必须给出工作树绝对路径、基线 `<base_sha>`（范围一律是 `<base_sha>` 至工作树当前状态，含未跟踪文件）、审查卡路径，以及简明任务上下文（当前目标、非目标/计划退役旧壳、不可破坏契约），让 Reviewer 在全局目标下分清轻重缓急。

**标准派发骨架**：
> 你是独立只读 Reviewer（严禁修改文件、严禁再调用 `delegate_task` 或启动下级子代理；复现脚本仅放 `/tmp`）。请先读 `<审查卡路径>` 与 `reviewer-contract.md`，审查工作树 `<abs_path>`（分支 `<branch>`）中基线 `<base_sha>` 至工作树当前状态的全部改动，通读完整模块与上下游。任务目标：`<...>`；非目标/计划退役旧壳：`<...>`；L1/L2 命令：`<...>`。

---

## 3. 主 Agent 裁决与硬上限收口（防空转铁律）

Reviewer 只负责举证和分类，**主 Agent 握最终裁决权**：

| 类别 | 处置原则 | 是否触发下一轮 |
| --- | --- | --- |
| **当前阻塞（Now）** | 影响当前目标的真实 `Blocking / High`：修复或给出可复跑证伪证据 | 仅 Tier 3 且修复改动较大时触发 Round 2 |
| **本次建议（Now-Advisory）** | `Medium / Low`：顺手可改则改，否则记录跳过 | **绝不触发新一轮** |
| **后续/架构建议（Follow-up）** | 既有架构债/跨模块重构/计划退役旧壳问题：记入回执或后续计划，**不为旧壳打补丁** | **绝不触发新一轮** |
| **防御加固建议（Hardening）** | 无真实消费者/威胁模型的 `sha256`/收据/验签/假设离线篡改防御：直接拒绝或留痕 | **绝不触发新一轮** |

- **硬轮次上限（非用户明确要求不得突破）**：
  - **Tier 2 = 1 轮**：Round 1 找真缺陷 → 修完真实阻塞 + 重跑 L1/L2 → **直接收口提交**。
  - **Tier 3 ≤ 2 轮**：Round 1 修完真实阻塞后，仅当修复涉及核心逻辑大改时才开 Round 2 复核；若只修了小问题，直接 L1/L2 + L4 收口。**严禁进入第 3 轮**。
- **自主收口（不阻塞、不扯皮）**：
  - `Suspected` 项由主 Agent 实测证伪或坐实，作者的实跑证伪证据直接采信并写入回执。
  - 达到轮次上限仍有未闭环或分歧项时，主 Agent 直接二选一收口：① 继续修并靠 L1/L2/L4 自验（回执注明“已修自验未复审”）；② 保守回退/隔离风险路径并记 `Deferred(unresolved-risk)`。需要用户拍板时写入回执，不空等回复。
- **修复纪律**：每条修复保持最小改动并归并到主测试文件（禁 `_rNNN` 碎片）；若某条修复导致范围膨胀或连续回退，立即停下重判该 finding 是否过度要求，必要时回退并记 `Deferred`。
