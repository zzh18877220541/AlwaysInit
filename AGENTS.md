# 工作区宪法与路由（L0，硬上限 ≤ 100 行）

本文件为常驻上下文，**严禁超过 100 行**；只留最通用的原则与红线，操作细则一律下沉至 `rules/`（L0.5）、`.agents/skills/`（L1）或专题/仓级文档（L2）。**每条规则只在一处定义**，其他位置只写一句摘要并链接，改规则时只改出处。

## 不可逾越的红线

- **I/O 安全**：禁止对 `runs/`、共享大目录或大型资产库根目录执行全盘递归扫描；详见 [rules/io-and-network.md](rules/io-and-network.md)。
- 所有来源均可按需使用现有本地代理。**只有大量下载（模型权重、checkpoint、大型数据集）必须直连**，直连检查见 [rules/io-and-network.md](rules/io-and-network.md)。
- **`code/` 受限**：未经用户明确允许，不得将新代码归入 `code/`；详见 [rules/docs-and-migration.md](rules/docs-and-migration.md)。
- **现场保护**：已有结果、他人任务与并行未提交改动受保护，禁止 `reset --hard` 或无确认清理。

## 通用交付铁律

- **Worktree 隔离并行**：同仓多任务并行时用独立 `git worktree` + 独立分支，禁止在脏主工作树混改；详见 [rules/git-worktree.md](rules/git-worktree.md)。
- **小步原子 Commit**：逻辑单元通过门禁、单测与独立 Review 后立即精确暂存并提交，多仓分仓提交；详见 [rules/git-worktree.md](rules/git-worktree.md)。
- **默认强制独立 Reviewer**：执行者 ≠ 审计者；任何实质性产出在提交与交付前，主动派发独立只读 Reviewer 子代理对整体代码进行审查（非仅审 diff），排查疏漏、Bug、正确性与效率问题并闭环阻断/高风险项，回复附卫生与 Review 回执；详见 [rules/independent-review.md](rules/independent-review.md)。

## 目录分工

- `workspace/<主题>/`：研究问题、进展与人工简版（`human/`）；无归属放 `workspace/others/`。
- `code/<仓>/`：获准纳入的组件代码（各自独立 Git 仓与仓级 `AGENTS.md`）。
- `runs/`：生效配置、身份、尝试、收据与产物引用；`.scratch/` 为临时区，只清理本任务自建的文件（见 [rules/docs-and-migration.md](rules/docs-and-migration.md)）。
- `adapters/<站点>/`：本站实现、硬件特化 Profile 与验收证据。
- `rules/`：L0.5 跨主题通用规则库；`.agents/skills/`：L1 场景操作规程。

## 按需路由索引

| 场景 | 先读这里 |
| --- | --- |
| 定位研究主题、进展与问题 | [workspace/index.md](workspace/index.md) |
| 训练、采集、评测、续跑、记进展 | [workspace-operator](.agents/skills/workspace-operator/SKILL.md) |
| 迁入新环境或接入站点能力 | [adapter-implementation](.agents/skills/adapter-implementation/SKILL.md) |
| 写代码、重构、系统性能优化 | [code-taste](.agents/skills/code-taste/SKILL.md) |
| 并行 Worktree 与原子提交细则 | [rules/git-worktree.md](rules/git-worktree.md) |
| 静态门禁、单测/闭环与独立 Loop Review | [review](.agents/skills/review/SKILL.md)（铁律摘要见 [rules/independent-review.md](rules/independent-review.md)） |
| `human/` 简版写法、`code/` 边界与迁移包 | [rules/docs-and-migration.md](rules/docs-and-migration.md) |
| I/O 禁扫范围与网络下载代理规则 | [rules/io-and-network.md](rules/io-and-network.md) |
| 模型特定行为纠偏（仅按自身模型读取） | [rules/models/README.md](rules/models/README.md)（Gemini 自动读 `GEMINI.md`；Claude 自动读 `CLAUDE.md`；Codex/GPT 读 [codex.md](rules/models/codex.md)） |
| 跨模型委派、等待回收与子代理复用（Neon ↔ Astra） | [rules/models/cross-model-collab.md](rules/models/cross-model-collab.md) |
