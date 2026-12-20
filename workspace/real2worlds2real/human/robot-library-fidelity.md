# 机器人资产与外观验收

机器人原包、原生仿真资产和社区材质改进已开始分批入库。外观验收还在进行，现有证据可判断部分机型的差距来自灯光、几何对齐还是材质。

- [总索引](../../../runs/real2worlds2real/robot-library-fidelity/inventory/catalog.json) · [型号表](../../../runs/real2worlds2real/robot-library-fidelity/inventory/models.csv)
- [工业臂及夹爪原包](../../../runs/real2worlds2real/robot-library-fidelity/intake-industrial/manifest.json) · [人形、四足、移动机器人和灵巧手](../../../runs/real2worlds2real/robot-library-fidelity/intake-mobile-hands/model-catalog.json)
- [现场验收协议](../../../runs/real2worlds2real/robot-library-fidelity/verification/protocol.md) · [三款既有原生模型的补算基线](../../../runs/real2worlds2real/robot-library-fidelity/verification/baseline-results.json)
- [FANUC 固定姿态的光照消融](../../../runs/real2worlds2real/robot-library-fidelity/verification/fanuc-light-material-results.json) · [固定灯光下的材质参数扫描](../../../runs/real2worlds2real/robot-library-fidelity/verification/fanuc-material-selection.json)
- [FR3 厂商模型与 SuperDex 材质对应](../../../runs/real2worlds2real/robot-library-fidelity/visual-derivatives/fr3-oem-superdex-material-mapping.json) · [UR5 扫描的数据划分核对](../../../runs/real2worlds2real/robot-library-fidelity/visual-derivatives/evidence/splatsim-ur5-comparability-audit.json)
- [FANUC 实拍、原生材质与改版对照](../../../runs/real2worlds2real/robot-library-fidelity/verification/fanuc-material-comparison.png) · [材质覆盖 USD](../../../runs/real2worlds2real/robot-library-fidelity/verification/derivatives/fanuc-crx10ial/experimental-materials.usda)
- [FANUC 新实拍同灯光对照](../../../runs/real2worlds2real/robot-library-fidelity/verification/fanuc-round2/holdout-comparison.png) · [旧款 UR5 五个留出角度](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-round2/holdout-comparison.png)
- [2F‑85 蓝色状态灯细节](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-round2/detail-led-closeups.png) · [UR5 曲面铭牌贴图细节](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-round2/detail-label-closeups.png)
- [Panda 多机位原生与拟合灯光对照](../../../runs/real2worlds2real/robot-library-fidelity/verification/dream-panda-round1/transfer-comparison.png) · [Panda 罩壳材质留出指标](../../../runs/real2worlds2real/robot-library-fidelity/verification/dream-panda-round1/material-holdout-results.json)
- [Panda 线缆、指尖垫和指示灯对照](../../../runs/real2worlds2real/robot-library-fidelity/verification/dream-panda-round1/appearance-comparison.png)

本批验收要求逐视角满足 LPIPS < 0.10、SSIM ≥ 0.90 和 PSNR ≥ 28 dB，同时检查轮廓一致性和视角覆盖。厂商包和 SDK 的“已保留”记录只表示拿到了相应字节。是否可加载、关节是否能动作、外观是否达标各有独立的验收证据。
