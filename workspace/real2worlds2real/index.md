# Real2Worlds2Real

范围是将本机已有资产接入 Real2Worlds2Real 的可编辑建模和仿真流程。组件在 `code/real2worlds2real/`，本地作业入口见 `adapters/local-gpu/README.md`。WorldBuilder 独立工程已拆出至 [WorldBuilder](../worldbuilder/index.md)。

## 人工评审

- [资产编写规范简版](human/index.md)
- [资产重建与验收](human/asset-rebuild.md)
- [机器人资产与外观验收](human/robot-library-fidelity.md)
- [机器人材质优化工作流](human/robot-material-workflow.md)
- [机械臂物理验证](human/arm-physics-verification.md)
- [机械臂视觉真实度 Builder 工作区](../../code/robot-arm-fidelity/AGENTS.md)
- [Video2Sim 通用工作流提示词](human/video2sim-prompts.md)
- [视频建场 Agent 工具速查](human/video-scene-agent-tools.md)
- [WorldBuilder 代码审查简版](human/worldbuilder-code-audit.md)

## 详细规范（供 agent）

- [RWR 资产编写规范审视](common/rwr-authoring-audit.md)
- [从实拍重建可复用的三维外观 skill](common/reconstruct-appearance-from-photos/SKILL.md)
- [资产编写规范 v0.1](common/asset-authoring-spec.md)
- [机械臂物理验证规范 v0.1](common/arm-physics-verification.md)
- [机械臂是否套用 object 资产规范](common/arm-vs-object-spec.md)
- [RWR 资产重建 skill](../../code/real2worlds2real/real2sim/skills/rebuild-library-asset/SKILL.md)
- [WorldBuilder 统一工程说明](../../code/WorldBuilder/README.md)

## 进展

- [2026-12-03 WorldBuilder 代码审查：门控、等级、包化与扩展性](progress/2026-12-03-WorldBuilder代码审查.md)
- [2026-12-02 WorldBuilder 三工作流耦合与统一资产库落地](progress/2026-12-02-WorldBuilder三工作流耦合.md)

- [2026-12-01 材质方案 A 在冻结的 200 件 bench 上的转写、独立验证和下游构建](../../runs/asset-rebuild/semantic-slots-bench200-20261201/README.md)
- [2026-12-01 三个工作流试跑复核与待办](progress/2026-12-01-三个工作流试跑复核.md)
- [2026-11-28 洗碗机样板交接](progress/2026-11-28-洗碗机样板交接.md)
- [2026-11-29 资产重建抽样](progress/2026-11-29-资产重建抽样.md)
- [2026-11-29 机器人材质与原包](progress/2026-11-29-机器人材质与原包.md)
- [2026-11-29 机器人多视角灯光与材质](progress/2026-11-29-机器人多视角灯光与材质.md)
- [2026-11-29 Panda 实拍环绕与厂商原包](progress/2026-11-29-Panda-实拍环绕与厂商原包.md)
- [2026-11-30 旧款 UR5 铝管材质与实拍附件](progress/2026-11-30-UR5铝管与附件.md)
- [2026-11-30 UR5 整机与全视角评审](progress/2026-11-30-UR5整机建模与LPIPS.md)
- [2026-12-01 UR5 盖面刻纹与前臂绑带](progress/2026-12-01-UR5盖面刻纹与前臂绑带.md)
- [2026-12-01 UR5 蓝盖刻纹与螺丝座](progress/2026-12-01-UR5蓝盖刻纹与螺丝座.md)
- [2026-12-01 UR5 腕部铝环与连续评审](progress/2026-12-01-UR5腕部铝环与连续评审.md)
- [2026-12-01 UR5 前臂管端接缝](progress/2026-12-01-UR5前臂管端接缝.md)
- [2026-12-01 UR5 腕环侧视与台面反射](progress/2026-12-01-UR5腕环侧视与台面反射.md)
- [2026-12-01 UR5 实拍重建路径、资料来源与用户纠偏复盘](progress/2026-12-01-UR5实拍重建路径复盘.md)
- [2026-12-01 UR5 物理参数真机验证](progress/2026-12-01-UR5物理参数真机验证.md)
- [2026-12-02 机械臂物理验证：单臂收尾、通用化与接入设计](progress/2026-12-02-机械臂物理通用流程.md)
