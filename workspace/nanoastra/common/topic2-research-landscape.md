# Topic 2 调研参考库：纯 VLM 空间/相机/本体/物理代理任务、开源数据集与红队避坑（2024–2026）

- **定位**：供 Topic 2–5 随时检索的 10 路专题调研沉淀（涵盖纯自回归 VLM 空间推理、相机理解、本体/人手、物理常识/失败诊断、数值编码与混训避坑）。
- **关联定稿**：[Topic 2 详细规范](topic2-thinking-spatial-cot.md)｜[Topic 2 简版](../human/topic2-thinking-spatial-cot.md)

---

## 1. 关键实证结论速查（严格区分纯 VLM vs 外挂动作头 VLA）

| 维度 | 核心实证结论 | 代表论文（年份） |
| :--- | :--- | :--- |
| **纯文本 CoT 算深度** | 无空间锚定的普通文本 CoT 在距离/深度/布局任务上平均掉点 ~4%+（尺寸任务掉 8%–21%）；nanoAstra 开 Qwen 通用 thinking 同样掉成功率且破坏流式延迟 | VSI-Bench (2024–25)、CV-Bench、ECoT (CoRL 2024)、nanoAstra (`arXiv:2611.29338`) |
| **显式空间监督的真实机理** | 纯自回归 VLM（无外挂头）上，空间 CoT 的核心收益来自**训练期表征学习**；Reasoning Dropout ($p=0.5$) 推理期关 CoT 可提速 3×，在窄域几乎追平满血 ECoT（89.4% vs 90.8%），但在开放杂乱场景（BridgeData V2）仍需双档保留思考 | ECoT-Lite (2025)、Fast-ECoT (2025) |
| **坐标与轨迹格式** | ① 2D 坐标必须统一分辨率无关的 `0–1000` 归一化整数（Qwen2.5-VL 改绝对像素后易对齐翻车，Qwen3-VL 全面改回 `0–1000`）；<br>② 解耦 `(u, v, d)` 轨迹持续优于直接文本回归 3D `(x,y,z)`；<br>③ 认知地图必须由模型**主动输出生成**才涨点（MindCube：37.8% $\rightarrow$ 57.8%），静态地图当输入喂给它无增益 | RoboTracer (2025–26)、MindCube (2025–26)、Qwen3-VL、Gemini Robotics-ER |
| **纯文本动作防捷径** | 纯文本数字动作在 teacher forcing 下易学“看前几个数字续写后几个数字”的语言捷径而无视图像；随机遮蔽目标动作字符串部分字符（Action Masking）零架构改动即可在 LIBERO 达 94.7% | VLA-0 (NVIDIA, 2025.10) |
| **相机参数理解** | ① 在 prompt 文本里写内参矩阵、或先吐内参再吐深度，均不优于直接混训；<br>② 单图反推 FoV/Pitch/Roll 必须做随机裁剪+打乱长宽比堵死分辨率捷径；<br>③ 区分 Zoom（内参）vs Dolly（外参）必须 $\ge 8$ FPS（2 FPS 崩）；<br>④ 无绝对米制的 SfM 数据不可混考具体米数 | DepthLM (ICLR Oral)、VLM³ (`arXiv:2605.30561`)、Molmo3-CamIntr (2026.12)、CameraBench (`arXiv:2504.15376`)、CrossPoint-Bench (2025.12) |
| **本体与人手边界** | ① 遥操非视觉真值（位姿/夹爪/力）自动生成 VQA 显著优于泛化互联网 VQA；<br>② 通用 VLM 跑分与下游操作成功率几乎无相关；<br>③ **红队警钟**：把人手轨迹重映射后混进同一个机器人动作输出头会直接拉低真机成功率——人手数据只应做视觉/接触/指尖刷题代理任务 | Robo2VLM (NeurIPS 2025)、VLM4VLA (2025)、ThinkProprio (2026)、EGOWAM (2026)、X-Diffusion |
| **物理常识与失败归因** | ① 通用 VLM 物理常识存在非缩放性（Non-scaling），堆参数无法自然涌现；<br>② 仿真程序化扰动造失败归因样本可零样本迁移至真机（+21%~22% 下游闭环增益）；<br>③ **红队警钟**：逐帧纯视觉失败判别误报率高，容易触发回滚死循环，应限定在阶段边界 | PhysBench (ICLR 2025)、IntPhys 2 (2025)、Cosmos-Reason1 (`arXiv:2503.15558`)、AHA (ICLR 2025)、FailSafe (2025–26)、FailBench (2025) |
| **外挂动作头 VLA 警示（架构对照）** | 外挂 Flow-Matching 连续动作头反传的大方差梯度会导致末端层 MLP 深度表征崩塌（*From Recovery to Drop-off* 测的是 MolmoAct2-LIBERO）；纯文本 VLM 无此大方差连续头，但仍需 CP-SFT System Prompt 隔离与保留 VQA/空间锚点防遗忘 | From Recovery to Drop-off (`arXiv:2608.08904`)、Knowledge Insulation (`arXiv:2505.23705`)、nanoAstra (`arXiv:2611.29338`) |

---

## 2. 开源数据集全景索引（按 Topic 2 四桶归类）

### 桶 1：空间定位、Affordance、粗轨迹与认知地图
| 数据集 | 规模 | 核心任务 | 坐标/格式 | 备注/入口 |
| :--- | :--- | :--- | :--- | :--- |
| **PixMo-Points** | 2.38M QA / 223K 图 | 2D Pointing、定位、计数 | 归一化 2D 点序列 | HF: `allenai/pixmo-points` |
| **RoboPoint** | 1.43M 样本 / 8.2M QA | 2D 抓点、Affordance、空闲放置区 | 归一化 2D 点列表 | 含评测集 `wentao-yuan/where2place` |
| **RefSpatial** | **20M QA** | 3D 感知多步空间指代（31 关系，≤5 步） | 文本 CoT + 点坐标 | BAAI RoboRefer (NeurIPS 2025) |
| **TraceSpatial** | **30M QA** | 多步度量 3D 轨迹（≤9 步） | **解耦 `(u, v, d)` 序列** | BAAI RoboTracer (2025–26) |
| **ShareRobot** | 百万级 QA | 任务规划、Affordance、末端 2D 轨迹 | 归一化点/框/有序 2D 折线 | BAAI RoboBrain 生态 |
| **RoboAfford++** | 870K 图 / 2.0M QA | 物体/部位 Affordance、空闲区 | 指令 QA + 2D 点/区域 | 开源 |
| **SPAR-7M** | **7M QA**（4.5K 场景） | 33 类室内空间任务（相对深度/距离/视角） | JSON 对话 + 参考点坐标 | HF: `jasonzhango/SPAR-7M` |
| **VSI-590K** | 590K QA（45K 图 + 6K 视频） | 视频空间记忆、距离/尺寸/计数/认知地图 | 视频/图文指令 QA | Cambrian-S 开源 |
| **VST-P / VST-R** | 4.1M 感知 + 135K 推理 | 19 项空间技能、9-DoF 3D 框、RT-CoT | 文本 QA + 相机系 3D 框 | Visual Spatial Tuning (2025) |
| **MindCube** | 21K 题 | 受限视角空间心理模型（Map-Then-Reason） | 显式认知地图 + 推理 QA | 开源 |

### 桶 2：相机参数、运动与多视角几何
| 数据集 | 规模 | 真值标注 | 绝对米制 | 最适刷题任务 |
| :--- | :--- | :--- | :---: | :--- |
| **Molmo3-CamIntr** | 678K 图（494K 渲染+184K SfM） | 精确 FoV、Pitch、Roll | — | 单图反推内参/俯仰/滚转 |
| **CameraBench** | ~3,000 精选视频 | 电影级相机运动分类（含 Zoom vs Dolly） | — | ≥8 FPS 变焦 vs 移动辨别 |
| **ChangeIn** | 动态变焦真实视频（17–250mm） | 逐帧精确焦距 LUT | — | 逐帧 FoV 跟踪与 Zoom/Dolly |
| **CrossPoint-378K** | 900 场景 / 378K QA | 跨视角点对应 + 可见性/遮挡 | 随源 | 三步跨视角点对应 |
| **ScanNet++** | 460–1K 场景 / >3.7M 帧 | 激光对齐内外参 + 稠密深度 + 鱼眼/针孔 | **是** | 点对应、米制深度、相对位姿、内参 |
| **ARKitScenes** | 1.66K 场景 / 百万级帧 | 每帧 ARKit 内外参 + LiDAR 深度 + 3D 框 | **是** | 米制距离、相机运动 |
| **nuScenes** | 1,000 场景 × 6 环视相机 | 精确标定多相机外参 + LiDAR 深度 | **是** | 刚体多相机对应、尺度推理 |
| **Hypersim** | 461 场景 / 77K 帧 | 完美内外参 + 度量深度 + 法线 | **是** | 重力方向、内参、度量深度 |
| **DL3DV-10K** | 10.5K 视频 / 51.2M 帧 | COLMAP 稠密多视角轨迹 | **否** | 相对旋转/方向、跨视角对应 |
| **Co3D / uCO3D** | 19K–170K 物体环绕视频 | SfM 内外参 | **否** | 物体 360° 环绕对应 |
| **RealEstate10K** | ~80K 片段 / ~10M 帧 | SLAM/BA 连续相机轨迹 | **否** | 相对运动方向、运动分类 |
| **Ego-Exo4D** | 海量第一+多第三视角同步 | 多机位标定外参 + 技能标注 | 部分 | 极端视角切换、跨视角对应 |

### 桶 3：本体理解、人手/灵巧手与铰接物体
| 数据集 | 规模 / 特点 | 核心真值标注 | 适用刷题形态 |
| :--- | :--- | :--- | :--- |
| **Robo2VLM-1** | 17.6 万轨迹 $\rightarrow$ **68.47 万 VQA** | 遥操位姿、夹爪开度、力/力矩自动切分阶段 | 阶段/接触/空间交互 VQA |
| **Phys100K / EQA-phys** | 6 种机器人本体 | 可达域与物理约束问答 | 跨本体可达性与选臂 QA |
| **OakInk / OakInk2** | 多视角 + 第一人称复杂双手操作 | 3 层可供性 + 双手 MANO + 物体位姿 | 双手分工、功能抓取、预抓取转换 |
| **ARCTIC** | 百万帧双手操作铰接物 | 双手 MANO + 铰接变形 + **逐指密集接触图** | 逐指接触状态、双手稳定/操作分工 |
| **HOT3D** | 833 分钟第一人称多视角（Aria/Quest3） | 高精度 3D 手姿 + 相机轨迹 + 物体网格 | 第一人称 3D 指尖轨迹、重遮挡手物推理 |
| **EgoPHI** | 野外第一人称视频 | 单目 **3D 接触力分布** | 握持力度/受力方向 QA |
| **HOI4D / DexYCB / GigaHands** | RGB-D / 多视角手物交互 | 21 关节 3D 手部关键点 + 物体 6D 位姿 | 指尖 2D/3D 定位、抓取手型分类 |
| **UniAff / GAPartNet / FunKPoint** | 900 铰接物 + 600 工具 / 跨类功能点 | 部件框 + 抓握/功能点 + 旋转/平移轴向量 | 铰接开合方向、跨类工具替代对应点 |

### 桶 4：物理常识、野生视频因果与失败诊断
| 数据集 | 规模 | 核心任务/物理维度 | 备注 |
| :--- | :--- | :--- | :--- |
| **Cosmos-Reason1-SFT / Bench** | ~4M SFT / 1,214 评测 | 时间之箭、反物理、物体恒存 + 6 域具身推理 | NVIDIA 2025 |
| **MolmoMotion-1M** | **116 万段野生视频** | 单目 3D 追踪自动生成的未来 3D 点轨迹 | Ai2 2026 |
| **PhysObjects** | 数万人工 + 数十万自动 | 质量、易碎性、可变形性、容器液位/密封 | 静态物理属性接地 |
| **PhysBench / IntPhys 2 / Physion++** | 万级视频/仿真物理对 | 物理规律、VoE 实体不可穿透、隐含属性推断 | 物理常识评测与前向因果刷题 |
| **AHA (FailGen)** | ~49,000 失败图文对（79 任务） | 7 类操作失败检测与自由文本根因推理 | 仿真扰动合成，零样本迁真机 |
| **FailSafe / GuardianFail-36k** | 数万多视角扰动失败样本 | 规划/执行失败归因 + 修正方向 | 仅用于阶段边界复盘 |
| **RoboVQA** | **829,502 VQA 对** | 长程成功检测、过去/未来预测、重规划 | 视频输入比单帧降 19% 错误率 |
| **SSv2 / EPIC-KITCHENS / Ego4D** | 十万至数千小时野生视频 | 细粒度动作因果、OSCC 状态变化、PNR 不可逆转折点、GVL 乱序帧进度 | 零人工标注高杠杆预训练源 |
