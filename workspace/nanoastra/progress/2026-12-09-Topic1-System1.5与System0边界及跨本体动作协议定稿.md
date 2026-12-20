# 2026-12-09 Topic 1：System 1.5 与 System 0 边界及跨本体动作协议定稿

## 核心结论

1. **明确分层与工程铁律**：团队只做 **System 1.5（统一 VLM 基础模型）**；**不自研 System 0，只做复用，没有就等**。
2. **完成业界 5 类本体接口与灵巧手小脑现状查证**：
   - 智驾（Waymo EMMA / OpenEMMA / DriveVLM-Dual 等）必须耦合时间/运动学，以自车系定时间隔路点序列为统一最大公约数，可同时打通智驾与轮式/足式底盘。
   - 挖掘机（ETH HEAP / Baidu RAL）为慢速底盘 + 4-DoF 重载末端；轮式/足式人形（$\pi_{0.5}$ / GR00T-WBC / GEAR-SONIC）已收敛为解耦下半身速度+高度、上半身 6-DoF EEF。
   - 灵巧手小脑：`dex-retargeting` / `wuji-retargeting` 纯几何可用但无力控；`DexTrack` / `DexMimic` / `Dex-Supermimic` 通用跟踪 RL 刚破局但尚未开箱即用；触觉力控 RL 刚起步。因此 VLM 侧立刻切指尖 3D，底层先用 retargeting + 电流限幅过渡，待接触 RL 成熟后无痛替换。
3. **确定 `robo-vlm` 中 `Action100` 的重构方向**：
   - 核查 `repos/robo-vlm/src/robo_vlm/action/codec.py` 与 `action-json.schema.json`，确认现有 Action100 为固定 100 维（其中 68 维为关节角 `qpos`）。
   - 决策不再保留固定 100 维向量，彻底重构为按 `robot_card` 动态组合的 **3 类任务空间槽位协议**（`mobile` 路点 + `eef` 末端增量 + `hand` 夹爪/指尖 3D），全面移除关节角 `qpos`。
4. **明确异构 System 0 接入与防过拟合方案**：
   - 所有 System 0 以统一插件接口挂在 `robo-sim` / 真机执行侧，严禁进入 `robo-vlm`。
   - 离线 SFT 不依赖 System 0；在线 RL 与真机推理复用同一条“低频事件进 → 高频闭环跑 → 低频结果出”链路。
   - 针对在线 RL 绑定单一 System 0 的过拟合风险，采用“低频视觉闭环增量 + `robo-sim` 小脑参数随机化 + 多本体/多版本混训”三层防线。

## 产出文档

- 专题索引：[../index.md](../index.md)
- 人工评审简版：[../human/topic1-sys15-sys0-action-schema.md](../human/topic1-sys15-sys0-action-schema.md)
- 详细规范：[../common/topic1-sys15-sys0-action-schema.md](../common/topic1-sys15-sys0-action-schema.md)

## 下一步

- 进入 **Topic 2**：Thinking（Spatial CoT）设计与深度/空间推理的“铺开”。
