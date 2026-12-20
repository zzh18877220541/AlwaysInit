# 2026-12-09 Topic 2：SFT 空间推理 Thinking 与代理任务数据设计定稿

## 核心结论

1. **理清 nanoAstra 原版断层与纯 VLM 空间表征分工**：
   - 核查 `arXiv:2611.29338` 与 `Hugo-AGI/nanoAstra`，确认原版仅输出 `progress + steps` 并关闭通用 thinking（`enable_thinking: false`），因而缺少中间空间锚定且存在 `progress drift`。
   - 基于 VSI-Bench / ECoT-Lite / VLM³ / VLA-0 等纯自回归 VLM 实证，确立核心原则：**推理期放弃自然语言算厘米深度，将连续 3D 几何交给“训练期代理任务喂饱隐空间 + 推理期低维任务空间增量多步闭环”**。
2. **定稿动作样本的 SFT `<think>` 与数值表达规范**：
   - 采用 **Reasoning Dropout 双档混合格式**（带思考 vs 空思考直出），`<think>` 仅保留 3 行极简要素：`check`（上步视觉验收）+ `anchor / trace`（`0–1000` 归一化 2D 点或 3–5 点 2D 粗轨迹）+ `plan`（轴向/避障策略）。
   - 严格顺序 `<think> -> progress（当前活跃子任务）-> steps`；动作数值采用统一整数分箱 + **VLA-0 Action Masking** 防数字续写捷径，旋转采用小步轴角或 6D 旋转（弃欧拉角），长程记忆采用极短文本小抄（`Notes-to-Self`）替代高频历史动作拼接。
3. **完成 10 路专项文献调研并收敛 SFT 四桶代理任务（不改架构、不 P 图、全纯文本 NTP）**：
   - **桶 1（空间定位与粗轨迹）**：2D Pointing/Affordance、2D/`(u,v,d)` 粗轨迹、稀疏相对深度排序、主动输出简易认知地图（禁稠密深度图、禁孤立 3D 框）。
   - **桶 2（相机与多视角理解）**：单图反推 FoV/Pitch/Roll（必做随机裁剪+长宽比扰动）、$\ge 8$ FPS 区分变焦 vs 移动、跨相机三步点对应（无米制数据禁混考米数）。
   - **桶 3（本体感、人手与铰接物）**：遥操物理真值 QA、URDF/可达性与轻量 FK/IK 代码配菜、人手 3D 指尖/逐指接触/双手分工刷题（严格隔离，绝不混入机器人动作输出空间）、铰接物旋转轴与工具功能点。
   - **桶 4（物理常识与野生视频因果）**：GVL 乱序帧猜进度、Cosmos-Reason1 时间之箭、野生 3D 点轨、PhysObjects 物理属性与阶段边界失败归因（不做逐帧过度敏感挑刺）。
4. **确立 SFT 混训三条纪律与 Topic 5 Probe D 四组消融对照**：System Prompt 子空间隔离（CP-SFT）、动作 token 防稀释、按桶 1→4 逐桶消融接入。

## 产出文档

- 专题索引：[../index.md](../index.md)
- 人工评审简版：[../human/topic2-thinking-spatial-cot.md](../human/topic2-thinking-spatial-cot.md)
- 详细规范：[../common/topic2-thinking-spatial-cot.md](../common/topic2-thinking-spatial-cot.md)
- 10 路调研参考库：[../common/topic2-research-landscape.md](../common/topic2-research-landscape.md)

## 下一步

- 进入 **Topic 3**：单条机器人数据的“一鱼多吃”——闭环重切分、坏上下文纠错与前向/逆向物理推演。
