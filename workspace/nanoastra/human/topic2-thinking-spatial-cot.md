# Topic 2 简版：SFT 阶段的 Thinking 与空间/相机/本体代理任务数据设计

**结论**：推理期**彻底放弃**用自然语言硬算厘米深度（实证掉点且拖慢延迟），把 3D 几何感交给**“训练期 4 桶代理任务喂饱隐空间 + 推理期低维增量多步视觉闭环”**；动作样本采用 **Reasoning Dropout 双档格式**（极简 3 行 `<think>` 与空思考直出混训），配合 **VLA-0 动作随机遮字** 防偷懒，并严格执行红队止损线。

---

## 1. 动作样本里的 `<think>` 与数值怎么造？

- **双档混合（Reasoning Dropout）**：同一批动作数据一部分带极简 `<think>`，一部分空 `<think>` 直出 `{"progress": ..., "steps": [...]}`。
  - 带思考时只留 3 行：**① `check`**（看当前图验收上步成没成，治 `progress` 乱跳）、**② `anchor / trace`**（`0–1000` 归一化目标/末端 2D 点，或 3–5 点 2D 粗轨迹）、**③ `plan`**（一句话策略，如“先对齐 XY 再下降 Z”）。
  - 顺序严格为 **`<think>` $\rightarrow$ `progress`（当前活跃子任务）$\rightarrow$ `steps`**。
- **动作数值与防漂移**：
  - 统一整数分箱 + **随机遮字（VLA-0 Action Masking）**，逼模型必须看图补全动作，不能靠前几个数字做文字接龙；
  - 旋转用**小步增量轴角或 6D 旋转**，弃欧拉角；
  - 长程状态用极短**文本小抄（`Notes-to-Self`）**记计数/已查区域，**严禁把原始高频历史动作原样拼进上下文**。

---

## 2. 训练期喂饱隐空间的 4 桶 SFT 代理任务（纯文本 NTP，不改架构、不 P 图）

| 桶 | 核心刷题内容 | 主要数据源 / 合成来源 | 必须守住的红队避坑线 |
| :--- | :--- | :--- | :--- |
| **1. 空间定位与粗轨迹**（主力） | 2D 点定位/抓点、2D 或 `(u,v,d)` 粗轨迹、比远近（相对深度排序）、自己画简易认知地图再答题 | `PixMo-Points`、`RoboPoint`、`TraceSpatial`、`SPAR-7M`、`VSI-590K`、`MindCube` + 自有仿真投影 | **不画稠密深度图**；**不单训孤立 3D 框**；全库 2D 坐标死守 `0–1000` 归一化整数 |
| **2. 相机与多视角理解** | 单图反推 FoV/俯仰/滚转；$\ge 8$ FPS 区分变焦 vs 相机移动；跨相机找同一点 + 判遮挡 | `Molmo3-CamIntr`、`CameraBench`、`CrossPoint-378K`、`ScanNet++`、`ARKitScenes`、`nuScenes`、`DL3DV` | ① 单图反推必做随机裁剪+打乱长宽比防作弊；<br>② 无绝对米制的数据（`DL3DV/RealEstate10K/Co3D`）**绝不混考具体米数** |
| **3. 本体感、人手与铰接物** | 遥操物理真值自动 QA（接触/开合/阶段）；URDF/可达性 + 轻量写代码算 FK/IK；人手指尖/逐指接触/双手分工；门/抽屉/旋钮旋转轴与工具功能点 | `Robo2VLM-1`、`OakInk2`、`ARCTIC`、`HOT3D`、`UniAff`、`FunKPoint` + 自有仿真 TF/URDF | **人手数据只做视觉/接触/指尖刷题，绝不混进机器人动作输出空间**（防真机负迁移）；纯 NTP 不直接回归高精度关节角 |
| **4. 物理常识与野生视频因果** | 乱序帧猜进度（防数帧号）；视频正倒放“时间之箭”；野生视频自动 3D 点轨；物体物理属性 + 阶段边界失败归因 | `GVL` 乱序构造、`Cosmos-Reason1-SFT`、`MolmoMotion-1M`、`PhysObjects`、`AHA / FailSafe`、`SSv2`、`Ego4D` | 失败诊断只做**阶段边界复盘**，不造逐帧过度敏感挑刺样本（防误报死循环） |

---

## 3. SFT 混训 3 条纪律

1. **System Prompt 隔离**：动作输出与刷题/通用 VQA 用不同 System Prompt 严格隔离（CP-SFT）。
2. **动作 Token 防稀释**：对动作 token 显式加权或 batch 上采样，防长刷题淹没短动作梯度。
3. **逐桶消融、绝不盲混**：按 **桶 1 $\rightarrow$ 桶 2 $\rightarrow$ 桶 3 $\rightarrow$ 桶 4** 依次加入并用 Topic 5 探针验收，谁真涨点留谁。

---

详细规范与字段定义见：[Topic 2 详细规范](../common/topic2-thinking-spatial-cot.md)；10 路调研完整论文与数据集索引见：[Topic 2 调研参考库](../common/topic2-research-landscape.md)。
