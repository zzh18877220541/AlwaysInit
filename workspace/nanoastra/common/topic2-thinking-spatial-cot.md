# Topic 2 详细规范：SFT 阶段的 Thinking（Spatial CoT）与空间/相机/本体代理任务数据设计

- **状态**：已收敛定稿（2026-12-09）
- **人工简版**：[human/topic2-thinking-spatial-cot.md](../human/topic2-thinking-spatial-cot.md)
- **调研参考库**：[common/topic2-research-landscape.md](topic2-research-landscape.md)
- **前置依赖**：[Topic 1 详细规范](topic1-sys15-sys0-action-schema.md)（纯自回归 VLM、3 类动态槽位 `mobile` / `eef` / `hand` 与 `robot_card`）
- **下游衔接**：[Topic 3 详细规范](topic3-sft-data-closed-loop-recovery-dynamics.md)（单条轨迹一鱼多吃与纠错）、[Topic 4 详细规范](topic4-data-mixture-camera-understanding.md)（各桶 trainable token 配比与退火调度）、[Topic 5 详细规范](topic5-downstream-tasks-diagnostic-eval.md)（Probe A–D 诊断消融）

---

## 1. 核心定论：把“训练期喂饱隐空间”与“推理期少吐废话”彻底分开

基于对 nanoAstra 原版（`arXiv:2611.29338`）及 2024–2026 纯自回归 VLM 文献（ECoT / ECoT-Lite、VSI-Bench、DepthLM / VLM³、MolmoAct、RoboTracer、Robo2VLM、VLA-0 等）的实证查证，确立三条架构原则：

1. **推理期 `<think>` 绝不用自然语言算厘米深度**：
   - VSI-Bench / CV-Bench / nanoAstra 实证表明，无空间锚定的普通文本 CoT 在深度、距离、尺寸任务上不仅拖慢 0.5–5 Hz 闭环，还会导致平均掉点（~4%+）。
   - 连续 3D 几何与深度回归**交给 VLM 隐空间（训练期靠代理任务喂饱）+ 低维任务空间增量的多步视觉闭环归零**。
2. **训练期显式空间监督的核心红利在“表征学习”**：
   - ECoT-Lite（Reasoning Dropout）在纯自回归 VLM 上证明：显式空间监督（2D 点、末端定位、相对方位）通过标准 NTP 梯度重塑 ViT/Projector/LLM 隐状态；推理时即便关闭思考直出动作，仍能保留大部分空间对齐收益。
3. **直出低维文本动作成立的物理前提**：
   - 纯文本 NTP 无法一步开环死算毫米级绝对坐标或关节角 FK/IK（无容错且维度/拓扑爆炸）；但输出 **3–6 维低维任务空间增量 + 多步视觉闭环** 具备天然容错与归零机制。
   - **明确边界**：本规范聚焦 **0.5–5 Hz、准静态、吃语义与空间泛化** 的 System 1.5 SFT 数据设计；高频接触力控（拧螺丝、紧配合插孔、削皮、高速接物）仍严格划归 Topic 1 的 System 0。

---

## 2. 动作样本内的 `<think>`、`progress`、`steps` SFT 数据规范

### 2.1 Reasoning Dropout 双档混合构造
对机器人正向/纠错动作样本，在 SFT 阶段采用 **Reasoning Dropout 混合格式**（初始参考比例 $p=0.5$，具体按 Topic 4/5 消融微调）：
- **带思考样本（`think` 档）**：输出极简结构化 `<think>...</think>` $\rightarrow$ `{"progress": ..., "steps": [...]}`。
- **直出样本（`fast` 档）**：输出空 `<think></think>` $\rightarrow$ `{"progress": ..., "steps": [...]}`，Loss 仅计算在 JSON 输出上，强迫模型在不吐字时直接从隐空间解码动作。

### 2.2 `<think>` 极简三要素（硬上限：常规步 20–45 tokens，复杂/纠错步 50–90 tokens）
`<think>` 只承载语言与 2D 视觉对齐真正擅长的 3 个离散/锚定要素，**严禁编写厘米级三角公式计算**：

```text
<think>
check: <基于当前画面的上步视觉验收，如 gripper open, cup untouched / slipped>
anchor: <目标与末端 0–1000 归一化 2D 点，如 target(red_cup_handle)=[412,530], right_eef=[360,480]>
  # 或大跨度/绕障步用 3–5 点 2D 粗轨迹：trace(right_eef)=[[360,480],[385,430],[412,530]]
plan: <一句话轴向解耦或避障策略，如 align xy above handle before lowering z>
</think>
{"progress": "Move right hand above red cup handle", "steps": [...]}
```

- **数据自动合成管线（零人工标注）**：
  - **有标定内外参的仿真/真机数据**：当前末端 3D TCP 投影得 `eef_2d`；当前事件内未来 0.5–2s 末端 3D 轨迹均匀抽 3–5 点投影回当前帧得 `trace_2d`；抓取/接触发生帧的末端 TCP 3D 位置反投回当前帧得精准可操作抓取点 `target_2d`。
  - **无外参开源视频/轨迹**：用现成 Pointing VLM + 手部/夹爪追踪器（如 CoTracker3 / HaMeR）自动抽取 2D 点轨与接触点。
  - **符号一致性硬校验**：凡 `<think>` 中含方向语义词（左/右/前/后/上/下），必须与后续 `steps` 数值符号一致，不一致的蒸馏样本直接过滤。

### 2.3 `progress` 语义、动作数值表达与长程状态小抄
1. **输出顺序固定为 `<think>` $\rightarrow$ `progress` $\rightarrow$ `steps`**：必须先做视觉验收再决定子任务是否推进，抑制 nanoAstra 原版报告的 `progress drift`。
2. **`progress` 语义**：定义为**“当前正在执行的活跃子任务”**（短句），不做越滚越长的“已完成历史列表”。
3. **动作数值 SFT 技巧**：
   - **整数分箱 + VLA-0 Action Masking**：动作增量统一采用离散整数分箱（避免浮点小数点与负号分词错位），并在训练时**随机遮蔽目标动作字符串中的部分数字/字符**（Action Masking），强制梯度回流至视觉编码器，打破自回归“看前几个数字续写后几个数字”的语言捷径。
   - **旋转表达**：采用**小步增量轴角（Axis-Angle）或 6D 旋转**，**禁用欧拉角**（避开万向锁与 $\pm\pi$ 边界跳变）与未约束四元数（避开 $q/-q$ 双覆盖歧义）。
4. **长程记忆防 History Drift**：
   - **严禁把原始高频历史动作序列直接拼进多轮上下文**（极易诱发 Copycat 惯性拷贝）。
   - 长程任务在上下文中维护极短的**显式文本小抄（`Notes-to-Self` 思路）**，仅记录计数、已搜索/排除区域与关键状态变更。

---

## 3. SFT 阶段四大桶“代理任务（Proxy Tasks）”数据形态

为在不改 VLM 架构、不对 T 级异构数据强行 P 图/重采样的前提下喂饱空间、相机、本体与物理隐空间表征，SFT 共训代理任务收拢为以下 **4 桶**（全部走纯文本 NTP 格式，具体配比与退火调度由 Topic 4 决定）：

### 桶 1：空间定位与粗轨迹（主力底座，正迁移最稳）
| 子任务 | SFT 输入 / 输出形态 | 核心开源数据源 / 合成来源 | 红队硬约束 |
| :--- | :--- | :--- | :--- |
| **2D Pointing & Affordance** | 图 + 带空间关系的指代（如“红碗左边空位”“杯柄”）$\rightarrow$ `0–1000` 归一化 `point_2d` / `box_2d` | `PixMo-Points` (2.38M)、`RoboPoint` (8.2M QA)、`RefSpatial` (20M)、`RoboAfford++` | **全库死守 `0–1000` 归一化整数**（对齐底座轴序，严禁混用绝对像素） |
| **2D / `(u, v, d)` 粗轨迹** | 图 + 指令 $\rightarrow$ 3–5 点 2D 折线或**解耦 `(u, v, d)`**（像素+度量深度）轨迹 | `TraceSpatial` (30M)、`ShareRobot`、自有仿真/真机 3D 轨迹投影 | **优先 `(u, v, d)` 解耦格式**（RoboTracer 实证持续优于直接文本回归 3D `(x,y,z)`） |
| **稀疏相对深度 & 距离 QA** | 图 + 两个查询点/物体 $\rightarrow$ 谁更近、前后遮挡序、粗距离 | `SPAR-7M`、`VSI-590K`、`OSD` | **禁止让纯文本 VLM 预测整张稠密深度图**；**禁止孤立单训 3D BBox 回归**（需搭配物体间空间关系描述） |
| **显式建图再推理（Map-Then-Reason）** | 2–4 张多视角图 $\rightarrow$ 先输出极简文本空间拓扑/认知地图，再回答视角切换/方位题 | `MindCube`、`VSI-590K`、自有仿真多视角 | 必须让模型**自己输出建图**，静态地图当输入喂给模型几乎无增益 |

### 桶 2：相机与多视角理解（保留异构原图，纯文本双向刷题）
| 子任务 | SFT 输入 / 输出形态 | 核心开源数据源 / 合成来源 | 红队硬约束 |
| :--- | :--- | :--- | :--- |
| **单图反推相机参数** | 任意单图 $\rightarrow$ 离散分箱的水平/垂直 FoV、俯仰角 Pitch、滚转角 Roll | `Molmo3-CamIntr` (678K)、`Hypersim`、`ScanNet++` | **必做随机裁剪 + 长宽比随机化并同步重算 FoV**，堵死“看分辨率/画幅猜焦距”捷径；**不往动作 prompt 里硬塞内参矩阵文本**（DepthLM 实证无效） |
| **相机运动与变焦辨别** | **$\ge 8$ FPS** 视频/多帧 $\rightarrow$ 区分内参变化（Zoom 变焦）vs 外参移动（Dolly/Truck/Pan/Tilt） | `CameraBench`、`ChangeIn`、`RealEstate10K` | **禁止用 2 FPS 抽帧**（丢视差线索）；无绝对米制的数据（`RealEstate10K / DL3DV / Co3D`）**绝不混考具体米数** |
| **跨相机点对应与遮挡判别** | 图 A + 文本点 `(x1,y1)` + 图 B $\rightarrow$ 三步输出：① 语义部位 $\rightarrow$ ② `visible / occluded` $\rightarrow$ ③ 图 B 坐标 `(x2,y2)` | `CrossPoint-378K`、`ScanNet++`、`ARKitScenes`、`nuScenes`、`Ego-Exo4D`、`DL3DV-10K` | 必须包含 `occluded / not_visible` 负样本；**米制位移题仅限激光/LiDAR/仿真真值数据**（`ScanNet++ / ARKitScenes / nuScenes / Hypersim`） |

### 桶 3：本体感、人手/灵巧手与铰接物体（补身体与日常高频盲区）
| 子任务 | SFT 输入 / 输出形态 | 核心开源数据源 / 合成来源 | 红队硬约束 |
| :--- | :--- | :--- | :--- |
| **机器人物理真值自动 QA** | 单/多帧 RGB（头+腕）$\rightarrow$ 基于遥操位姿/夹爪/力真值生成的阶段（Approach/Contact/Grasp/Release）、开合度与接触 QA | `Robo2VLM-1` (68.5 万) + 自有真机/仿真遥操自动生成 | 重点覆盖空间与接触交互题（Robo2VLM 消融证明去掉交互题只留语义题显著掉点） |
| **URDF / 可达性 & 运动学代码配菜** | ① 画面 + 本体描述 $\rightarrow$ 左/右臂选择、是否需先动 `mobile` 接近；<br>② 轻量刷题：读 URDF 写 Python 算 FK/IK（纯逻辑配菜） | `EMOS` / `PhysVLM` 范式 + 自有 `robo-sim` URDF/运动学真值批量出题 | **严禁让纯 NTP 直接回归高精度连续关节角**；代码算 FK/IK 仅作抽象空间逻辑配菜，不替代视觉对齐主力 |
| **人手/灵巧手交互刷题** | 第一视角/多视角手-物图 $\rightarrow$ 5 指尖 2D/`(u,v,d)` 轨迹、逐指接触状态、预抓取手型、双手稳住/操作分工 | `OakInk2`、`ARCTIC`、`HOT3D`、`EgoPHI`、`HOI4D`、`DexYCB`、`GigaHands` | **严格隔离输出空间**：人手数据只做视觉/接触/指尖刷题，**绝不直接重映射后混进机器人动作输出头**（防 EGOWAM 真机负迁移） |
| **铰接物体与工具功能点** | 门/抽屉/剪刀/瓶盖/工具图 $\rightarrow$ 抓握点 + 功能点 + 关节类型（旋转/平移）+ 3D 运动轴方向 + 跨类工具替代点 | `UniAff`、`GAPartNet`、`FunKPoint`、`ManipVQA` | 统一为纯文本坐标与方向向量 VQA，不引入外挂分割头 |

### 桶 4：物理常识、野生视频因果与阶段失败归因（补齐另一半物理智能）
| 子任务 | SFT 输入 / 输出形态 | 核心开源数据源 / 合成来源 | 红队硬约束 |
| :--- | :--- | :--- | :--- |
| **乱序帧进度重排（零人工）** | **随机打乱顺序**的操作视频帧 $\rightarrow$ 推断每帧物理完成进度（0–100%） | `GVL` 构造法（可扫任意 YouTube DIY/做饭/折衣/Ego4D） | 必须打乱帧序，防止模型靠“数帧号”作弊 |
| **时间之箭 & 野生 3D 点轨** | ① 视频正/倒放反物理检测与原因；<br>② 给查询点+指令 $\rightarrow$ 预测物体未来 2D/3D 点轨或去抖动隐式动作 token | `Cosmos-Reason1-SFT`、`MolmoMotion-1M`（116 万野生视频）、`UniVLA` 思路、`SSv2`、`Ego4D (OSCC/PNR)` | 抽隐式动作时需滤除相机抖动与背景运动干扰 |
| **物体物理属性 & 阶段失败归因** | ① 质量/易碎性/软硬/液位定性判断；<br>② 阶段边界失败检测与 7 类根因归因（抓空/滑脱/偏移/错物等）+ 修正方向 | `PhysObjects`、`PhysBench`、`AHA (FailGen 4.9 万)`、`FailSafe`、`GuardianFail-36k`、`RoboVQA` (83 万) | ① **只做阶段边界复盘样本**，不造逐帧过度敏感挑刺样本（防部署高误报死循环）；<br>② 不强求单目 RGB 预测不可观测的摩擦系数/内部密度 |

---

## 4. SFT 混训的三条硬纪律

1. **System Prompt 子空间严格隔离（CP-SFT）**：机器人动作策略、4 桶代理刷题与通用 VQA 使用明确隔离的 System Prompt 与输出格式，防止多任务格式互串与通用能力覆写。
2. **动作 Token 防稀释**：对 `steps` 中的动作槽位与数值 token 施加显式 loss 加权（或 batch 级上采样，如 RT-2 思路），防止长 CoT / 长刷题把短动作梯度淹没。
3. **逐桶渐进验证，严禁一口气盲混**：实证表明无节制硬塞 4 桶代理任务会触发梯度冲突与负迁移；接入顺序严格遵循 **基线动作 + 通用 VQA $\rightarrow$ +桶 1（空间定位/轨迹）$\rightarrow$ +桶 2（相机）$\rightarrow$ +桶 3（本体/人手/铰接）$\rightarrow$ +桶 4（物理/野生视频）**，每加一桶通过 Topic 5 诊断探针确认净增益后再保留。

---

## 5. 与 Topic 5（Probe D）联动的消融对照规格

SFT 数据管线原生支持一键开关以下 4 组同底座对照实验，量化延迟-精度帕累托前沿：
1. **`No-Thinking`**：全量关闭 `<think>`，直出 `{progress, steps}`（对齐 nanoAstra 原版）；
2. **`Intent-Only`**：仅输出自然语言意图，不含 `check` 与 2D 锚点（复现 ECoT Naïve CoT 基线）；
3. **`Reasoning-Dropout-Fast`**：用本规范 50% Reasoning Dropout + 代理任务训练，推理期关 `<think>` 直出；
4. **`Reasoning-Dropout-Think`**：同权重，推理期开启极简 `<think>`（`check + 2D anchor/trace + plan`），重点验证杂乱/多干扰物/失败恢复场景的净增益。

---

## 6. 决策清单（已全部收敛）

- [x] 确定 `<think>` 必选要素（`check + 2D anchor/trace + plan`）、禁用项（禁止自然语言算厘米深度）及长度预算（常规 20–45 / 复杂 50–90 tokens）
- [x] 确定 `progress` 语义（当前活跃子任务）、输出顺序（`<think> -> progress -> steps`）、动作数值防捷径（整数分箱 + VLA-0 Action Masking + 轴角/6D 旋转）与长程小抄机制
- [x] 确定 2D 锚点/粗轨迹坐标系（全库 `0–1000` 归一化整数）及基于 TF/内外参的零人工投影合成管线
- [x] 确定 SFT 阶段 4 桶代理任务形态（空间定位轨迹 / 相机多视角 / 本体人手铰接 / 物理常识与野生视频因果）及对应红队避坑约束
- [x] 确定与 Topic 5 Probe D 对齐的 4 组因果消融对照方案
