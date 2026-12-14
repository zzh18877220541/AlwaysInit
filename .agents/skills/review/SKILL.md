---
name: review
description: 代码、配置、资产或规范改动后的统一验证与评审规范：涵盖 L1 静态门禁、L2 高信噪比单测与小规模测试（反冗余/反假绿灯）、L3 代码改动后独立只读 Loop Review、L4 整体闭环测试及交付回执（随 alwaysinit 跨机器迁移）。
---

# 统一 Review 与验证规范

先看 [工作区规则](../../../AGENTS.md) 与 [代码品味](../code-taste/SKILL.md)。本 Skill 将原 `loop-review` 收编为 **L3 子流程**，用“**4 层验证漏斗 + 分级触发矩阵 + 收敛阀门**”统一代码改动后的测试与独立审查。

核心铁律：
1. **执行者 ≠ 审计者**：不信任作者自查，L3 必须由独立只读子代理完成。
2. **证据高于数量**：测试通过数、mock 覆盖率、报告行数**不代表完成度**；只认真实边界验证、实证定位与端到端闭环结果。
3. **前层不过不进后层**：能用确定性工具（L1）和真实小测（L2）拦截的问题，绝不留给 L3 浪费上下文。

---

## 1. 四层验证漏斗（按序执行）

```text
[开发前置(按需)]  修 Bug 优先 Regression TDD（先写失败复现用例 → 再修）
       │
       ▼
L1 静态检查        零 LLM；语法/Lint/类型/仓库红线门禁（秒级、增量棘轮）
(Deterministic)    ❌ 不过直接修，禁止带着语法/Lint 错误进 L3
       │
       ▼
L2 单测与小规模    高信噪比模块单测 + 边界契约 + 小样本真实冒烟（反碎化/反假绿灯）
(Fast Verify)      🛡️ 核查是否弱化既有断言、过度 Mock 或新增一次性碎片文件
       │
       ▼
L3 Loop Review     【多视角独立只读审查】按正交方向（Correctness / Code Taste / Performance）并行分诊
(Focused Lenses)   📋 强制核验清单 + Suspected 防漏报 + 汇总台账 + 禁嵌套子代理 + 硬上限 3 轮
       │
       ▼
L4 整体闭环测试    唯一官方权威入口端到端实跑 + 真实产物/收据/性能指标核验
(Closed-Loop E2E)  🎯 专抓 L2 漏掉的跨模块契约、环境真实性与性能退化
```

按需展开细则：
- **L1 / L2 / L4 测试设计、反冗余与反作弊细则**：见 [references/testing-gates.md](references/testing-gates.md)
- **L3 主 Agent 调度协议（并发限量、台账状态机、停机条件）**：见 [references/loop-review.md](references/loop-review.md)
- **L3 独立审查卡（直接发给只读子代理读取）**：[correctness](lenses/correctness.md) / [code-taste](lenses/code-taste.md) / [performance](lenses/performance.md) / [adversarial](lenses/adversarial.md)

---

## 2. 分级触发矩阵（Tiered Profiles）

按改动风险与范围自动选择档位，禁止对小改动盲目套重闭环，也禁止对核心改动偷工减料：

| 档位 | 适用场景 | 必跑层级 | L3 视角选配与轮次（严禁子代理嵌套） |
| --- | --- | --- | --- |
| **Tier 0（豁免）** | 纯问答、只读巡检/调研、单行明显笔误、用户明确指示跳过 | 无（免附回执） | 0 |
| **Tier 1（轻量）** | 文档/规范修改、小型配置调整、独立工具脚本 | `L1` + `L3`（脚本补 `L2` 冒烟） | 1 个轻量视角；≤ 3 轮 |
| **Tier 2（标准）** | 常规代码改动、Bug 修复、小功能、模块内重构 | `(修Bug先Red)` → `L1` → `L2` → `L3` | 1~2 个并行（`Lens A` 必选；修 Bug/重构/跨模块加 `Lens B`）；每轮新会话重派同一组视角，≤ 3 轮 |
| **Tier 3（完整闭环）** | 核心链路改动、跨模块/架构重构、性能优化、训练/仿真/评测交付 | `L1` → `L2` → `L3(Loop)` → `L4` | 2~3 个并行（`Lens A + B`，按需 `C` / `D`）；每轮新会话重派同一组视角，≤ 3 轮 |

各视角派给哪个模型见 [loop-review.md §1.1](references/loop-review.md)；每轮新建会话、Prompt 逐字不变的盲审规则见同文件 §2 第 5 条。

**回退闭环**：只要 **L3 或 L4** 触发了任何代码或配置修改，提交前必须重跑受影响的 **L1 + L2**（触及端到端链路或性能热路径须重跑 **L4**）。L3 轮次上限与 L4 回归复审周期见 [loop-review.md §3.3](references/loop-review.md)。

**存量/全仓只读专项审计（无新改动）**：用户主动发起的存量模块/全仓只读审计，或 `code-taste` 第 6 节第 5 条要求的端到端前置审计，直接启用 **L3 只读分片审查模式**（不套 L1/L2/L4 门禁），以审计报告、Finding Ledger 与待验证项（`Suspected`）收口，**不自动修改代码**；仅在获明确授权进入修复阶段后，按改动风险归入 Tier 2/3 并启动修复循环（`code-taste` 前置审计发生在用户已授权的修复任务内，视为已授权，审计收口后直接进入修复）。

---

## 3. 统一交付回执模板（回复末尾必附）

非 Tier 0 任务在交付与提交前，于回复末尾附简短回执：

```markdown
### Review 与验证回执
- **仓库 / 分支 / Commit**：`<repo>` / `<branch>` (`<worktree>`) / `<sha 或未提交原因>`
- **验证档位**：`Tier 1 / Tier 2 / Tier 3`
- **L1 静态检查**：`<实际命令>` → Pass（无新增违规）
- **L2 单测与小规模**（纯文档 Tier 1 填 `N/A`）：`<实际命令与范围>` → Pass（注明新增/归并的测试位置；未弱化断言）
- **L3 Loop Review**：共 `<N>` 轮；视角与模型 `<如 Lens A(gpt-6.3-astra) + Lens B(gemini-4-neon)，并行 X 个>`；范围 `<完整模块与上下游>`；台账 `<Blocking:0 High:0 Suspected:0 已闭环>`；效率结论 `<如有>`；未采纳项与理由 `<如有>`
- **L4 整体闭环**（Tier 3）：`<官方权威入口命令>` → Pass；产物/实测指标 `<路径与关键数据>`
```

无法启动任何独立只读子代理时，L3 一栏按 [independent-review.md](../../../rules/independent-review.md) 第 3 条标 `Unavailable（原因）`，并保留未提交改动待用户确认。
