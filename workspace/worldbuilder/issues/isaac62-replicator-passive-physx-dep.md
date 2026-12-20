# Isaac Sim 6.2 `omni.replicator.core` 被动依赖 `omni.physx` 扩展

- **状态**：已拍板按**方案 1**收口（2026-12-14）
- **影响范围**：`code/robo-sim/src/robo_sim/world_builder/runtime/_isaac62_rtx_bootstrap.py`、`wb render`、`isaac-pool`、`render_isolated_probes.py`

## 1. 现象与根因

- `world_builder` 渲染与多视角掩码采集（RGB + instance segmentation + depth）依赖 Isaac Sim 6.2 官方扩展 `omni.replicator.core`。
- 实查本机 Isaac Sim 6.2.0.0 SDK 的 `extscache/omni.replicator.core-1.13.38+110.4.0.lx64.r.cp312/config/extension.toml`（第 68、72 行），该扩展在元数据层**强制声明依赖 `omni.physx` 与 `omni.physics.physx`**。
- 因此在启动 `omni.replicator.core` 时，Kit 扩展管理器必然将被动加载 `omni.physx` 到进程内存中，无法同时满足“启用 Replicator 渲染”与“扩展管理器零 `omni.physx` 加载”。

## 2. 决议（方案 1，已落地）

- **契约口径**：以**零 PhysX 物理步进**为硬约束（与 `robo-sim` 主线 `src/robo_sim/nvidia/runtime.kit.in` 一致）：
  1. 允许 `omni.replicator.core` 的被动静态扩展依赖存在于内存，但所有物理步进 100% 走 **Newton 1.8 `SolverSteel`**（`runtime/newton_runtime.py`）；
  2. 渲染器在宿主机预检（`_isaac_render_config.py`）与 worker 侧（`_isaac_render_worker.py`）均硬拒绝 `settle_steps != 0` 与 `joint_targets_*`，删除 Kit `timeline.play()` 路径，并在启动时强制设置 `/physics/updateToUsd=false`、`/app/player/useFixedTimeStepping=false`；
  3. 静态 CI 门禁（`ci/check_standards.py:check_no_legacy_physics_runtime`）永久禁止源码导入/动态调用 `omni.physx`、`PhysxSchema`、`isaacsim.core.api/prims/simulation_manager`、`omni.timeline` 等旧物理接口。

## 3. 备选方案（方案 2，暂不执行）

- 若未来需要做到连内存中的被动 `omni.physx` 扩展都彻底卸载，需弃用 `omni.replicator.core`，基于 `omni.kit.renderer.core` / Hydra 重写 RGB + 实例分割掩码 + 深度图提取链。

## 4. 关联环境前提

- 独立运行 Newton 1.8 `SolverSteel` 的 USD 导入（`newton.ModelBuilder.add_usd()`）需要同时具备 `newton>=1.8`（含 `SolverSteel`）与 `newton-usd-schemas>=0.6.0`（通过 `WB_NEWTON_PYTHON` 指定运行环境）。
