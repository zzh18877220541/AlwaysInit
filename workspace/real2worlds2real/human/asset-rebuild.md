# 资产重建与验收 v1

**所有阶段共用已有的 RWR 资产代码规范。程序先转写、验格式、验默认效果。agent 接手具体问题和改参任务，最终由程序独立复验。**

| 顺序 | 谁做、交付什么 |
| --- | --- |
| 1. 原样转写（程序） | 每件资产一个任务，锁定原件版本。程序按同一模板生成包，复用网格、材质图和原生物理。登记 UUID 与源路径别名，标记 `semantic_status = "raw_transcribed"`。 |
| 2. 验格式（程序） | 程序查目录、文件内声明、函数签名、部件和表面引用、材质配方 (`semantic-slots/v1`) 与绑定、物理合法性 (`physics-schema/v1`)。指出哪个文件、哪个字段有问题。 |
| 3. 验默认版与多视角视觉回归（程序） | 程序独立构建原件和候选，查几何、装配与原生求解器/MuJoCo 试跑，并由 `visual_verify.py` 执行多视角 Blender Cycles / MuJoCo EGL 配对渲染与贴图/品红/轮廓 IoU 回归（重点标出 `built_source_gaps` 的视觉差异与缺失贴图）。 |
| 4. 语义补全、修补与物理交互闭环（agent） | agent 结合多视角渲染图与零件树完成：① **语义标注、分类与别名**（核准 `kind`、`front_axis`，补齐 `category`、`tags`、中英文/领域别名、`description` 与语义化部件/材质名，置为 `agent_annotated`）；② 修补程序轮发现的视觉/材质缺口或结构问题；③ 验证交互式物理（推拉/开关动作、惯量质量合理性、严禁关闭物理或隐藏真实零件）与可改参部件。 |
| 5. 程序独立复验与重回资产库 | agent 写明改什么、哪些结果应变、哪些应保持。程序开启 `require_semantics=True` 从正式入口重建默认版和变体并复验全部适用门槛；全部通过后才重新接收回资产库。 |

**怎么启动和循环。** 给分发器一份资产清单和本次要验的能力，每件资产独立运行。程序先转写并做两轮验证。有可修问题或改参任务，就把当前包和报告交给 agent。每次交回都由程序复验，仍失败就带新读数再次退回。通过即收件，外部条件不足就挂起，条件补齐后从当前包续跑。用尽任务指定的尝试次数仍失败，保留最后报告，继续处理其他资产。

**验收按能力记。** 默认保真、动作、碰撞、物理和每项改参各有结果。实测超差记失败，缺证据记阻塞，确实不适用写原因。经验库按同类部件和动作查漏。只有适用的必查项全部通过，才接收本次任务。

**当前进度。** 已将 Phase 1 转写改造为「方案一：拆件真拼装 + 单数据源真编译」（`decomposed_io.py` / `decomposed_runtime.py`）：几何拆成 Z-up 米制 `.npz` 网格、贴图解包进 `object/resources/`、包内零拷贝框架文件；同时抽取出真实语义部件 `PARTS`、关节连接 `CONNECTIONS` 与数值级物理 `PHYSICS`，`build_runtime()` 从 Python + `resources/` 真编译导出独立 USD/GLB/URDF/MJCF（不再用 `subLayer` / 原文件拷贝占位），并保持 `semantic-slots/v1`（1 个 `shader_type` + 93 语义槽）材质校验与跨资产 UUID 复用。[历史 200 件 pilot 记录](../../../runs/asset-rebuild/semantic-slots-bench200-20261201/README.md)

[统一代码规范](../common/asset-authoring-spec.md) · [模板](../../../code/real2worlds2real/real2sim/skills/rebuild-library-asset/assets/model.py.txt) · [具体验收与两个例子](asset-rebuild-acceptance-design.md) · [夹爪改参实测](../../../runs/real2worlds2real/robotiq-shape-physx-section-2026-11-30/attempts/c1d1c23ecf7343b9a90c8a6cdf68e3ad/outputs/width.json)
