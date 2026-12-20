# WorldBuilder 重构、迁移与全量审查简版（2026-12-04）

**WorldBuilder 已完成 L0–L4 分层重构并迁入 1,534 件资产，但线上批跑与 23:42 审查暴露出多处 P0/P1 风险，且当前代码仓仍有 139 个未提交改动待收口验证。**

- **架构与契约（已完成主干重构）**：
  - 确立 L0（`conventions`）→ L1（`runtime`）→ L2（`assetpkg`/`metrics`）→ L2.5（`review`）→ L3（`asset_library`）→ L4（`object_convert`/`robot_fidelity`/`video2sim`/`simscale`）分层，明确以 `verdict/v1` 为唯一验收载体、以 `AssetLibrary` 为唯一工作流耦合点。
  - 资产规范契约从 `rwr-asset/v1` 更名为 `asset/v1`，并确立“零向后兼容垫片”红线。
  - 新增 L4 `simscale` 工作流（`AssetEngine` 参数化生成 + `DemoEngine` 双臂轨迹扩展）。
- **迁移与批跑现状（截至 2026-12-05 00:46 台账）**：
  - 中央资产库（catalog v2）累计 **1,534** 件有效当前资产：`object` 含 `208 verified_physics`、`1 verified_static`、`1,324 verified_visual`；`robot` 含 `1 verified_physics`；另有 `1,498` 条历史非 verdict 版本。
  - `stage2-2000` 物体转写漏斗进度：`1,342` 已入库、`382` 隔离、`276` 在 Tier-2 队列。
  - 12 个机械臂保真度任务中，`franka-emika-panda` 已完成（`best LPIPS 0.0833`, `pass`），`dexmate-vega-1-gripper` 已通过评审（`0.0923`, `pass`），其余 4 个中断、6 个待启动。
- **23:42 全量审查的关键风险（需在合入/放量前逐项复验）**：
  - **线上批跑风险**：`stage3-4000` 存在 Tier-1 干净资产被误判 `blocked` 全部打入 Tier-2 的风险；`bwrap` 内 Isaac Sim 孤儿进程泄漏显存；`dispatcher` 断点续跑可能丢弃残缺 attempt。
  - **契约与安全风险**：多条工作流仍各写各的 Codex 调用器并绕过 `review.engine`；`confinement.py` 把 `~/.codex/auth.json` 拷贝进了评审目录；`assetpkg` 存在 `free` 关节、负向轴与单位换算失真。
  - **工作区漂移**：当前 `code/WorldBuilder` 有 **139 个未提交文件**（含 12-05 00:34 零兼容清理与多处 P0/P1 修复），需跑通 `ci/check_standards.py --run-tests` 并提交后再放量。

**下一步**：先对 139 个未提交改动跑完标准门禁与单测并提交，对照 23:42 审查清单逐项复验 P0 项，再放行 `stage3` 与剩余机械臂队列。

[详细进展与证据](../progress/2026-12-04-分层重构、全量审查与资产库迁移.md) · [系统架构图](../common/worldbuilder-architecture.svg) · [全局迁移台账](../../../runs/world-builder/migration_ledger.md) · [WorldBuilder 工程规范](../../../code/WorldBuilder/AGENTS.md)
