# 工作区宪法与路由（L0，硬上限 ≤ 100 行）

本文件为常驻上下文，**严禁超过 100 行**；只留最通用的原则与红线，操作细则一律下沉至 `rules/`（L0.5）、`.agents/skills/`（L1）或专题/仓级文档（L2）。**每条规则只在一处定义**，其他位置只写一句摘要并链接，改规则时只改出处。

## 不可逾越的红线

- **I/O 安全**：禁止对 `runs/`、共享大目录或大型资产库根目录执行全盘递归扫描；详见 [rules/io-and-network.md](rules/io-and-network.md)。
- 所有来源均可按需使用现有本地代理。**只有大量下载（模型权重、checkpoint、大型数据集）必须直连**，直连检查见 [rules/io-and-network.md](rules/io-and-network.md)。
- **`code/` 受限**：未经用户明确允许，不得将新代码归入 `code/`；详见 [rules/docs-and-migration.md](rules/docs-and-migration.md)。
- **现场保护**：已有结果、他人任务与并行未提交改动受保护，禁止 `reset --hard` 或无确认清理。
- **真端到端验收**：端到端验证必须用**真实业务输入**（真实视频/真实资产/真实场景）走生产统一入口实跑，严禁用合成测试或 Mock 冒充 E2E；详见 [EXPECT.md](EXPECT.md) 与 [testing-gates.md](.agents/skills/review/references/testing-gates.md)。

## 共用边界与模型入口

- 所有模型写代码、重构和优化时遵循 [code-taste](.agents/skills/code-taste/SKILL.md)。并行隔离、验证和小步原子提交遵循 [Git 规则](rules/git-worktree.md)。
- **Astra 主对话**只用 Astra，遵守共用边界和目标仓约束，按需查下方资料。[专属流程](rules/models/codex.md)暂留空。默认不加载其他模型的流程，不强制委派、Loop Review 或固定回执。
- **Neon 主对话**按 [GEMINI.md](GEMINI.md) 执行。其他模型的入口见 [模型索引](rules/models/README.md)。受托审查者只执行所收任务，不再委派。

## 目录分工

- `workspace/<主题>/`：研究问题、进展与人工简版（`human/`）；无归属放 `workspace/others/`。
- `code/<仓>/`：获准纳入的组件代码（各自独立 Git 仓与仓级 `AGENTS.md`）。
- `runs/`：生效配置、身份、尝试、收据与产物引用；`.scratch/` 为临时区，只清理本任务自建的文件（见 [rules/docs-and-migration.md](rules/docs-and-migration.md)）。
- `adapters/<站点>/`：本站实现、硬件特化 Profile 与验收证据。
- `rules/`：L0.5 跨主题通用规则库；`.agents/skills/`：L1 场景操作规程。

## 按需路由索引

| 场景 | 先读这里 |
| --- | --- |
| 期望能力清单与真 E2E 验收口径（仅用户批准可改） | [EXPECT.md](EXPECT.md) |
| 定位研究主题、进展与问题 | [workspace/index.md](workspace/index.md) |
| 训练、采集、评测、续跑、记进展 | [workspace-operator](.agents/skills/workspace-operator/SKILL.md) |
| 迁入新环境或接入站点能力 | [adapter-implementation](.agents/skills/adapter-implementation/SKILL.md) |
| `human/` 简版写法、`code/` 边界与迁移包 | [rules/docs-and-migration.md](rules/docs-and-migration.md) |
| 进行 robo-sim 开发 | 先读 [docs 文档](code/robo-sim/docs/README.md)与[总体架构](code/robo-sim/docs/PRODUCT_ARCHITECTURE.md)，并按[功能文档维护约定](code/robo-sim/docs/features/README.md)更新文档 |
