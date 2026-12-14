# WorldBuilder 统一仿真资产库 V1 业务设计基线（2026-12-13，2026-12-14 核准）

本文记录 WorldBuilder 统一仿真资产库本地代码现状，用于核对能力边界、默认补齐行为与已知限制。2026-12-13 初版基线与同源计时数据完整保留，2026-12-14 增补坐标系边界、材质与物理契约、Tier-0 补齐范围及跨来源仿真限制核准。所有代码事实以 `code/robo-sim` 提交 `aa1f38a4`（`main` 分支）为准，文中严格区分现行代码与 V2 提案或 v4 规划。除显式写出仓根外，下文相对代码路径统一基于 `code/robo-sim/src/robo_sim/world_builder/`，跨模块路径以 `../` 标明。下一阶段业务建议见 [asset-library-v2.md](asset-library-v2.md)。

## 1. 版本、命名空间与世界坐标系边界

| 概念 | 位置或标识 | 含义与边界 |
| --- | --- | --- |
| 业务 V1 基线（本文） | `code/robo-sim` 提交 `aa1f38a4` | 当前本地代码库运行的标准资产库与周边流程（2026-12-14 核准） |
| 业务 V2 提案 | [asset-library-v2.md](asset-library-v2.md) | 下一阶段业务与检索演进建议，尚未合入 |
| 百万级方案 v4 | `workspace/worldbuilder/common/million-scale-asset-library-design.md` | 面向百万规模与 `catalog_version = 4` 的底层规划，尚未实现 |
| 历史独立仓 | `code/WorldBuilder/` | 合入前的历史仓库，不再承接新特性 |
| 目录模式 v3 | `asset_library/catalog_db.py` 的 `CATALOG_VERSION = 3` | 当前 SQLite 目录表结构版本 |
| 包与契约版本 | `asset/v1`、`physics-schema/v1`、`semantic-slots/v1` 及 `world-builder.verdict/v1`、`world-builder.asset-card/v1`、`world-builder.assets-lock/v1` | 单包声明与真实 JSON schema，目录 `provenance` 仅为 `verdict/v1`，下文以 `verdict/v1` 等缩写指代 |
| 原始资产索引 | `../assets/library.py` 的 `robo-sim.asset-library/1` | 宿主仓外部原始库 `index.db`，与标准库隔离 |

WorldBuilder 通过 `asset_library/raw_bridge.py`（`search_raw_sources`）只读查询外部 `index.db`，由 `raw_intake/store.py`（`RawIntakeStore`）维护原料分诊队列，由 `asset_library/store.py`（`AssetLibrary`）独占管理标准资产库。

### 1.1 世界坐标系、单位与四元数边界（2026-12-14 核准）

资产库与上层工作流统一引用下层坐标与位姿模块，禁止在 `asset_library/` 内重复定义世界系、单位或四元数约定。

| 模块与入口 | 负责边界 | 坐标、单位与四元数口径 |
| --- | --- | --- |
| `conventions/world_frame.py` | 唯一全局 FLU 与 SI 常量、位姿变换及 USD 阶段校验（`rot_from_quat_wxyz`、`quat_wxyz_from_rot`、`mat4_from_pose`、`pose_from_mat4`、`flu_transform_for_front_axis`、`check_stage_conventions`） | `UP_AXIS = "+Z"`、`FRONT_AXIS = "+X"`、`LEFT_AXIS = "+Y"`，`METERS_PER_UNIT = 1.0`、`KILOGRAMS_PER_UNIT = 1.0`、`ANGLE_UNIT = "rad"`，`QUAT_ORDER = "wxyz"`，内置 `Y_TO_Z_UP` |
| `assetpkg/flu.py` | 入库与打包侧朝向归一化（`normalize_package_to_flu`） | 直接引用 `conventions/world_frame.py`，将 `PARTS` 的 `rest_pose` 与 `CONNECTIONS` 的 `world_anchor` 绕 Z 轴刚性旋转至 `+X` 朝前（原朝向为 `±Y` 时同步互换 `PARAMS` 的 `x`/`y` 轴），并写回 `ASSET.front_axis = "+X"`、`original_front_axis` 与 `ASSET.frame` |
| `../envs/frames.py` | 宿主环境读取原生机器人 USD 声明父系（`roboSimCompiler`、`roboSimRootFrame`、`roboSimArticulationRoot`）与物理关节根（唯一空 `body0` 的 `PhysicsFixedJoint`）间刚性偏置（`FrameBinding.from_stage`、`declared_target_to_root`、`physical_root_pose_to_parent`、`default_root_pose_from_init`、`align_default_root_pose`、`parent_pose_world`） | 米制位置、**`XYZW` 四元数**（与 `../envs/robotwin.py` 对齐），并将 OpenUSD 行向量 `Gf.Matrix4d` 转置为列向量张量 |

跨模块调用 `../envs/frames.py` 与 `conventions/world_frame.py` / `assetpkg/` 时，必须显式转换 **`XYZW` 与 `WXYZ` 四元数顺序**，不得直接透传混用。

## 2. 单包结构、材质与物理契约边界（2026-12-14 核准）

### 2.1 单包可编辑位置图

标准资产包（`asset/v1`）把可编辑的声明脚本与二进制资源拆分到 `object/` 目录下，修改不同维度的属性对应到固定文件。

| 包内相对路径 | 承载内容与编辑职责 |
| --- | --- |
| `model.py` | 资产身份 `ASSET`、资源映射 `SOURCES`、参数表 `PARAMS`，以及 `resolve_build`、`describe_scene`、`build_runtime` 入口 |
| `assembly.py` | 部件表 `PARTS`（含 `rest_pose` 与锚点）、运动学连接 `CONNECTIONS` 与 `resolve_assembly` 参数求值钩子 |
| `parts/geometry.py` | 视觉几何声明 `GEOMETRY`，关联各部件网格文件、局部变换与面子集 |
| `materials.py` | 按材质 UUID 索引的 `MATERIAL_RECIPES`（采用 `semantic-slots/v1` 槽位或 `custom:` 声明） |
| `bindings.py` | `(part_id, surface_id)` 到材质 UUID 的 `BINDINGS` 映射及原生用途记录 `NATIVE_BINDINGS` |
| `physics.py` | `PHYSICS` 字典（接触材质、刚体、碰撞体、关节动力学、驱动器、约束与柔体/求解器透传）及 `export_runtime` |
| `resources/meshes/*.npz` | 顶点、面拓扑、法线、UV、面子集与四面体索引等二进制网格数组（另有 `resources/textures/` 存放内收贴图） |

### 2.2 材质契约与着色器投影

材质层由 `assetpkg/material_schema.py`（`semantic_route`、`native_route`、`validate_material_recipes`、`recipe_fingerprint`）配合 `assetpkg/shader_definitions.json` 与 `assetpkg/shader_port_map.json` 定义，统一标识 `SEMANTIC_SCHEMA = "semantic-slots/v1"`。

- **目录着色器与可逆槽位**。目录共收录 14 个带版本号着色器定义（覆盖 Blender `ShaderNodeBsdfPrincipled@4.5.3`、USD `UsdPreviewSurface@0.26.11`、MaterialX `ND_open_pbr_surface_surfaceshader@1.1.2`、8 个 NVIDIA MDL `OmniPBR*`/`OmniGlass*`/`OmniSurface*` `@5.1.0`、glTF `pbrMetallicRoughness@2.0` 及 10 项 `KHR_materials_*` 扩展、URDF `material@1.0` 与 MJCF `material@3.0`），通过 `semantic_route` / `native_route` 可逆映射到 93 个语义槽位。端口类型限定在 `constant`、`texture`、`connection`、`runtime_default`、`unresolved` 五类，路由限定为 `native` 或 `recipe`。
- **校验、去重与节点图降级**。`validate_material_recipes` 强校验材质 UUID 集合与 `identities.json` 一致、所有目录着色器精确具备 N 端口，非目录着色器须以 `custom:` 为前缀，未映射 glTF 扩展须走 `route="native"` 并保留 `native_extensions`。`recipe_fingerprint` 对规范化端口与贴图 SHA256 哈希去重，含 `custom:`、`connection` 或 `unresolved` 的配方标记为不透明并绑定源标识。转写时 `assetpkg/ingest/inventory.py`（`_resolve_usd_input`）仅穿透 `NodeGraph` 与 `UsdUVTexture`，其余上游计算节点降级为 `connection` 或 `unresolved`，离线重编无法还原任意节点图。
- **跨格式渲染投影**。`assetpkg/runtime.py`（`_compile_usd`）对 `UsdPreviewSurface`、`mdl:` 与 `mtlx:` 写出原生 USD 着色输出，对 glTF、Blender、URDF 与 MJCF 仅将核心 PBR 槽位（`diffuseColor`、`opacity`、`roughness`、`metallic`、`ior`）投影为 `UsdPreviewSurface`，不保证跨引擎渲染等价。

### 2.3 物理契约、物理材质、密度、碰撞与特殊物理边界

物理层由 `assetpkg/physics_schema.py`（`validate_physics_schema`、`contact_material_fingerprint`、`diagonalize_inertia_tensor`、`reconstruct_inertia_6`）、`conventions/physics_rules.py` 与 `object_convert/completeness_audit.py`（`audit_package`）共同约束，版本标识 `PHYSICS_SCHEMA = "physics-schema/v1"`，固定要求 `contact_materials`、`bodies`、`colliders`、`joint_dynamics`、`actuators`、`constraints`、`continuum` 七个顶层映射，并支持可选 `hardware_joint_map` 与 `dialects`。

- **物理材质（`contact_materials`）**。以 `physics_material` UUID 注册于 `identities.json`（入库时 `shared/*` 经 `asset_library/admission.py` 的 `canonicalize_shared_identities` 归并），`contact_material_fingerprint` 覆盖 `static_friction`、`dynamic_friction`、`torsional_friction`、`rolling_friction`、`restitution`、`density_kg_m3`、`combine_mode` 与 `attributes`。`validate_physics_schema` 校有限非负，`audit_package` 额外拦截超出 `[0, 1]` 的 `restitution`。`_compile_usd` 将其导出为 `/root/PhysicsMaterials/pm_*` 上的 `UsdPhysics.MaterialAPI` 并以 `materialPurpose="physics"` 绑定到碰撞体。
- **刚体、惯量与表观密度**。`BODY_MODES` 含 `dynamic`、`kinematic`、`static`，`PROVENANCE_SOURCES` 含 `oem-table`、`identified`、`cad`、`engine-computed`、`assumed`、`native`。`validate_physics_schema` 校质量/密度/阻尼非负、主惯量三角不等式及单位四元数 `principal_axes_quat_wxyz`。`audit_package` 要求动态体至少给出 `mass_kg` 或 `density_kg_m3`、惯量特征值严格为正，并按 `total_mass / effective_density_volume` 校表观密度位于 `[0.5, 25000] kg/m³`。其中 `assetpkg/analysis.py`（`effective_density_volume`）仅对真实宏观薄片（次大边 `>= 0.01 m` 且最小边 `< 0.002 m`）将最小厚度按 `0.002 m` 计算，避免掩盖亚毫米级尺度错误。
- **碰撞体原语与近似**。`COLLIDER_SHAPES` 含 `mesh`、`box`、`sphere`、`cylinder`、`capsule`、`ellipsoid`、`plane`，`COLLIDER_APPROXIMATIONS` 含 `exact`、`none`、`convex_hull`/`convexHull`、`convex_decomposition`/`convexDecomposition`、`bounding_box`/`boundingCube`、`boundingSphere`、`sdf`、`meshSimplification`。`audit_package` 阻断动态体 `exact`/`none` 网格碰撞器、零厚度（`< 1e-4 m`）薄片动态网格碰撞器、碰撞与视觉最大尺寸比超出 `[0.1, 3.5]`，以及多动态体无关节/耦合/柔体挂接分裂。`_compile_usd` 在 `shape == "mesh"` 且近似取值不在 `{"none", "exact", "bounding_box"}` 时施加 `UsdPhysics.MeshCollisionAPI`。
- **全局规则与特殊物理边界**。`conventions/physics_rules.py`（`asset_physics_errors`、`composed_scene_physics_errors`、`resolve_joint_drive_semantics`）禁止单资产内嵌 `UsdPhysics.Scene`，要求组合场景唯一 `/World/PhysicsScene` 且重力为 `[0, 0, -9.81] m/s²`，并保留 `stiffness` 为 `0` 或 `None` 的被动关节语义。`assetpkg/contract.py` 的 `VALID_KINDS` 仅含 `rigid`、`articulated`、`deformable`。真实柔体依赖 `PHYSICS.continuum["deformables"]` 透传 USD `Deformable*` API 与 `TetMesh`/`BasisCurves`（代理、引导与抓持曲线被剔除），MJCF 求解器参数放在 `continuum["solver_passthrough"]`。`fluid`、`granular` 与 `cable` 在 WorldBuilder `asset/v1` 单包契约与门禁中尚无独立类型（宿主仓另有独立原生流体与 MPM 路径，见 §4.3）。

## 3. 转写是否省时

为评估 `asset/v1` 包相比直接编辑原生 USD 是否缩短资产修改耗时，本节记录本会话（`102bced3-e009-4b30-a9ed-3535b2ad60a9`）中同源计时子任务 `U1`–`U3`、`P1`–`P3` 与 `M1`–`M3` 的实测结果与边界。同会话早期 A/B 两组因输入版本不一致已剔除，不参与合并统计。

实验使用同一批冻结原生 USD 作为输入，并由官方 `transcribe.convert` 基础转写得到 `raw_transcribed` 包（该包不代表 Tier-0 认证，且 `PARAMS` 为空）。每轮连续完成两项固定修改。其一是碗（SHA256 为 `35fc79a34e1373ed91170824d1179fc2bbe696e3e694dacf8bd8f95cbbb81d06`），仅将表面颜色改为 RGB `(0.12, 0.58, 0.31)`，保留原始尺寸、120 g 质量与 97 个碰撞体。其二是木块（SHA256 为 `3dcbcdd13b9f340e78baf0a0c81086b3054823bd9ba5792ebd2b6b791079bbb5`），将边长由 47 mm 改为 46 mm，按同密度将质量由 78 g 调整为约 73.126 g（精确值 `78 * (46 / 47) ** 3 ≈ 73.1265` g），同步更新凸包碰撞体与视觉网格并保持颜色。

三组均在独立 Gemini 4 Neon high 会话中各跑 3 轮，轮次顺序统一为木块先、碗先、木块先，合计 18 次编辑。所有输出统一用 `pxr` 静态读回核验且要求无外链，计时从首条命令发出算至两项全部通过并包含重试（仅基础包首轮 `P1` 触发过一次重试，首条命令前的阅读与规划耗时不计入）。

| 实验组 | 3 轮实测耗时（秒） | 中位数（秒） | 均值（秒） | 相对原生 USD 差值（中位数 / 均值） |
| --- | --- | --- | --- | --- |
| 原生 USD（`U1`–`U3`） | `48.938562` / `50.338395` / `34.862758` | `48.94`（`48.938562`） | `44.71`（`44.713238`） | 基线 |
| 基础包（`P1`–`P3`） | `62.035299` / `58.119302` / `59.224367` | `59.22`（`59.224367`） | `59.79`（`59.792989`） | `+10.29` 秒 / `+15.08` 秒 |
| 包加通用文件定位说明（`M1`–`M3`） | `52.323386` / `45.485155` / `48.007493` | `48.01`（`48.007493`） | `48.61`（`48.605345`） | `-0.93` 秒 / `+3.89` 秒 |

这组结果尚不足以证明转写包普遍更省时或更慢。就当前实测数据看，基础包三轮均最慢（包括未触发重试的后两轮 `P2` 与 `P3`），中位数比原生 USD 慢 `10.29` 秒、均值慢 `15.08` 秒。补充通用文件定位说明后，耗时较基础包中位数缩短 `11.22` 秒、均值缩短 `11.19` 秒，但三轮中仅第 2 轮（`M2`）快于原生 USD（`U2`），第 1 轮与第 3 轮仍慢于原生，中位数回到原生 USD 附近，均值仍慢 `3.89` 秒。样本与口径边界同样显著，测例仅覆盖 2 件简单刚体与每组 3 轮，单次波动较大，且只计首条命令发出至 `pxr` 静态读回通过的耗时，未计入首条命令前耗时以及前期转写、检索与入库开销，也不包含渲染质量与物理仿真校验。

## 4. 端到端链路、Tier-0 默认补齐与跨来源仿真边界（2026-12-14 核准）

### 4.1 源读取、多源转写与运行时编译

1. **原料分诊与预分流**。`raw_intake/triage.py`（`triage_raw_asset`）做纯 CPU 可读性与依赖闭包探测，无 `pxr` 时标为 `pending_pxr` 避免误隔离。`object_convert/oversized_routing.py`（`classify_source_lane`）负责整场景、贴花公告牌与重型资产预分流。
2. **多源转写（`assetpkg/ingest/`）**。`assetpkg/ingest/transcribe.py`（`prepare`、`convert`、`infer_asset_kind`）调用 `assetpkg/ingest/extract.py`（`extract_source`、`extract_usd`、`extract_gltf`、`extract_xml`）支持 `USD`、`glTF`、`URDF`、`MJCF` 四类顶层格式并统一至 Z-up 米制，产出 `.npz` 网格、内容去重贴图、`PARAMS = {}` 与 `semantic_status = "raw_transcribed"`，再经 `assetpkg/ingest/inventory.py`（`verify`、`mujoco_trial`）回编核对。裸网格无顶层入口，仅在被 URDF/MJCF 引用时经 `extract.py`（`_read_xml_mesh_file`）读取 `.stl`、`.obj`（忽略 `.mtl`）、`.ply`、`.dae`/`.zae`（忽略骨骼与材质）与 `.glb`/`.gltf`，`.fbx` 直接报错。`extract_usd` 主动剥离内嵌 `UsdPhysics.Scene` 记入 `source_gaps`。`extract_gltf` 仅在源含 `KHR_physics_rigid_bodies` 时提取刚体与碰撞体，普通纯视觉 glTF 转写后 `bodies` 与 `colliders` 均为空。贴图或部分外链缺失且几何有效、回编一致时标 `built_source_gaps`，无有效几何、主文件不可读或不支持扩展报 `error`，回编有差异标 `failed`。
3. **编译与产物导出（`assetpkg/build.py`、`assetpkg/runtime.py`）**。`compile_in_process` 依据 `resolve_compiler` 在 `package`（调 `model.build_runtime`）与 `declarative`（读字面量与 `assembly.resolve_assembly` 调 `export_runtime`）间分派，省略 `build_runtime` 或目标栈存在 `PHYSICS.dialects` 补丁（`_apply_stack_dialect`）时走声明式路径。`_assetpkg_import_bridge` 兼容旧独立仓包导入。`export_runtime` 仅含四条实际导出器，即 `_compile_usd`（`.usda`/`.usd`/`.usdc`）、`_compile_glb`（`.glb`/`.gltf`）与 `_compile_xml`（URDF `.urdf`、MJCF `.xml`）。`AssetLibrary.instantiate` 在产物旁原子写出 `<asset>.receipt.json`。

### 4.2 Tier-0 默认补齐范围与下游建模验证

`object_convert/run_funnel.py`（`_tier0_worker`）在转写与 Blender 渲染对比（`object_convert/visual_verify.py`）后，依次执行 `object_convert/auto_enrich.py`（`inject_auto_joint_params`、`apply_mechanical_physics_defaults`）与 `object_convert/completeness_audit.py`（`audit_package(require_semantics=False)`）。下表区分 Tier-0 确定性补齐范围与明确不补项。

| 维度 | Tier-0 确定性补齐与修补（源码入口） | Tier-0 明确不补或不做 |
| --- | --- | --- |
| 参数化与关节 | `auto_enrich.inject_auto_joint_params` 仅在 `PARAMS` 为空时选 1 个带有效限位的 `revolute`/`prismatic` 主关节写入单参数并改写 `resolve_assembly`。`analysis.repair_joint_limits_and_clamps` 夹紧 `initial_position`，将 `lo == hi` 零行程关节转为 `continuous`（轮轴词）或 `fixed`。`analysis.repair_torn_anchors` 对齐撕裂锚点 | 不生成尺寸或外观参数，不反求参数化 CAD，不补全缺失的 `base_mount`/`flange` 标准锚点 |
| 刚体与质量 | `apply_mechanical_physics_defaults` 对无体无碰且 `1e-3 < max_dim <= 3.0 m` 的非柔体建 1 个 `dynamic` 刚体并按尺度启发估算 `mass_kg`/`density_kg_m3`（`provenance.source="assumed"`），`> 3.0 m` 有网格者建 `static` 体。有碰撞无体且 `<= 3.0 m` 时焊接 `<= 64` 部件并建动态体。补齐缺失/非正质量与 `0.001 kg` 占位质量，删非法惯量交运行期重算。`object_convert/tier0_physics_fixes.py`（`repair_thin_sheet_and_density`）将 `[2.5, 14000] kg/m³` 外表观密度夹向 `500 kg/m³`（上限 `2000 kg`，超大刚体转 `static`） | 不写入真实非均匀质心 `com_m` 或重建实测惯量张量，不覆盖柔体质量，不修正 `<= 1e-3 m` 尺度错误 |
| 碰撞体与物理材质 | 无碰撞非柔体由 `apply_mechanical_physics_defaults` 与 `analysis.backfill_missing_colliders` 按 `.npz` 网格挂 `convexDecomposition`（无网格回退局部 AABB `box`）。将动态 `exact`/`none` 网格碰撞升级为 `convexDecomposition`。`repair_thin_sheet_and_density` 将宏观薄片动态网格碰撞替换为 `box` | 不生成 `contact_materials`（摩擦、弹性与合并模式保持 `None`），不做功能性内孔或穿轴几何建模，局部 AABB `box` 会封死空腔 |
| 拓扑、驱动与形态 | 剔除仅有引导曲线的误标 `deformable`。`analysis.weld_compact_rigid_pack` 焊接 `<= 15 m` 离散动态刚体簇（刚体 `<= 256` 簇、其余 `<= 64` 簇，含柔体挂接跳过）。`analysis.add_default_damped_drives` 对 `>= 6` 自由度无驱动机构补轻阻尼速度驱动（`kp=0`、`kd=1.0`、`force_limit=5.0`） | 不为 `deformable`、`fluid`、`granular`、`cable` 补齐物理或碰撞，不自动焊接超过 64 个离散碰撞部件的无体资产 |
| 语义与视觉 | 仅产出 `contact_sheet.png`、`visual_metrics.json` 与 5 子空间静态审计卡 | 不填写语义元数据，不修复丢失贴图、MDL 着色差异或坏几何 |

后续建模与验证分级推进。Tier-1（`object_convert/tier1_pipeline.py`、`object_convert/tier1_luna.py` 的 `apply_tier1_semantics`）由 VLM 审图并回写 `semantic_status = "agent_annotated"` 后走 `AssetLibrary.admit` 入库。视觉干净但物理存疑者进入 Tier-1.5（`object_convert/tier15_patch.py` 的 `is_tier15_eligible`、`apply_physics_patch` 与 `object_convert/tier15_runner.py` 的 `run_tier15_stage`）做物理补丁，其余失败件交 Tier-2 Coding Agent 建模修复并经 `object_convert/tier15_runner.py`（`admit_tier2_accepted`、`finalize_tier2_case`）入库收口。另由 `apply_blind_audit_demotions` 对已入库的 Tier-1/Tier-1.5 资产抽样盲审，发现严重漏检者按预期修订撤回 `current` 并降级入 `tier2_queued`。静态准入门禁在 `review/gates.py`（`package_gate`、`compile_gate`、`usd_asset_gate`）。交互物理探测库在 `review/physics_tests/suite.py` 与 `review/physics_tests/probes.py`（`execute_probes_batch`），提供 `drop_and_settle`、`push_and_slide`、`cavity_ball_drop`（仅按 `DEFAULT_CONTAINER_TOKENS` 匹配杯碗等容器词）与 `joint_sweep` 四项测试，均编译为 `.xml` 在无头 **MuJoCo** 中执行。

### 4.3 跨来源交互、碰撞缺失与仿真栈限制

对照现行代码基线，对三类核心工程问题的核准结论如下。

1. **现有跨来源资产能否交互**。按 V1 标准入库路线，`USD`、`glTF`、`URDF`、`MJCF` 四类来源的**刚体与铰接资产**经 `assetpkg/ingest/` 转写为 `asset/v1`（统一至 FLU `+Z`/`+X` 米制）并由 `_compile_usd` 编译为 `.usda`，再由 `video2sim/assembly/composer.py`（`compose_scene`）置入唯一 `/World/PhysicsScene` 后，可在同一 USD/PhysX 场景中刚性交互或经 `UsdPhysics.FixedJoint` 固连装配。这只是现行 V1 标准库实现路径的工程约束，并无所有资产必须先转写的物理前提，原生 USD（如 `composer.py` 的 `usd_path` 静态道具路径与宿主原生场景路径）及库外入口客观存在。若资产未声明 `contact_materials`（Tier-0 默认不补），接触摩擦与恢复系数依赖目标求解器默认值。**跨来源刚体与柔体/连续介质混合交互在 WorldBuilder V1 中尚未验证**，URDF/MJCF/glTF 亦无柔体连续介质转写桥。
2. **碰撞缺失如何处理与剩余盲区**。直接调用 `transcribe.convert` 保留源的空 `colliders = {}`（常见于纯视觉 glTF/USD）。进入 Tier-0 漏斗后，`apply_mechanical_physics_defaults` 与 `backfill_missing_colliders` 对 0 碰撞非柔体自动补挂 `convexDecomposition` 或 AABB `box`，并把动态 `exact`/`none` 网格升级为 `convexDecomposition`。但存在两处明确盲区，其一是 `completeness_audit.audit_package` 仅在全部动态体均无碰撞（`len(missing_col_parts) == len(dynamic_parts)`）或总碰撞为 0 时报 `dynamic_missing_colliders`，多动态体中个别子部件漏挂碰撞不会触发静态报错，其二是自动补挂的 `convexDecomposition` 或 `box` 仅保证存在碰撞体，不保证凹腔或穿轴通孔畅通，仍须经 `probes.py`（`cavity_ball_drop`）、`video2sim/verification/ood_scene_eval.py`（`audit_usd_scene` 的 `_evaluate_cavity_checks`）或实际仿真回放核验。
3. **仿真栈注册、宿主 `WorldSpec` 异源组合与运行期限制**。`conventions/stacks.py` 注册四条运行栈（`isaac` 对应 `isaac`、`newton` 对应 `newton-cuda`、`continuum` 对应 `continuum-cuda`、`coupled` 对应 `coupled-cuda`，后缀均为 `.usda`）与三条交换栈（`mujoco` `.xml`、`urdf` `.urdf`、`gltf` `.glb`，`robo_sim_backend` 均为 `None`）。须严格区分 `video2sim` 的 USD 组合链与宿主 `WorldSpec` 链路。前者由 `composer.py` 与 `video2sim/verification/scene_verifier.py` 产出并审计面向 Isaac/PhysX 的 `scene.usda`（四条运行栈共用 `_compile_usd`，仅靠可选 `PHYSICS.dialects` 区分），而 WorldBuilder 内置物理探针（`probes.py`）与稳定性冒烟（`completeness_audit._mujoco_stability_smoke`）运行于 **MuJoCo**。后者面向宿主 `../runtime/__init__.py` 与 `WorldSpec`，其异源组合边界明确受限于具体路径，`../world/ir.py`（`WorldSpec.__post_init__`）禁止 `native_scene` 同时混入程序化 `entities`、`materials`、`continuum`、`coupling`、`collision_exclusions` 或 `lights`，`../world/native_ir.py`（`NativeMaterialBinding`、`_material_domains`）允许 `NativeSceneSpec` 内至多绑定单个 `pbd_fluid` 域（`../nvidia/material_native.py` 明示其节点几何量不作接触证据），`../world/compiler.py`（`validate_coupled_world`）的 `coupled` 编译仅接收显式 `coupling` 加单个 `cloth` 连续介质域，`../physics/continuum/liquid.py`（`MPMLiquidDomain.describe`）的 MPM 液体路径仅支持静态碰撞器、未实现动态刚体耦合。宿主具备独立原生流体与 MPM 路径，但不得依据注册栈名宣称已支持动态杯水双向耦合或跨栈混合连续介质验证。

## 5. 目录标识、裁决准入、去重与撤销

### 5.1 身份目录、SQLite v3 与包布局

- **身份与 SQLite v3**。`conventions/identities.py`（`register_many`、`seed_catalog_if_missing`）维护 `<library_root>/identities.json`，`shared/` 键用 `uuid5`，其余用 `uuid4`，入库时经 `admission.canonicalize_shared_identities` 将孤立 worker 签发的 `shared/*` 材质与物理材质重映射为中央 UUID。`asset_library/catalog_db.py` 维护 WAL 模式的 `catalog.sqlite`（`meta`、`revisions`、`current`、`dedup_index`、`visual_embeddings` 五表与四条辅助索引）。`_apply_schema_atomic` 在单次 `BEGIN IMMEDIATE` 事务内原子建表消除初始化竞态，不可写目录回退 `mode=ro&immutable=1` 打开并在 `-wal` 非空时告警。
- **包布局与预览图**。包目录按 `packages/<domain>/<uuid>/<pkg_sha12>/` 存放 `object/`、`card.json`、`verdict.json`、`verdicts/<safe_rev>.json` 与预览图。同目录下首批预览图写入顶层 `previews/`，后续 revision 检测到 `previews/` 已存在时再写入 `previews/<safe_rev>/` 子目录。顶层 `card.json` 与 `verdict.json` 会随新 revision 或当前版本覆写更新。

### 5.2 裁决准入、编译复用、去重与软撤销

- **裁决准入与编译证据复用**。`AssetLibrary.admit` 经 `asset_library/admission.py`（`load_accepted_verdict`、`check_subject_binding`、`stage_candidate`）核验 `verdict/v1`、证据哈希与主体绑定（`asset_package` 目录树或 `robot_body` 全层哈希），并做域写入、`+X` 朝向规范化、共享 UUID 规范化与包契约校验。入库不必每次重编。若同 `(uuid, revision)` 已在库中且包树与裁决哈希一致、无新预览图，`_lookup_verified_state` 直接快速返回。若裁决含已通过的 USD 编译门禁（`verdict_compile_verified_sha`）、冻结发布提供匹配 `compile_verdict`，或历史目录已有相同 `package_sha256`，且规范化后的 `staged_sha` 命中 `verified_compile_shas`，`stage_candidate` 复用编译证据并跳过冒烟编译。
- **四级单调与按栈分级**。`conventions/grades.py`（`derive_grade`、`assert_no_downgrade`）定义 `verified_static`、`verified_visual`、`verified_physics`、`verified_real_physics` 四级，禁止同 revision 或 `current` 降级，也禁止同 UUID 跨域。`conventions/verdict.py`（`derive_stack_grades`）与 `asset_library/card.py`（`build_asset_card`）在卡片记录 `primary_stack` 与按栈聚合的 `stack_grades`。
- **显式查重条件**。`admit` 默认 `dedup=False`，仅显式传 `dedup=True`（且非冻结发布）才经 `asset_library/dedup.py`（`find_existing_duplicate`）尝试复用同域且等级不低于候选的已有资产。同时提供 `source_sha256` 与 `resources_sha256` 时要求双键同中，无 `source_sha256` 仅有 `resources_sha256` 时仅按资源哈希匹配，源后缀为 `.glb` 或 `.usdz` 时允许回退按自包含 `source_sha256` 匹配。两类键只覆盖源文件或 `object/resources/`，不等同于含 Python 声明脚本的整包树哈希 `package_sha256`。
- **软撤销范围与重提分支**。`revoke_current` 调用 `catalog_db.revoke_current_revision` 删除 `current` 与 `dedup_index` 条目并写 `revoked.json`，常规基于 `current` 的检索与列表不再返回该资产。拦截发生在两处，其一是 `asset_library/publication.py`（`check_publication_target` 及 `_install_batch`）在发布预检与安装时遇到 `revoked.json` 抛出 `AdmissionError`，其二是 `AssetLibrary.admit` 进入 `_commit_staged_revision` 时检测到同 `(uuid, revision)` 已存在且目录含 `revoked.json` 会抛出 `AdmissionError`。但若调用 `admit` 重提完全重复的 `asset_package`（同 `uuid`、`revision`、`package_sha256` 与 `verdict_sha256`，无新 `preview_images` 且未降级、磁盘 `object/` 存在），`_lookup_verified_state` 会在提交前命中快速路径且不检查 `revoked.json`，直接返回原修订元数据，同时不修改目录也不恢复 `current` 或 `dedup_index`。此外 `revisions` 历史表与 `object/` 文件仍保留，带显式 `revision` 参数的 `get`、`get_card`、`instantiate` 不检查 `revoked.json`，软撤销不拦截显式按版本直读。

## 6. 检索链开销、共享空间差异与尺寸模式

### 6.1 检索路径与实际开销

检索由 `asset_library/search.py`（`search_catalog`、`_filter_candidates`、`_batch_dot`、`_score_candidate`）实现，编码器位于 `asset_library/embeddings.py`（`RemoteMultimodalEmbedder` 与离线回退 `DualModalEmbedder`）。

- **无索引全量扫描开销**。当前本地基线没有倒排、空间或近似近邻索引。每次 `search_catalog` 先对查询做向量编码（远端模式经 `ProxyHandler({})` 直连触发同步 HTTP 请求），再通过 SQLite 拉回匹配 `domain` 与 `kind` 的全部活跃行（含完整 `card_json` 与向量 BLOB），在 Python 循环中逐行 `json.loads` 并过滤等级、锚点与尺寸，随后拼装稠密矩阵做全量点积并完整排序。离线近重 `asset_library/near_dup.py`（`_scan_upper_triangle`）为 $O(N^2)$ 上三角稠密矩阵乘。`asset_library/reembed.py`（`reembed_library`）将推理放在锁外并分批提交，降低重嵌对并发写入的阻塞。
- **按栈等级与共享空间评分差异**。`_filter_candidates` 在指定 `target_stack` 时仅认 `card["stack_grades"][target_stack]` 且至少达到 `verified_static` 与 `min_grade`，未指定栈时则看整体 `grade`。打分阶段存在明显模式差异。远端多模态编码器开启 `shared_space=True`（默认 1024 维共享空间，另可存辅助视觉近重向量），同时计算同模态与跨模态点积并附带名称或别名精确匹配平局分，对于无匹配编码器文本与图像向量的过时行直接赋 `-2.0 + size_bonus` 沉底。离线回退 `builtin-hybrid-v1` 的 `shared_space=False`（文本与图像维度分离），不做跨模态点积，改为把同模态点积与词面子串命中分融合，且不会将过时编码器行置为 `-2.0`。

### 6.2 尺寸模式选项

尺寸求解由 `assetpkg/geometry.py`（`compute_aabb_flu`、`reachable_bounds`、`match_size`）与 `search.py`（`SIZE_MODES = ("strict", "prefer")`）配合完成，并已贯通 `AssetLibrary.search`、CLI、`wb.library.search` 与 `video2sim/library_tools.py`（`search_asset_library`）。

| 模式 | 过滤与求解行为 | 返回标记与加分 |
| --- | --- | --- |
| `size_mode="strict"`（默认） | 依次检查默认包围盒容差与 `PARAMS` 可达缩放，均不满足则过滤丢弃 | 标为 `exact_default`（`+0.25`）或 `param_override`（`+0.15`）并附带 `recommended_overrides` |
| `size_mode="prefer"` | 要求三维有限非负 `target_size_m`，保留不匹配资产作为可编辑基座 | 不匹配项标为 `requires_edit` 且 `recommended_overrides` 为空，仅给三轴平均比例贴合度弱平局分 |

## 7. 具身复用与 video2sim 装配发布链路

### 7.1 具身打包、装配与已知接口缺陷

`AssetLibrary` 的标准域为 `DOMAINS = ("object", "robot", "attachment")`。`admission.DOMAIN_ANCHORS` 强制 `robot` 暴露 `base_mount` 与 `flange` 锚点、`attachment` 暴露 `flange` 锚点，装配变换由 `conventions/anchors.py`（`compose_mated_pose`）计算。机器人入库由 `robot_fidelity/fidelity_tools/robot_admit.py`（`admit_accepted_robot_to_library`）收口，附件由 `robot_fidelity/attachment_flow.py`（`package_and_admit_attachment`、`resolve_or_create_attachment`）处理，场景固连由 `video2sim/assembly/composer.py`（`compose_scene`）完成。当前基线存在两处明确的具身链路限制。

- **读取器 `kind` 与 `domain` 契约错配**。`asset_library/card.py`（`build_asset_card`）将 `"robot"` 或 `"attachment"` 写入 `card.json` 的 `domain` 字段，而在 `kind` 字段写入物理形态（如 `"articulated"`）。但 `../embodiments/wb_package.py`（`load_wb_robot_package`）读取的是 `card.json` 的 `kind` 并与 `{"robot", "attachment"}` 比对，直接对标准入库包调用该加载器会触发校验失败。
- **附件复用筛选与版本漂移风险**。`attachment_flow.py` 的 `resolve_or_create_attachment` 仅按所需锚点角色名与较宽松的相似度阈值挑选首个命中项，仅凭锚点同名与相似度达标无法确认机械安装面、自由度或负载兼容。同时该函数调用 `library.instantiate` 时未传入 `revision=chosen_hit["revision"]`，实际编译的是调用时刻的 `current` 版本，可能与搜索结果卡片对应的版本不一致。

### 7.2 video2sim 草稿构建、装配验证与发布边界

`video2sim` 采用库优先检索、场景本地草稿隔离、统一 USD 组合装配与评审通过后批量发布的链路，涉及 `video2sim/library_tools.py`、`video2sim/drafts.py`、`video2sim/assembly/composer.py`、`video2sim/local_assets.py`、`video2sim/verification/assets_lock_audit.py`、`video2sim/verification/firewall_audit.py`、`video2sim/verification/scene_verifier.py`、`video2sim/delivery.py` 与 `asset_library/publication.py`。

```mermaid
flowchart LR
    A["库检索或实例化 library_tools.py"] --> B{"是否需新建或改写"}
    B -- 否 --> D["场景组合 composer.py"]
    B -- 是 --> C["本地草稿 build_reusable_object"]
    C --> D
    D --> E["锁与防火墙审计 assets_lock_audit + firewall_audit"]
    E --> F["独立只读 Reviewer 裁决"]
    F -- 拒绝 --> C
    F -- 通过 --> G["锁外暂存与目录事务发布 publish_reviewed_packages"]
    G --> H["原子覆写 assets_lock.json 与交付打包"]
```

1. **草稿本地隔离**。Builder 先用 `search_asset_library` 与 `choose_library_asset` 复用中央库资产，确需新建或改写时通过 `build_reusable_object` 生成隔离在 `<scene_dir>/.asset_drafts/<token>/` 与 `assets/<pid>/build-<token>/` 的本地草稿，并在本地跑静态编译门禁写出草稿 `verdict.json` 与 `.usda.receipt.json`。此阶段 `admitted=False`，不会向中央库写入任何正式资产或目录记录，但实例化 `AssetLibrary` 时若库根尚无 `packages/` 可能会建出空目录。
2. **装配解析与场景审计**。`composer.compose_scene`（`_resolve_participant_usd`）按 `library_uuid`、`draft_id` 或 `usd_path`（仅限静态背景、支撑或临时道具，`conventions/scene_delivery.py` 禁止将 `robot`/`attachment`/`object` 标为 `scene_local`）解析参与者，经 `runtime/usd.py`（`assert_no_embedded_physics_scene`）校验并拒绝仍带内嵌 `UsdPhysics.Scene` 的单资产（不自行剥离），再写出唯一 `/World/PhysicsScene`。对带 `attach_to` 的附件剥离原 `ArticulationRootAPI` 与世界关节、统一归入父级 `ArticulationRootAPI` 并用 `UsdPhysics.FixedJoint` 对接锚点，同时产出 `assets_lock.json`、`reset_state.json` 与 `actuation_contract.json`。随后 `audit_workspace_assets_lock`、`audit_contract_firewall`、`ood_scene_eval.audit_usd_scene` 与 `scene_verifier.verify_scene_candidate` 核对 `active_layers`、目标库无冲突或撤销、收据摘要、禁止场景层覆写物理属性及回放指标。
3. **先提交目录，再更新场景锁**。仅当场景裁决为 `accepted` 且独立 Reviewer 为 `pass` 时，`drafts.commit_scene_acceptance` 经 `drafts.publish_scene_drafts` 调用 `publication.publish_reviewed_packages`。发布先在锁外暂存并以 `compile_verdict` 做冻结校验（禁止规范化改写与去重），再持 `library_lock` 在单次 SQLite 事务内写目录并重命名包目录（故意不写 `dedup_index`，防场景派生版污染去重索引）。目录事务提交后再原子覆写 `assets_lock.json` 与 `final_acceptance.json`。两者分步顺序提交，中断后靠 `check_publication_target` 与 `check_resumed_drafts` 幂等重试。`delivery.package_scene_delivery` 拒绝未发布草稿并忽略废弃 `build-*` 目录。
4. **资产等级不自动升格**。草稿随场景通过门禁与 Reviewer 发布入库后，目录记录的仍是草稿自身裁决等级（通常为 `verified_static`），不会因场景通过而自动升格为 `verified_visual` 或 `verified_physics`。

## 8. 现行基线与 V2 建议、v4 规划对照

下表区分 `aa1f38a4` 本地代码尚未落地项与提案规划范围，规划与评审时须严格分清。

| 类别 | 现行 V1 基线（`aa1f38a4`）未实现项或遗留债 | 归属口径 |
| --- | --- | --- |
| 百万级存储与索引 | `catalog_version = 4`、压缩卡片表、SQLite 身份表、分桶存储与 CAS 硬链接去重池、float16 mmap 向量、HNSW ANN、FTS5、RTREE、不可变快照及运维子命令 | v4 规划，见 `workspace/worldbuilder/common/million-scale-asset-library-design.md` |
| 分类体系与治理 | 统一分类法、`environment` 域、`family_id`、将 `domain` 移出 `model.py`、纪元转域、血缘合规列与按来源批量撤回 | v4 规划（§2–§3、§5–§7） |
| 异构复用与准入演进 | 轻量适配器与统一操作契约、分层配方与血缘派生、两层准入分离、引用安全缓存回收及按受影响面重验 | V2 建议，见 [asset-library-v2.md](asset-library-v2.md) |
| 特殊物理与多栈耦合 | WorldBuilder `asset/v1` 单包契约尚无 `fluid`、`granular`、`cable` 独立类型与门禁，以及组合场景跨 `isaac`/`newton`/`continuum`/`coupled` 端到端实测验证（宿主另有受限 `pbd_fluid` 与 MPM 路径，见 §4.3） | 未实现 / 待验证 |
| 已知遗留技术债 | `../embodiments/wb_package.py` 读取 `card["kind"]` 错配、`robot_fidelity/attachment_flow.py` 复用未钉搜索 `revision` 且缺少机械兼容校验、`asset_library/cli.py` 的 `--domain` 仍含 `asset` 与 `material` 旧域选项（`store.py` 只将 `asset` 映射为 `object`）、`raw_intake/triage.py` 与 `object_convert/oversized_routing.py` 双份分诊规则未收口、`completeness_audit.py` 未阻断多动态体中部分子件缺碰撞 | 现行 V1 代码遗留债 |
