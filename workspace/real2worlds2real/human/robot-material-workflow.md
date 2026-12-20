# 机器人材质优化工作流

先对照同机位的实拍和渲染，指出哪一个实物零件缺了、装错了或表面做错了。用其他实拍角度核对这个判断，再手动修改对应零件，最后用整机指标验收。

旧款 UR5 后续从新版分件模型继续。铭牌、条码和印字只把能看清的固定图案放进贴图；裸铝管和关节壳共用各自的材质，由现场光照和观察方向产生明暗。更换走线后，按相邻臂节核对当前仍可见的旧线段，把整条线从一个接头追到另一个接头，再从侧面检查扎带和套管。 [蓝盖刻纹提交的分件模型](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-assembly-lpips/ur5-factory-lids-t10-stage.usda) · [历次模型与验收进展](../index.md#进展)

旧款 UR5 的线束可以这样检查。沿照片里的黑色线缆辨认固定点，找出白色扎带绕管的位置、扣头、线缆离开管壁后的弯曲和可见接头。分别建圆截面黑色线皮、薄带和扣头，给每件指定自己的材质。遮住的路径可以估计，记录哪一段是推断。换角度检查扎带是否确实压住线；单独隐藏附件，检查下面是否仍是一根表面干净的完整圆管。同款机械臂共用本体，每台实物可以有自己的安装配置。

每次修改应能说清照片依据和改动的实物量，例如扎带宽度、线缆直径或金属表面的粗糙度。整机 LPIPS 用来检验修改结果。分数下降但黑线变灰、圆管出现凹凸时，退回该改动，重新找差异来自哪个零件。

1. 固定实物配置、原生模型、部件绑定、相机内外参和关节姿态。用开发照片与未参与本轮选型的验证照片建立清单。由实拍标注可见机器人与临时附件。保留掩膜和原始照片。
2. 在原生模型上核对轮廓与实拍。估算轮廓导致的 PSNR 上限。对材质实验固定几何，相机响应、曝光和灯光在同一组对照中也保持一致。
3. 从开发照片估计一个所有机位共享的反射环境，记录实测方向和推断区域。先看轮廓内部的亮带，再看整机。对圆管沿 CAD 轴取样，先在开发实拍中标出绑带、线缆、铭牌，再用裸露金属的亮带判断材质改动。报告横截面亮度曲线、亮带中心、宽度、对比度以及各部件被细节遮住的取样比例。
4. 在相同场景里同时渲染原生、上一轮版本和库内候选，确认贴图已解析、UV 可用、材质已绑定到预期表面。只在开发视角调整粗糙度、金属度或表面纹理。保存材质层和每项对照。
5. 冻结材质、灯光、相机响应、评测程序及输入哈希，再运行验证集。逐视角报告部件结果和整机 masked LPIPS、SSIM、PSNR、轮廓 IoU。裸材质诊断与原协议整机评分各保留一份。厂商铭牌、固定走线和安装带按其实际归属进入本体或工位配置层。整机验收采用原有豁免规则。跨渲染器分别报告。根据验证图改动过的方案，使用新照片复核。
6. 交付可组合到原生可动模型的 USD 层、可直接打开的模型入口、实拍对照图和逐视角数据。重新加载交付件，核对网格、世界变换、关节和碰撞。整机验收仍按原逐视角协议执行。

### 每份提交的独立评审

原生 RTX 渲染完成后，在 UR5 验收目录运行 `bash accept_assembly_submission.sh <冻结批次名>`。它逐机位计算两套轮廓的 LPIPS，写出热图，再自动调用同一位外观 reviewer。[完整验收入口](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-assembly-lpips/accept_assembly_submission.sh)

达到目标和未达标的提交都会送审。首次新建独立 Codex 会话，随后的每份提交用保存的会话 ID 执行 `codex exec resume`。提交给 reviewer 的只有本版入口，查看范围和判断方式由它自己决定。建模者读完意见后，回到实拍核实，再决定下一轮改什么。

同一份冻结提交重复执行会读回已有意见。评审中断时用原批次重试，沿用已经建立的会话。原始 LPIPS 与 reviewer 意见分别保存。[Reviewer 提示词](../common/robot-appearance-reviewer.md) · [评审入口](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-assembly-lpips/run_appearance_reviewer.py) · [评审记录](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-assembly-lpips/manual-assembly/appearance-reviews/) · [首次实审意见](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-assembly-lpips/manual-assembly/appearance-reviews/e0cc2a71976c6e11b228b9c75abba6435e9b0bd9a1827d6c41513f7409d34c9e/review.md)

[UR5 的实验规格与固定数据划分](../../../runs/real2worlds2real/robot-library-fidelity/verification/ur5-reflections-20261130/protocol.json) · [整机外观验收协议](../../../runs/real2worlds2real/robot-library-fidelity/verification/protocol.md)
