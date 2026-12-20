# WorldBuilder 合入 robo-sim 与 Raw Intake 栈分诊闭环简版（2026-12-07）

- **结论**：已完成 `WorldBuilder` 核心（L0–L5，不含 3.1GB `arms/` 与本机站点路径）向 `robo-sim` 分支 `feat/merge-worldbuilder` 的架构合入、Raw Intake 第一档 + 栈/类型预分诊落地，以及 3 轮独立审查闭环（最终 **0 P0 / 0 P1**，`ci/check_standards.py` 全绿，**21/21** 单元测试与 E2E-1 闭环测试全过）。
- **两级资产库收敛**：
  - 上游新增 [raw_intake](/data/zhouzihao/zzh_ws/code/robo-sim/src/robo_sim/world_builder/raw_intake)：**只测第一档（文件存在、格式可读、依赖闭包）且完全不阻断 license**，纯 CPU 毫秒级预判 `target_stack`（`isaac`/`continuum`/`coupled`/`mujoco`/`urdf`/`gltf`）、`asset_category`（`rigid_object`/`articulated_object`/`robot`/`deformable`/`scene_raw`）、归一化提示与风险标签，写入 SQLite WAL 队列供下游漏斗按 SQL 拉批。
  - 下游以 `AssetLibrary` + `asset/v1` + `verdict/v1` 四级递进作为唯一标准资产库，并通过 `WorldBuilderAssetReconstructionProvider`、`robo_sim.world.infer_usd_bindings`、`robo_sim.embodiments.wb_package` 与 `operation_handlers/world_builder_ops.py` 接入 `robo-sim` 核心与统一 SDK。
- **静态门禁落地**：[ci/check_standards.py](/data/zhouzihao/zzh_ws/code/robo-sim/ci/check_standards.py) 已接入 `.gitlab-ci.yml` `lint-compile`，冻结存量债务（只减不增），并对 `world_builder` 强制 L0→L6 单向分层、工作流隔离、≤400L/≤80L 与 0 硬编码机器路径。

详见 [2026-12-07 进展记录](../progress/2026-12-07-WorldBuilder合入robo-sim与RawIntake分诊闭环.md)。
