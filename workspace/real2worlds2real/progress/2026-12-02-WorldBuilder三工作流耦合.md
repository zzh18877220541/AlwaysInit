# 2026-12-02 WorldBuilder 三工作流耦合与统一资产库落地

结论：`WorldBuilder`（`code/WorldBuilder/`）已将 `object_convert`、`robot_fidelity` 与裁剪后的 `video2sim` 耦合为单一可插拔系统，围绕校验门禁驱动的中心 `AssetLibrary` 与全局 `FLU` / 单根物理约束闭环运行；原有三个独立仓库均未改动，不干扰在跑后台任务。

- **全局约束统领（`conventions/`）**：全资产与场景统一右手系 **FLU**（`+X` 前、`+Y` 左、`+Z` 上）、`1.0 m`、`1.0 kg`、`rad`、`wxyz` 四元数；标准化装配锚点 `base_mount` 与 `flange`（局部 `+Z` 外指）。单个资产包严禁携带 `UsdPhysics.Scene`，重力 `[0.0, 0.0, -9.81]` 只在最外层合成场景 `/World/PhysicsScene` 唯一声明一次；主动保留被动关节 `stiffness == 0.0`（不再被 `400/20` 覆盖）。
- **中心 `AssetLibrary` 与只读原库桥接（`asset_library/`）**：只有通过验收的 `rwr-asset/v1` 包可通过 `AssetLibrary.admit` 获发 `identities.json` UUID；生成含 FLU 包围盒与 `PARAMS` 可达尺寸区间的 `AssetCard`，支持中英双语文本 + 多视角 RGBA 双模态检索及 `recommended_overrides` 参数化实例；通过 `raw_bridge.py` 只读查询 `/data/bhz/robo-sim-work/asset-library/index.db` 中 `14,372` 条就绪原生源资产。
- **机械臂本体与小组件统一（`robot_fidelity/`）**：机器人本体保留视觉高保真流程与 `arm_physics/` 真机动力学标定覆盖，经 `robot_packager.py` + `drop_subtrees` 自动剥离场景临时夹爪并转写为 `rwr-asset/v1`（`domain="robot"`，`physics.py` 含 `provenance` 与 `hardware_joint_map`）；夹爪/相机支架等可复用小组件走 `domain="attachment"` 的“搜库 -> 复用或新造 -> 校验入库”闭环。
- **Video2Sim 裁剪与可插拔交付（`video2sim/`）**：剔除原 `code/real2worlds2real/real2sim` 中未使用的重资产/布料模块（体积由 `358M` 精简至 `328K`），仅保留观测提取、场景组合、`LPIPS + 小物体 2D IoU >= 0.50 / 质心偏移 <= 0.05` 门禁与可移植 `scene_delivery/v1` 打包输出；一次性的现场杂物留在 `scene_local/`，不污染公共库。
- **实测验证**：
  - 完整单元测试套件 `7/7` 通过（`Ran 7 tests in 38.264s — OK`），`wb.py doctor` 与 `wb.py raw-search` 均通过。
  - **L1 真实资产与多求解器闭环实测全绿**（见 [L1 实战报告](../../../runs/world-builder/l1-closed-loop-20261202/README.md)）：针对今日下午 `bowl_hand_v2` 出现的夹爪丢 mimic 物理（从动仅动 `0.003 rad`）、欠缺 `max` 摩擦合并、法兰焊接脱离与 Panda 零偏映射缺失，已严格按“上游优先 + 黄金切片”在 `object_convert -> AssetLibrary -> robot_fidelity -> video2sim` 逐层补齐契约（`PhysxMimicJointAPI` 与 MJCF `<equality>` 双向转写、`AssetCard.physics_summary`、`package_and_admit_attachment`、单根 `ArticulationRootAPI` 法兰焊接与世界锚点变换、`AGENTS.md` 第 7 节防火墙规约）：
    - `L1-A`：正式入库 `dishwasher`、`refrigerator047`（`-Y -> +X` 旋转 `90°`，`wide_door` 门上限 `105.997°`，13 刚体 159 碰撞体）与 `cabinet_for_drugs`（MuJoCo 4.1 推动 `joint_drawer_01_joint_00` 改参 `0.45 m` 后实测停在 `0.4511 m`）。
    - `L1-B`：官方 SimReady `Robotiq 2F-85` 一次封装为 `domain="attachment"`（11 连杆、11 碰撞体、5 路 mimic 耦合、摩擦合并模式 `['max']`，MuJoCo 加载 `neq == 5`）。
    - `L1-C`：标定 `UR5 CB3`（6 DOF）与剥离原厂手爪后的 `Franka Panda r11`（7 DOF、7 路 DROID 硬件偏置映射）双双入库并通过 MuJoCo 加载。
    - `L1-D`：经 `AssetLibrary` 检索合成并送入 **Isaac Sim 5.1 PhysX** 实机仿真 90 步（120 Hz）：单一 `ArticulationRootAPI`；`panda_link7` 运动 `0.1477 m` 且法兰焊接漂移 `0.0000 m`；左右指垫同步闭合 `0.0636 m`（左 `0.0338 m`、右 `0.0341 m`，对称误差 `0.000265 m`）；离轴 `UR5`（`y=-0.9 m`）基座误差 `0.00244 m`；被动摆锤保留 `stiffness=0.0` 重力摆动 `0.0394 m`；`scene_delivery/v1` 校验通过。

[WorldBuilder 说明](../../../code/WorldBuilder/README.md) · [工程规范](../../../code/WorldBuilder/AGENTS.md) · [统一入口 CLI](../../../code/WorldBuilder/wb.py) · [L1 实测报告](../../../runs/world-builder/l1-closed-loop-20261202/README.md)
