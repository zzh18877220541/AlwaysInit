# Topic 1 详细规范：System 1.5 / System 0 边界、跨本体动态槽位协议与异构 System 0 接入

- **状态**：已收敛定稿（2026-12-09）
- **人工简版**：[human/topic1-sys15-sys0-action-schema.md](../human/topic1-sys15-sys0-action-schema.md)

---

## 1. 架构定位与铁律

1. **我们只做 System 1.5（统一物理智能基础模型 VLM）**：负责感知、空间理解、子任务规划与低频任务空间动作输出。
2. **不自研 System 0，只做复用，没有就等**：任何本体的底层控制器一律复用成熟方案（解析控制 / 开源 RL WBC / 厂商自带控制器）。若某本体当前尚无成熟通用 System 0，先按统一标准留好上游接口，待生态成熟后直接接入，不反向污染 VLM 的动作空间。

### System 1.5 vs. System 0 切分判据

| 维度 | 留在 System 1.5（VLM） | 下沉到 System 0（复用的底层控制 / RL） |
| :--- | :--- | :--- |
| **空间语义** | 视觉可直接对齐的 3D/2D 任务空间增量（去哪、朝哪转、走哪条线、指尖到哪、开合多大） | 关节空间求解（IK/FK）、全身动力学与平衡、液压/力矩柔顺、防碰撞平滑、手指接触力控制 |
| **自由度与频率** | 低维、低频变长事件（0.5–5 Hz） | 高维（全身 20–50 DoF / 灵巧手 16–24 DoF）、高频闭环（50–500 Hz） |
| **本体依赖** | 跨本体同构（通过 `robot_card` 声明槽位、坐标系、单位与限位） | 本体专属（各硬件/仿真各自挂载） |

---

## 2. 业界五类本体接口与灵巧手小脑调研依据

### 2.1 五类本体的主流工业/顶会接口
1. **智驾（最成熟）**：绝不是无时间基准的 `dx, dy, dyaw`，必须显式耦合时间/运动学。主流收敛为自车 BEV 未来定时间隔路点序列 `{(x_t, y_t)}`（如 Waymo EMMA）、速度+曲率分解（OpenEMMA），或双系统 Meta-Action + 轨迹解码器（DriveVLM-Dual / MindVLA / NVIDIA Alpamayo-R1），底层交 MPC/LQR 控车。
2. **工程操作车辆（挖掘机等）**：参考 ETH RSL HEAP / Gravis Robotics、Baidu RAL（*Science Robotics*）。高层下发任务空间铲斗尖 3D 轨迹 + 铲斗倾角 `pitch`（换夹具时为 6-DoF EEF），底层由分层 IK + 液压柔顺/力控解算 4 轴液压杆（`swing/boom/stick/bucket`）。本质是“慢速移动载体 + 重载末端执行器”。
3. **轮式人形（Mobile Manipulator）**：参考 Mobile ALOHA、$\pi_{0.5}$、Galaxea R1、AgiBot。底盘普遍收速度指令 `(v, omega)` 或 `(vx, vy, vyaw)`，躯干为升降高度 `z` 或 2–4 DoF，上肢分层路线走末端 6-DoF SE(3) + 夹爪。
4. **足式人形（Bipedal Humanoid）**：参考 NVIDIA GR00T-WBC / GEAR-SONIC、AgiBot WholeBodyVLA。已收敛为解耦 WBC 接口：下半身给 RL System 0 发 `(vx, vy, vyaw)` + `pelvis_height`（+ 可选躯干俯仰），上半身走双腕 6-DoF SE(3) + 手部指令。
5. **跨移动载体统一的关键结论**：采用**自车系定时间隔路点序列 `[(dx, dy, dyaw)]`**（足式/升降柱附带高度 `dz`）能同时打通智驾与机器人底盘——对智驾它是原生 EMMA 格式，对轮式/足式底盘 System 0 只需一层极简路径跟踪（如 Pure Pursuit）即可转为速度指令，反过来让智驾学纯速度反而丢失空间几何对齐。

### 2.2 灵巧手 System 0（小脑）现状调研
长期接口确定为**方案 B（相对手掌系的关键指尖 3D 坐标）**，但当前生态成熟度分 4 层：
1. **纯运动学 Retargeting（已成熟开源，可立即上真机）**：`dex-retargeting`（AnyTeleop）、`wuji-retargeting`（Wuji 官方）。给指尖 3D 位置实时算 16–22 DoF 关节角；短板是完全无物理/接触力概念，视觉微偏易打滑、穿模或顶飞物体。
2. **单任务 RL（成熟但不通用）**：Allegro / Leap / Wuji 上的转笔、转魔方等，一任务一策略，不能作通用 System 0。
3. **通用动作跟踪 RL（2025–2026 核心突破）**：`DexTrack`（ICLR 2025）、`ManipTrans`（CVPR 2025）、`DexMachina`、`DexMimic`、`Dex-Supermimic`（基于 MuJoCo Warp / `mjlab` 跑 Wuji Hand）。已能单策略跟踪大量人手交互动作，但目前仍多依赖整段参考轨迹与物体状态先验，尚未达到足式 GEAR-SONIC 那种“上游任意给 5 指尖目标即可在未知物体上自适应发力”的开箱即用程度。
4. **触觉/力闭环 RL（2026 起步）**：结合指尖多维力传感/电机电流估力 + 力位混控（如 Wuji Hand 2 的 1000Hz 力位混控），正在补齐最后一块拼图。

**工程落地策略**：VLM 侧与数据侧**立刻切到指尖 3D 位置**（确保换手、换小脑不报废数据与权重）；部署侧**短期**复用 `wuji-retargeting` / `dex-retargeting` + 硬件力位混控/电流限幅跑基础抓放，**中长期**待通用接触 RL 小脑成熟后直接替换底层。

---

## 3. `robo-vlm` 中 Action100 的彻底重构方案

### 3.1 现有 Action100 的结构性问题
核查 `robo-vlm` 的 `src/robo_vlm/action/codec.py` 与 `action-json.schema.json`，现有 `Action100` 为固定 100 维 + 100 位 mask：
- `left`（39 维）：`arm_qpos(7)` + `eef(3+6)` + `gripper(1)` + `hand22(22)`
- `right`（39 维）：`arm_qpos(7)` + `eef(3+6)` + `gripper(1)` + `hand22(22)`
- `torso`（16 维）：`qpos(7)` + `eef(3+6)`
- `head`（3 维）：`qpos(3)`
- `chassis`（3 维）：`twist(vx, omega_z, vy)`

问题在于：
1. **68 维是硬件绑定的关节角 `qpos`**，属于 System 0 内部细节；
2. 静态写死单台轮式双臂人形结构，无法容纳智驾多步路点、挖掘机或非对称本体；
3. 灵巧手写死 `hand22` 关节角，无法跨灵巧手硬件统一；
4. 单帧瞬时快照缺少事件/时间语义。

### 3.2 重构目标：取消定长 100 维，统一为动态槽位任务空间协议
不再做“Action150/200”，也不留定长数组给模型，而是基于 `robo.action_events` 骨架升级为统一的**动态槽位任务空间协议**（贯穿数据层、模型侧与执行接口）：

- **`robot_card`**：声明本体包含哪些命名槽位、参考坐标系、TCP 定义、单位、物理范围、控制频率/时间步长。
- **`progress` + `steps`**：有序低频事件/路点列表，未出现的槽位默认保持。
- **3 类标准槽位（按需动态组合，无空位 padding）**：
  1. **`mobile` 槽位**（替代 `chassis.twist` + 躯干高度）：自车系定时间隔路点序列 `[(dx, dy, dyaw)]`（附带固定 `dt_s`，足式/升降柱可选带躯干高度增量 `dz`）。
  2. **`eef` 槽位**（替代 `left/right/torso.eef` 并泛化至 `bucket` 等任意末端）：任务空间增量 `dx, dy, dz, rx, ry, rz`（按本体能力裁剪自由度，如挖掘机铲斗为 `dx, dy, dz, dpitch`）。
  3. **`hand` 槽位**（替代 `gripper` + `hand22`）：二指夹爪为绝对开合度 `g`（0–1）；灵巧手为相对手掌系的关键指尖 3D 坐标 `tips_xyz`（读取历史 `hand22` 数据时离线经 FK 转为指尖 3D）。
- **可选 `head` 槽位**：如需主动视角控制，提供 `pan/tilt` 增量。
- **彻底删除所有 `qpos`**：关节角不再出现在动作协议中，仅留存于机器人/仿真器内部供 System 0 使用或作底层观测/日志。

---

## 4. 异构 System 0 接入架构（接在哪、怎么接、训练 vs 推理）

### 4.1 挂载边界
- **严禁接入 `robo-vlm`**：模型侧永远只感知任务空间协议与视觉/任务空间状态，对底层 System 0 零依赖。
- **全部挂在执行侧（`robo-sim` 服务端 / 真机 Runtime）**：以统一插件接口（Controller Adapter / Driver）封装各本体的现成 System 0。

### 4.2 统一插件合同（低频进、高频跑、低频出）
- **输入**：一条任务空间 `ActionEvent` + 停止判据（如到位容差、卡住/速度停滞阈值、超时步数，沿用并泛化 `StopSpec`）。
- **内部闭环（50–500 Hz）**：Adapter 读取高频本体状态（关节角、速度、IMU、电机电流/触觉），调用复用的 System 0 解算并执行底层控制，直到满足 `reached` / `stalled` / `collision` / `budget_exhausted`。
- **输出**：返回低频结果——最新视觉帧 + 当前任务空间状态（末端/底盘/指尖位置）+ 终止原因。

### 4.3 训练与推理链路分工
1. **离线 SFT（不调用 System 0）**：直接从真机遥操、仿真轨迹或人类第一视角视频（EgoVideo）中提取物理几何真值，反算生成任务空间 `ActionEvent` 标签。SFT 阶段与任何具体 System 0 完全解耦。
2. **在线 RL（挂在 `robo-sim` 服务端）**：`robo-vlm` 输出低频任务空间事件 → `robo-sim` 服务端内的 System 0 高频跑完物理步（建议与物理引擎同进程/同卡 batched 执行，避免高频跨网通信拖垮吞吐）→ 返回新观测与 reward。
3. **推理与真机部署（挂在真机 Runtime）**：与在线 RL 完全同构——推理节点跑 `robo-vlm` 吐低频事件，真机工控机跑对应的现成 System 0 高频闭环执行。

---

## 5. 单一 System 0 绑定训练的风险与防线

### 5.1 风险判断
- **离线 SFT**：基本无风险，因为监督信号是客观空间几何真值，不依赖特定控制器的动态特性。
- **在线 RL**：若长期只绑定单一 System 0，会产生显著的 **Controller Overfitting**：
  1. VLM 会为了拿高 reward 去拟合该小脑的固有误差与滞后（如故意偏置目标点补偿某套 `retargeting` 的误差、或发大步长欺骗响应慢的 WBC）；
  2. 一旦未来升级或切换更精准的新 System 0，原有反向补偿反而导致执行打偏、掉物或震荡。

### 5.2 三条低成本防线（不自研 System 0）
1. **视觉闭环 + 短期相对增量**：VLM 每步基于当前最新视觉画面输出短期相对增量，依靠低频视觉闭环持续纠偏，天然抑制底层绝对精度误差累积。
2. **Controller Randomization（小脑参数随机化）**：在 `robo-sim` 中对同一套复用的 System 0 随机扰动其控制刚度/阻尼、最大速度/加速度、响应延迟、到位容差（`pos_tol`）及微小定位噪声，迫使 VLM 无法死记单一小脑的固定误差。
3. **多本体/多版本混训与轮换评测**：跨本体挂各自成熟的 System 0 联合训练；同本体若社区有多个成熟实现/版本，在 RL 与评测中轮换挂载验证跨小脑泛化性。
