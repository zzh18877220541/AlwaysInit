# RW2R 视频建场 Agent 工具速查

**普通刚体场景的主线是装配、跑仿真、验收。** 新建物体时才进入单物体建模和验收。视频有几个可用角度、有没有尺度参照，决定前面要用哪些相机和轮廓工具。

按 `a407742` 的第二套外部 Agent 流程。场景任务能调 29 个工具，单物体任务能调 39 个，其中 22 个共用。**主线**表示当前常规流程用到，**按需**取决于画面和检查目标，**专项**用于特殊物体、额外运动检查或场景变体。范围是普通刚体建场，动作另行提供。

**先读哪几个。** 已有可用资产时，从 `assemble_scene` → `run_scene_simulation` → `verify_scene` 看起。要新建方块，再看 `build_scene_object` 和单物体表的前五项。固定机位先看单相机和轮廓，绕拍有多角度时再选多视角对齐工具。

## 整场工具 7 个

| 工具 | 用什么 | 输入 | 输出 | 效果和何时用 |
| --- | --- | --- | --- | --- |
| `build_scene_object` | 物体任务工作区 | 物体目标和选好的参考画面 | 子任务，验收后返回资产包 | **主线**。要新建杯子或方块时用。有合适的现成资产可直接装配。 |
| `assemble_scene` | OpenUSD 装配 | 资产、摆放位置、支撑面、背景清单 | `scene.usda` 和依赖文件 | **主线**。把零件放进同一个仿真世界。 |
| `run_scene_simulation` | 已配置的仿真器 | 场景 ID、运行设置 | 仿真报告、图像、可选视频 | **主线**。实测加载、碰撞、关节等是否正常。 |
| `verify_scene` | 仿真记录、独立首帧和四帧 LPIPS | 第一次给场景和回放证据，第二次交 Astra 的判断和修改方案 | 原视频与回放、四帧对比和分数、Astra 的反馈 | **主线**。分数达标与否都要评审。LPIPS 阈值为 0.10，数值验证和 Astra 都通过才写 `final_scene.json`。 |
| `plan_scene_physics` | 物体和接触类型规则 | 刚体、布等类型，预期接触 | 建议后端和所需能力 | **按需**。帮 Agent 判断选 PhysX 还是 Newton 等后端。 |
| `build_scene_background` | Blender 脚本 | Agent 写的 `build_scene()` | 可编辑背景、USD、预览图 | **按需**。做桌面和房间的外观，承托碰撞由装配清单另给。 |
| `run_gaussian_background` | 3D Gaussian 数据和可选训练器 | 背景数据及处理或训练配置 | 场景可引用的 Gaussian 背景 | **按需**。有足够角度、希望贴近房间实拍外观时用。 |

整场接口与示例见[场景工具定义](../../../code/real2worlds2real/real2sim/src/real2sim_harness/scene_agent.py)和[装配与运行说明](../../../code/real2worlds2real/real2sim/docs/SCENES.md)。

## 相机、形状和外观共用工具 14 个

| 工具 | 用什么 | 输入 | 输出 | 效果和何时用 |
| --- | --- | --- | --- | --- |
| `solve_reference_camera` | OpenCV PnP | 模型上的三维点和图里对应的像素 | 相机位置、朝向和投影误差 | **按需**。把一个镜头对到已有模型或场景上。 |
| `calibrate_measurement_camera` | ChArUco 标定板 | 同一台相机拍的多张标定板图 | 焦距、图像中心、畸变和误差 | **按需**。素材里有足够标定板画面时定镜头参数。 |
| `measure_reference_board` | 相机参数和已知尺寸的标定板 | 一张看见板的图、板尺寸、镜头参数 | 板的位置和朝向 | **按需**。给场景提供可量尺寸的参照。 |
| `recover_video_cameras` | COLMAP 视频帧匹配 | 静态场景的视频或有顺序的帧 | 各帧相机参数、位姿和稀疏点云 | **按需**。有多个有效角度时，把它们接到同一场景。 |
| `run_reference_geometry` | COLMAP 图像特征匹配 | 一组有重叠的参考图 | 相机位姿和稀疏点云 | **按需**。手上已有一组挑好的图时，直接做多图几何。 |
| `run_reference_prior` | VGGT-Omega 模型 | 参考图 | 相机和深度估计、置信度 | **按需**。为相机或几何提供初值。 |
| `align_reference_prior` | VGGT 镜头估计和 OpenCV PnP | VGGT 结果、模型点和像素对应 | 对到模型的 Blender 相机 | **按需**。把已有 VGGT 估计用于当前模型。 |
| `align_multiview_camera_rig` | 一次共同的尺度和位姿拟合 | 已知相对关系的一组相机、模型和图上的对应点 | 整组对齐的候选相机和各图误差 | **按需**。保持几个镜头相互关系，一起对到模型上。 |
| `register_metric_reconstruction` | 标定板角点或实测三维点 | 重建点云和相机、独立尺寸参照 | 转到米制的相机、点云变换和误差 | **按需**。给整套重建定实际尺度。 |
| `segment_reference_views` | SAM 3 分割 | 参考图、物体描述、可选提示框 | 物体遮罩和候选分数 | **按需**。圈出红块、绿块或桌面。已有可靠遮罩可以复用。 |
| `fit_multiview_geometry` | 模型投影与轮廓比对 | 模型、一个或多个相机、对应遮罩 | 轮廓叠图和误差，可选拟合参数 | **按需**。检查形状或摆放。一张图也能查可见轮廓。 |
| `bake_reference_texture` | 将图像投到网格贴图上 | 网格、带相机的照片，可选遮挡信息 | 贴图、覆盖图 | **按需**。把木纹、印字等可见细节贴到模型。 |
| `recover_support_footprint` | 多视角平面投影和遮挡判断 | 已知平面、相机、桌面和遮挡遮罩 | 桌面可见范围和未知区域 | **按需**。桌面边缘影响碰撞，且多角度能补盲区时用。 |
| `filter_gaussian_visibility` | 实际渲染可见性或深度检查 | 已有 Gaussian 点、渲染或深度证据 | 清理后的候选点和删除原因 | **按需**。Gaussian 背景出现漂浮或穿帮时用。 |

相机和图像工具的输入格式见[观测工具说明](../../../code/real2worlds2real/real2sim/docs/OBSERVATION_TOOLS.md)和[几何改进工具](../../../code/real2worlds2real/real2sim/docs/RECONSTRUCTION_REFINEMENT.md)。

## 运动和专项共用工具 8 个

| 工具 | 用什么 | 输入 | 输出 | 效果和何时用 |
| --- | --- | --- | --- | --- |
| `prepare_motion_observations` | 视频时间戳 | 已有跟踪点、逐帧遮罩或人工标点 | 带时间的轨迹、缺失标记、叠图 | **专项**。把已有运动观测整理成能比较的格式。 |
| `project_motion_to_plane` | 像素射线与平面求交 | 图像轨迹、相机、已知平面 | 平面坐标轨迹 | **专项**。例如把贴着桌面滑动的点换成桌面坐标。 |
| `compare_physics_observations` | 时间对齐和误差计算 | 实拍轨迹、仿真轨迹和对时信息 | 误差曲线、覆盖率、偏差最大时刻 | **专项**。找动作回放从什么时候开始偏离。 |
| `audit_task_evidence` | 从已有数据重新计算检查项 | 仿真轨迹或日志、要检查的规则 | 数值结果和判定 | **专项**。复核诸如支撑覆盖、滑移或指令跟踪的细项。 |
| `tetrahedralize_control_mesh` | MeshPy 和 TetGen | 封闭三角网格 | 四面体网格和几何报告 | **专项**。准备橡胶块等软实心物体的内部网格。 |
| `run_deformable_behavior` | Newton 原生形变求解 | 软体网格、夹具和探测动作 | 形变、恢复数据和复拍图 | **专项**。测按压或拉伸后怎样变形。 |
| `run_rigid_contact_behavior` | Newton 距离场碰撞 | 刚体网格、施力或接触测试 | 接触、位移和运动报告 | **专项**。测螺纹等形状复杂的刚体配合。 |
| `request_cousins` | 任务记录 | 用户提出的场景或资产变体要求 | 留存的变体请求 | **专项**。在原版验收后另做变化版本。 |

这些接口见[工具注册表](../../../code/real2worlds2real/real2sim/src/real2sim_harness/task_tools.py)和[观测操作定义](../../../code/real2worlds2real/real2sim/src/real2sim_harness/observation_tools.py)。

## 单物体任务独有工具 17 个

| 工具 | 用什么 | 输入 | 输出 | 效果和何时用 |
| --- | --- | --- | --- | --- |
| `declare_asset_contract` | 资产类型和部件规则 | 类型、必需部件、视频里看到的依据 | 固定的物体定义 | **主线**。新建子任务默认自动类型，先声明红块是刚体。 |
| `run_blender` | Blender | Agent 写的建模脚本 | `.blend`、模型、预览和构建报告 | **主线**。把尺寸、圆角、材质和部件做成可编辑物体。 |
| `run_simulation` | PhysX 或 Newton 的支持路线 | Blender 尝试、仿真设置 | 资产包、接触或运动报告、图像 | **主线**。普通刚体用目标仿真跑过一次，验收时要有目标渲染。 |
| `render_final` | Blender Cycles | 一次可用的建模尝试 | 最终物体图和渲染报告 | **主线**。当前普通物体验收会检查这份报告。 |
| `accept_result` | 物体验收规则和证据校验 | 尝试 ID、通过的渲染和仿真证据、验收理由 | `final.json` | **主线**。签收单个物体，使场景任务可以打包使用。 |
| `inspect_surface` | 材质、灰模和侧光渲染 | 局部表面、可选仿真帧 | 三种光照下的特写 | **按需**。区分实际形变和纹理造成的视觉变化。部分软体的验收需要它。 |
| `inspect_camera_alignment` | 已解算相机和参考图 | 建模尝试、参考图编号 | 同视角对照图、轮廓证据 | **按需**。查是镜头没对齐，还是物体做错了。 |
| `declare_measurements` | 已提供尺寸的记录规则 | 原请求中的实测值、单位和对应部位 | 尺寸约束记录 | **按需**。已有实测尺寸时用来约束建模。 |
| `review_measurements` | 网格尺寸和点到表面的测量 | 当前模型、保留的尺寸或实测点 | 尺寸偏差和表面误差 | **按需**。核对模型有没有满足已有实测约束。 |
| `run_deformation` | Blender 布料或软体求解 | 带形变设置的 Blender 尝试 | 形变缓存、诊断和样图 | **专项**。看 Blender 初版布料或软物体会怎么变形。 |
| `run_strands` | Newton 绳杆求解 | 绳、线或细杆模型和物理设置 | 弯曲、扭转和接触结果 | **专项**。验绳、线、缆一类长而细的物体。 |
| `run_solids` | 四面体网格和 Newton FEM | 封闭软体模型、物理设置 | 内部网格、形变轨迹和复拍证据 | **专项**。验软实心物体的形变。 |
| `run_fracture` | Blender Cell Fracture 和 PhysX | 封闭模型、碎片和触发设置 | 碎片、碰撞、散落和静置记录 | **专项**。验撞击时触发的预分片破碎。 |
| `run_fluid` | Newton MPM 粒子求解 | Blender 中封闭的液体体积、材质和设置 | 流动记录和重建液面图 | **专项**。验倒水或液体流动。 |
| `run_hybrid` | Newton 刚体与柔性表面联合求解 | 带关节的刚体、布面和连接定义 | 关节、连接、拉伸报告和渲染 | **专项**。验布面挂在机构上并随之运动。 |
| `render_motion_video` | 仿真缓存或受控回放渲染 | 通过仿真的尝试、所需动作计划 | 运动视频和可检查的视频 ID | **专项**。为单个物体保留连续运动证据。 |
| `submit_cousin_plan` | 变体清单规则 | 变体数量、每个变化的说明 | 留存的变体计划 | **专项**。生成变体前先确定每个版本改哪里。 |

具体参数见[工具定义和开放规则](../../../code/real2worlds2real/real2sim/src/real2sim_harness/capabilities.py)。普通物体的最终渲染和仿真要求由[资产验收代码](../../../code/real2worlds2real/real2sim/src/real2sim_harness/artifacts.py)检查。

## 看视频和最终比对

外部 Agent 可以直接看视频和抽帧。托管 Agent 提供下面两个同名辅助工具。后两项是当前补丁里的整场验证入口。

| 工具 | 用什么 | 输入 | 输出 | 效果和何时用 |
| --- | --- | --- | --- | --- |
| `inspect_video` | 视频解码和抽帧 | 视频 ID、帧号或时间范围，可选裁剪 | 所选帧、时间戳、对照图 | **按需**。找动作前的画面、遮挡消失的时刻或回放偏差。 |
| `promote_video_frames` | 保留抽帧和来源 | 视频 ID、选中的帧号、选择理由 | 可供建模的参考图 | **按需**。把有用的画面交给建模子任务。 |
| `verify_scene` 的 `fixed_view_path` | 把当前 USD 投回一个固定镜头 | 源视频帧、相机参数、物体遮罩 | 每个物体的轮廓重合度 | **按需**。要用一帧把关时传入，低于 0.85 会挡住验收。 |
| `verify-scene-video` | ffmpeg、Isaac 固定相机复拍、LPIPS 图像距离 | 原视频、通过仿真检查的场景、给定动作的回放和报告、遮罩 | 四帧全图和逐物体分数、热图 | **诊断**。第 6 步会运行同样的四帧检查，Astra 另外看完整回放。 |

[固定视角和四帧验证说明](../../../code/real2worlds2real/real2sim/docs/SCENES.md)
