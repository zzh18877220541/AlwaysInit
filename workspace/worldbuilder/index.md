# WorldBuilder

范围是统一仿真资产库与四条 L4 工作流（`object_convert`、`robot_fidelity`、`video2sim`、`simscale`）的架构、规范、审查与运行进展。活跃代码根在 `code/robo-sim/src/robo_sim/world_builder/`（旧独立仓 `code/WorldBuilder/` 仅作历史参考），运行目录在 `runs/world-builder/`（及 `runs/robot-arm-fidelity/`）。

## 人工评审

- [每日上游资产发现（asset-scout）简版（2026-12-15）](human/2026-12-15-daily-asset-scout.md)
- [robo-sim 全栈 Code Taste 架构收敛、Newton 统一与八大闭环验收简版（2026-12-15）](human/2026-12-15-robo-sim-convergence-and-e2e.md)
- [仿真资产库 V1 与 V2 路线决策简版（2026-12-13）](human/2026-12-13-asset-library-v1-v2.md)
- [百万级统一仿真资产库架构与平滑切换方案简版（2026-12-11）](human/2026-12-11-million-scale-asset-library-design.md)
- [WorldBuilder 合入 robo-sim 与 Raw Intake 栈分诊闭环简版（2026-12-07）](human/2026-12-07-merge-into-robo-sim.md)
- [四轮审计闭环、Claude Code (`deepseek-flash`) 接入与全量投产简版（2026-12-05）](human/2026-12-05-audit-cc-and-launch.md)
- [分层重构、迁移与全量审查简版（2026-12-04）](human/2026-12-04-refactor-and-audit.md)
- [WorldBuilder 代码审查简版（2026-12-03，历史归档于 rwr）](../real2worlds2real/human/worldbuilder-code-audit.md)

## 详细规范与资料（供 agent）

- [每日上游资产发现层（asset-scout）设计](common/daily-asset-scout-design.md)
- [统一仿真资产库 V1 业务设计基线与实测（2026-12-13）](common/asset-library-v1.md)
- [异构仿真资产库 V2 业务设计讨论稿（2026-12-13）](common/asset-library-v2.md)
- [百万级仿真资产库检索与增量写入设计校准稿（V2，2026-12-13）](common/asset-library-v2-search.md)
- [WorldBuilder 工程与物理规范](../../code/WorldBuilder/AGENTS.md)
- [WorldBuilder 统一工程说明](../../code/WorldBuilder/README.md)
- [WorldBuilder 系统架构图](common/worldbuilder-architecture.svg)
- [百万级统一仿真资产库架构与平滑切换方案（v4 Final，底层存储检索提案）](common/million-scale-asset-library-design.md)
- [SimScale 集成架构设计](../../code/WorldBuilder/simscale/DESIGN.md)
- [全量资产转换自主目标](../../code/WorldBuilder/GOAL_ALL_ASSETS_CONVERSION.md)
- [全局迁移台账](../../runs/world-builder/migration_ledger.md)
- [待保真度优化机器人本体交接清单（195 个唯一型号）](../../runs/robot-arm-fidelity/INCOMING_ROBOT_EMBODIMENTS.md)
- [待保真度优化可复用外设、附件与工作站组件清单](../../runs/robot-arm-fidelity/INCOMING_REUSABLE_ATTACHMENTS.md)

## 活跃问题

- [Isaac Sim 6.2 `omni.replicator.core` 被动依赖 `omni.physx` 扩展（方案 1 已拍板）](issues/isaac62-replicator-passive-physx-dep.md)

## 进展

- [2026-12-19 两天工作收尾、500 GB 保留线调整与夜间长时重验/巡检](progress/2026-12-19-夜间收尾与资产库重验巡检.md)
- [2026-12-15 资产发现 Scout 每日补库](progress/2026-12-15-资产发现Scout每日补库.md)
- [2026-12-15 robo-sim 全栈 Code Taste 架构收敛与八大真实闭环验收](progress/2026-12-15-robo-sim架构收敛与八大闭环验收.md)
- [2026-12-11 SimGym 统一 SFT 与 RL 环境契约落地](progress/2026-12-11-SimGym统一SFT与RL环境契约落地.md)
- [2026-12-09 资产转写瓶颈复盘与零囤积流式架构方案](progress/2026-12-09-资产转写瓶颈复盘与零囤积流式架构方案.md)
- [2026-12-07 WorldBuilder 合入 robo-sim 与 Raw Intake 栈分诊闭环](progress/2026-12-07-WorldBuilder合入robo-sim与RawIntake分诊闭环.md)
- [2026-12-05 多轮 Opus 5.5 审计闭环、Claude Code (`deepseek-flash`) + 网关 VLM 接入与全量恢复生产](progress/2026-12-05-四轮审计闭环与ClaudeCode接入全量投产.md)
- [2026-12-04 分层重构、全量审查与资产库迁移](progress/2026-12-04-分层重构、全量审查与资产库迁移.md)
- [2026-12-03 WorldBuilder 代码审查：门控、等级、包化与扩展性（历史归档于 rwr）](../real2worlds2real/progress/2026-12-03-WorldBuilder代码审查.md)
- [2026-12-02 WorldBuilder 三工作流耦合与统一资产库落地（历史归档于 rwr）](../real2worlds2real/progress/2026-12-02-WorldBuilder三工作流耦合.md)
