# Topic 4 详细规范：全局数据配比（Data Mixture）与“相机理解”激发

- **状态**：占位待讨论（2026-12-09）
- **人工简版**：[human/topic4-data-mixture-camera-understanding.md](../human/topic4-data-mixture-camera-understanding.md)
- **前置依赖**：[Topic 1 详细规范](topic1-sys15-sys0-action-schema.md)、[Topic 3 详细规范](topic3-sft-data-closed-loop-recovery-dynamics.md)

---

## 1. 背景与基线参考

NanoAstra 原版 CP-SFT 采用：
- 机器人数据：5,310.5 小时（实机 + 手持夹爪，约 818K episodes / 14.9M samples），占 **62.7% trainable tokens**；
- 通用 VQA：1.55M Honey-Data-V2，占 **37.3% trainable tokens**；
- 借助专属 system prompt 隔离输出空间，兼顾操作能力与通用 VLM 能力保持。

我们的目标是将其扩展为**多本体物理智能基础模型**，同时补齐原版在**空间尺度/相机外参泛化**和**多本体数据不均衡**上的短板。

---

## 2. 待讨论的配比维度

### 2.1 四大桶数据构成与 Token 级计量
由于通用 VQA 多为长对话、操作 JSON 较短，必须统一以 **trainable tokens**（而非样本条数）作为主配比口径，同时监控各桶 epoch 数避免过拟合：
1. **桶 A：多本体正向 Policy 数据**（双臂、轮式/足式、手持夹爪/UMI、灵巧手、挖掘机、智驾 `mobile` 路点）。
2. **桶 B：机器人衍生因果与纠错数据**（Topic 3 的坏上下文纠错、前向物理推演、逆向动力学 QA）。
3. **桶 C：具身空间与相机几何基础数据**（SpatialVLM / RoboPoint 类 2D/3D Grounding、相对距离/尺度 QA、基于自有 TF 树自动生成的头-腕双视角对应与 3D Offset QA、人类 Egocentric 操作视频）。
4. **桶 D：通用 VQA / 通用多模态推理数据**（防止语言、常识、OCR、长程推理灾难性遗忘）。

### 2.2 激发“相机理解”的具体数据机制
- **输入侧**：讨论 `robot_card` 中相机元信息（相机角色名、粗略安装方位、是否提供内参/FOV）的标准化格式；
- **数据侧**：
  - 利用标定外参 + TF 树自动批量合成：同一物体在头/腕视角下的对应关系、夹爪与目标在基座系下的 3D 相对偏移；
  - 仿真采集期主动做相机位姿、高度、俯仰角、FOV 随机化；
  - 评估图像 crop/resize 增强对等效焦距变化的影响（需确保动作真值与视觉尺度语义自洽，不破坏几何一致性）。

### 2.3 跨本体不均衡与智驾数据接入
- 智驾数据、手持 UMI 数据、真机遥操、灵巧手、工程车数据体量可能相差 2–3 个数量级；
- 需确定本体级/槽位级采样策略（如 $p_i \propto N_i^lpha$ 温度采样），并验证智驾数据是否对操作任务的 3D 空间与时序预测产生正向迁移。

### 2.4 单阶段 CP-SFT vs. 两阶段退火（Cooldown）
- 讨论是否采用：
  - Stage 1：全量四桶混训（高比例通用 + 空间 + 跨本体）；
  - Stage 2：轻量退火（提高高精真机/高质量空间 CoT 与闭环纠错比例，同时保留适量通用 VQA 防退化）。

---

## 3. 待决策清单（讨论时逐项打勾）

- [ ] 确定 A / B / C / D 四大桶的初始 trainable token 配比及消融实验点
- [ ] 确定多本体（含智驾、手持夹爪、仿真、真机）的采样权重与接入优先级
- [ ] 确定 `robot_card` 中相机信息的表达规范及 TF 树自动空间 QA 生成规格
- [ ] 确定通用 VQA 与空间基础数据集的具体候选清单
- [ ] 确定单阶段 vs. 两阶段退火训练策略及防遗忘监控指标（通用 VQA benchmark 红线）
