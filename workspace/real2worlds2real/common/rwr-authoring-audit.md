# RWR 资产编写规范审视

依据主工作区的 Real2Worlds2Real 提交 `576cbd561ad1853ee90b9a4c331d3029ee499687`。审视的问题是下一位作者接过一个资产时，能否找到代码里的形状、拼装和外观，并且独立修改、重建和验证。

## 上游现在怎么做

| 范围 | RWR 现行规范和实现 | 对资产库的启发 |
| --- | --- | --- |
| **Blender 入口** | 作者写无参 `build_scene()`。工具清理场景、加载脚本、调用函数，再生成 `.blend`、GLB、分部件信息和预览。作者声明 `real2sim_asset_kind`、`real2sim_front_axis`、`real2sim_up_axis`、`real2sim_units`，用米、Z 向上和有意义的部件名。最终验收单独查看声明检查及物理和视觉证据。[作者规范](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/skills/generate-editable-object/SKILL.md#L77) · [实际执行](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/blender_harness.py#L614) · [验收入口](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/artifacts.py#L254) | 沿用入口、单位和场景属性。统一作者实际编辑的入口文件，并规定从哪里找到各项定义。 |
| **参数和已有模板** | 度量建模路径读字面量 `PARAMS`，每个参数使用 `init`、`lo`、`hi`。可用 `FIXED` 放非拟合值，`build(params)` 负责建造。上游已有圆柱、杯子等刚体模板。工作区适配可以给简单刚体补出 `build_scene()`。多链接、关节或柔性绑定需要显式 Blender 入口。[参数解析器](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/calibrated_scene_reconstruction/scene/objects/blender/contract.py#L14) · [模板](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/calibrated_scene_reconstruction/assets/blender_kit.py#L5) · [入口适配](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/model_revision.py#L53) | 沿用参数表和显式构建函数，把两种入口接在同一份参数上。共用构造函数可以承载形状和材料规则。 |
| **部件、链接和关节** | 常规声明按对象名子串找所需部件。度量路径的 `LINKS` 声明物理链接、类型和确切网格名，检查网格归属互斥。`JOINTS` 描述父子链接、两端局部锚点、轴、限位、两端参考框和实际初始位置，也可随参数重算。度量路径用弧度和米。工作区预览在 Joint Empty 上读带符号局部轴、角度或米制限位，并采样后代网格运动。[常规声明检查](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/blender_harness.py#L578) · [度量链接和关节](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/skills/twin-model/references/native_representation.md#L5) · [预览字段](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/skills/review-articulation/SKILL.md#L10) | 沿用两端局部参考框。给可编辑部件、安装位置和外观表面独立的稳定名字。两条路径各自的格式从同一份装配生成。 |
| **多文件和资源** | 基础 `run_blender` 保存脚本文本为尝试目录里的 `agent_scene.py`，单次脚本文本上限 250 KB。上层 `object.revise` 已支持声明模型文件树并逐文件哈希。多文件构建先复制该版本，再用小启动脚本加载真实入口，保留子模块和相对路径。[单脚本执行](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/blender.py#L89) · [模型快照](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/real2sim_harness/model_revision.py#L25) · [文件树启动脚本](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/end_to_end/src/astra_e2e/model_modules.py#L263) | 沿用文件树快照与启动脚本。补资产目录约定和组件接口。 |
| **外观和导出** | 建模 skill 要求保留可见身份特征，同视角比对比例、缝线、开口和表面效果。外观 skill 用中性材质、侧光及法线诊断，并要求在目标渲染器中复查。USD 导出有玻璃和法线专项转写及检查，记录为 `visual.materials.json` 和 `visual.normals.json`。[外观审查](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/skills/improve-visual-realism/SKILL.md#L17) · [USD 导出](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/scripts/export_blend_for_isaac.py#L280) · [法线迁移](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/skills/improve-visual-realism/portable-surface-detail.md) | 沿用实际渲染验收。在作者源码中固定材质定义、表面区域和绑定的位置。 |

常规 Blender 预览的关节字段如下。字段在关节对象上，运动网格挂在其下方。

| `joint_type` | `joint_axis` | 限位字段 |
| --- | --- | --- |
| `revolute` | 关节局部轴，例如 `+X` | `lower_limit_degrees`、`upper_limit_degrees` |
| `prismatic` | 关节局部轴，例如 `-Y` | `lower_limit_m`、`upper_limit_m` |

度量路径另用 `LINKS` 和 `JOINTS`。这个提交的度量解析器接受 `fixed`、`revolute`、`prismatic`，用 `anchor0` 和 `anchor1` 表示两端局部锚点。可配对声明 `frame0` 和 `frame1`，以局部 wxyz 四元数表达参考框。移动关节还要有归一化的轴、限位和合法初始位置。[度量关节解析器](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/src/calibrated_scene_reconstruction/assets/mechanisms.py#L252)

## 需要补齐的规则

1. **从入口找到修改点。** 上游已经约定可执行函数、元数据和版本快照。资产库进一步约定 `model.py` 的装配入口，以及部件模块、材质和资源的位置。
2. **组件有可以对接的局部安装位置。** 在真实关节框之外，把普通安装位置也做成具名组件输出。替换门板时，可以找到门板自己的铰链侧和把手孔，父级装配负责决定它接到整机哪里。
3. **按明确 ID 检查部件。** 在 Blender 4.5.3 实跑上游检查，期望部件 `handle` 匹配了名为 `unrelated_handle_placeholder` 的网格。加了合法滑轨属性的测试件则测到 0.15 m 几何位移。部件身份登记和目标仿真的关节功能需要各自的证据。
4. **保留真实的连接类型。** 这个提交的工作区预览接受 `prismatic`。常规 Blender 到 PhysX 的关节写入循环只接收 `revolute` 和 `continuous`。洗碗机样板在 Blender 里可编辑，在原生 USD 中保留滑轨。编写规范保留真实连接，由目标适配器报告实际支持。[PhysX 写入条件](https://github.com/real2worlds2real/real2worlds2real/blob/576cbd561ad1853ee90b9a4c331d3029ee499687/real2sim/scripts/author_physx_articulation.py#L180) · [本机样板](../progress/2026-11-28-洗碗机样板交接.md)
5. **按表面位置替换外观。** 洗碗机源文件的多个网格共用同一个材质和贴图。编写规范应既能保留共享，也能通过名字定位门板的某片面并单独换材质。用代码明确面区域、材质定义和绑定关系，把源和目标渲染的对照留给验收。

实跑还确认了度量参数的范围检查、简单刚体的无参入口适配，以及更改一个子模块会改变整个模型树的修订身份。用上游的文件树启动脚本和 Blender 加载器实跑，`agent_scene.py` 移到尝试目录后仍能导入部件模块并读取原相对路径资源。Blender 探针覆盖的是工作区构建和预览接口。

具体编写规则见[资产编写规范 v0.1](asset-authoring-spec.md)。
