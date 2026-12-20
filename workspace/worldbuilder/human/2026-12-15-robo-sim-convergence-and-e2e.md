# `robo-sim` 全栈 Code Taste 架构收敛、Newton 统一与八大闭环验收简版（2026-12-15）

已完成 `robo-sim`（含 `WorldBuilder`、`SimGym`、`SimScale`、`SpatialRT` 与统一域随机化）的架构收敛：收口为单一顶层命令 `robo-sim`（挂载 `robo-sim wb` 与 `robo-sim simgym`）和单一状态目录 `~/.robo-sim`（平滑兼容 `~/.robo_sim`），补齐 `PhysX → Newton 1.8 SolverSteel` 资产栈增量补验与凹腔 CoACD 硬规则，在不改动 `robo-vlm` 的前提下对齐远端 `robo.action_events/v1.2`（`eef_delta` + `robo.vlm_webdataset/v1` `shardlist`）离线导出与在线 `operable-env/0.1` HTTP 环境服务。

## 核心收敛规则与边界

- **单一入口与只读查询零副作用**。CLI、Python `Client` 与 FastAPI HTTP 服务共用惰性 `OperationRegistry`（`list_operations` 零重型模块导入，完整覆盖 V2 `search/lookup/inspect/preflight/verify_stack`）；只读查询严禁建目录或写 SQLite，缺库显式非零失败，有界 `discover` 流式截断不再全树哈希。
- **资产库 V1 原意保留 + Newton 栈增量补验 + 凹腔 CoACD 硬规则**。历史 V1 `asset/v1` 包原件不动，叠加 V2 `shape/material/color/family` 检索投影与 `Recipe` 物理失效判定；动态或固定凹腔/穿孔部件禁止单一 `convex_hull` 封口与未分解 `PhysX SDF`，统一编译为标准 `convexDecomposition` 或多凸块；存量仅验过 `isaac` 的资产通过 `robo-sim wb library verify-stack --stack newton --gpu <id>` 跑真实 Newton `SolverSteel` 探针晋升新修订。
- **`SimScale` 两层归位与防作弊门禁**。`AssetEngine + DemoEngine` 归位为离线参数化变体与双臂锚点变换层；主扩增产线走 V2 `retrieve-objects` → Newton 凹腔落体 `verify-assets` → `swap-scene / clone-scene`（未过 Newton 探针与维度绑定审查一律 `training_permission=False` 且禁编 `SimGym`）→ 无头 Newton `physics-expand` → Isaac Sim 6.2 零 PhysX RTX `rerender-pba`（含传感器噪声前后帧 SHA 与 `0<=MAD<=255` 绑定审计）。
- **`SpatialRT`（`wb render-cache` + `NativeSceneCacheRenderer`）标准用法**。先用 `robo-sim wb render-cache build-cache <scene.usda> --cache-root <dir> --with-all-sidecars` 调 Blender Cycles 一次性烘焙静态背景底板、6 面球谐光照包（L2-SH）、AgX 3D LUT 与支撑面图集，再用 `resolve_render_bundle(...).load_components()` 喂给常驻 GPU 的 `NativeSceneCacheRenderer(enable_contact_shadow=True)`，按 Newton 刚体轨迹 `poses` 批量高速渲染带动态接触软阴影的 RGB-D 帧。
- **配合 `robo-vlm` 的 `SimGym` 双出口**。SFT 侧由 `robo-sim simgym export-v12` 导出基座/场景 FLU 系 `eef_delta`（`cm/deg`）或严格不静默 clamp 的 `joint_position` WebDataset（`format="robo.vlm_webdataset/v1"` + `shardlist`，禁单条轨迹 `workspace_cm` 泄密，支持 `<think></think>` 与真实 3D→2D 相机投影 `spatial_3line`）；RL/在线评测侧由 `robo-sim simgym serve --execute --gpu <id>` 提供带雅可比阻尼最小二乘 IK、队列尾限速预检与 `post_settle_steps` 终态复核的 `operable-env/0.1` HTTP 服务。

## 八大真实闭环验证状态

- **静态与单测门禁**。`ci/check_standards.py` 较 `main` 净消 10 项历史违规（新增硬编码路径 `0`、顶层双向循环依赖 `0`、零新增超限文件/函数）；`Carbon` 独立只读 Loop Review（`Lens A + Lens B`）与八大真实引擎闭环（Newton 1.8 `SolverSteel`、Isaac Sim 6.2 RTX、Blender 4.5.3 Cycles、`SpatialRT` `sm_86` CUDA 核、`robo-vlm` 清单与事件解析器、在线 HTTP `operable-env/0.1`）逐项实跑留证。

详见 [架构收敛与八大闭环完整台账](../progress/2026-12-15-robo-sim架构收敛与八大闭环验收.md)。
