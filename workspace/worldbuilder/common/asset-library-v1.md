# WorldBuilder 统一仿真资产库 V1 业务设计基线（2026-12-13）

本文记录 2026-12-13 的 WorldBuilder 统一仿真资产库本地代码基线，用于核对当前能力边界与已知限制。所有结论以 `code/robo-sim` 提交 `aa1f38a4`（`main` 分支）为准。除显式写出仓根外，下文相对代码路径统一基于 `code/robo-sim/src/robo_sim/world_builder/`，跨模块路径以 `../` 标明。下一阶段业务演进见 [asset-library-v2.md](asset-library-v2.md)。

## 1. 版本与命名空间边界

| 概念 | 位置或标识 | 含义与边界 |
| --- | --- | --- |
| 业务 V1 基线（本文） | `code/robo-sim` 提交 `aa1f38a4` | 当前本地代码库运行的标准资产库与周边流程 |
| 业务 V2 提案 | [asset-library-v2.md](asset-library-v2.md) | 下一阶段业务与检索演进提案，尚未合入 |
| 百万级方案 v4 | `workspace/worldbuilder/common/million-scale-asset-library-design.md` | 面向百万规模与 `catalog_version = 4` 的底层规划，尚未实现 |
| 历史独立仓 | `code/WorldBuilder/` | 合入前的历史仓库，不再承接新特性 |
| 目录模式 v3 | `asset_library/catalog_db.py` 的 `CATALOG_VERSION = 3` | 当前 SQLite 目录表结构版本 |
| 包与契约版本 | `asset/v1`、`physics-schema/v1`、`semantic-slots/v1` 及 `world-builder.verdict/v1`、`world-builder.asset-card/v1`、`world-builder.assets-lock/v1` | 单包声明与真实 JSON schema，目录 `provenance` 仅为 `verdict/v1`，下文以 `verdict/v1` 等缩写指代 |
| 原始资产索引 | `../assets/library.py` 的 `robo-sim.asset-library/1` | 宿主仓外部原始库 `index.db`，与标准库隔离 |

WorldBuilder 通过 `asset_library/raw_bridge.py`（`search_raw_sources`）只读查询外部 `index.db`，由 `raw_intake/store.py`（`RawIntakeStore`）维护原料分诊队列，由 `asset_library/store.py`（`AssetLibrary`）独占管理标准资产库。

## 2. 单包结构、多源转写与编译边界

### 2.1 单包可编辑位置图

标准资产包（`asset/v1`）把可编辑的声明脚本与二进制资源拆分到 `object/` 目录下，修改不同维度的属性对应到固定文件。

| 包内相对路径 | 承载内容与编辑职责 |
| --- | --- |
| `model.py` | 资产身份 `ASSET`、资源映射 `SOURCES`、参数表 `PARAMS`，以及 `resolve_build`、`describe_scene`、`build_runtime` 入口 |
| `assembly.py` | 部件表 `PARTS`（含 rest pose 与锚点）、运动学连接 `CONNECTIONS` 与 `resolve_assembly` 参数求值钩子 |
| `parts/geometry.py` | 视觉几何声明 `GEOMETRY`，关联各部件网格文件、局部变换与面子集 |
| `materials.py` | 按材质 UUID 索引的 `MATERIAL_RECIPES`（采用 `semantic-slots/v1` 槽位或 `custom:` 声明） |
| `bindings.py` | `(part_id, surface_id)` 到材质 UUID 的 `BINDINGS` 映射及原生用途记录 `NATIVE_BINDINGS` |
| `physics.py` | `PHYSICS` 字典（刚体、碰撞体、关节驱动、接触材质、约束与柔体/求解器透传）及 `export_runtime` |
| `resources/meshes/*.npz` | 顶点、面拓扑、法线、UV、面子集与四面体索引等二进制网格数组（另有 `resources/textures/` 存放内收贴图） |

转写默认不自动生成参数化声明。`assetpkg/ingest/transcribe.py` 的 `prepare` 写出包模板时固定写入 `PARAMS = {}`。后续仅当执行 `object_convert/auto_enrich.py` 的 `inject_auto_joint_params` 且 `PARAMS` 为空时，才会按启发式选出单个带有效限位的 `revolute` 或 `prismatic` 主关节，为其补写一个参数并改写 `assembly.py` 的 `resolve_assembly`。其余尺寸或外观参数需由作者或工具显式建模。

### 2.2 多源转写保留与丢失

原料先经 `raw_intake/triage.py`（`triage_raw_asset`）做纯 CPU 一档分诊，无 `pxr` 时归入 `pending_pxr` 避免误隔离。多源转写由 `assetpkg/ingest/transcribe.py`（`prepare`、`convert`、`infer_asset_kind`）调用 `assetpkg/ingest/extract.py`（`extract_source`、`extract_usd`、`extract_gltf`、`extract_xml`）完成，并经 `assetpkg/ingest/inventory.py`（`verify`、`mujoco_trial`）做回编核对。

- **顶层格式与保留范围**。支持 `USD`、`glTF`、`URDF`、`MJCF` 四类顶层格式并统一到 Z-up 米制。转写保留部件拓扑、`.npz` 网格、按内容哈希去重内收的贴图、刚体与关节运动学、碰撞排除对与联动耦合、`assetpkg/material_schema.py`（`semantic_route`、`native_route`）编码的语义材质槽位，以及 USD 柔体与 MJCF 求解器透传。保留可编辑数据只保证包内字段可改，不自动反求参数化 CAD，也不保证跨引擎渲染等价。
- **材质与节点图降级**。目录着色器映射到 `semantic-slots/v1` 槽位，未知 glTF 扩展留在 `native_extensions`，非目录着色器记为 `custom:`。`inventory.py` 的 `_resolve_usd_input` 仅穿透 `NodeGraph` 与 `UsdUVTexture`，其余上游计算节点降级为 `connection` 或 `unresolved`，离线重编无法还原任意节点图。
- **裸网格限制**。裸网格无顶层转写入口，仅在被 URDF 或 MJCF 引用时经 `extract.py` 的 `_read_xml_mesh_file` 读取。该函数仅支持 `.stl`、`.obj`、`.ply`、`.dae`/`.zae` 与 `.glb`/`.gltf`，`.fbx` 及其他扩展直接抛错。`.obj` 忽略 `.mtl`，`.dae` 忽略骨骼与材质。
- **缺失依赖与剥离**。`extract_usd` 主动剥离内嵌 `UsdPhysics.Scene` 并记入 `source_gaps`。代理、引导几何与无 `DeformableBody` API 的抓持曲线剔除出柔体判定。贴图缺失、部分外链缺失或 USD 组合告警在仍有有效几何且回编无差异时记入 `source_gaps` 并标 `built_source_gaps`。主文件不可读、无有效几何、不支持的 XML 网格扩展或 glTF 缓冲解码失败直接报 `error`，回编有差异标 `failed`。

### 2.3 运行时编译

编译调度位于 `assetpkg/build.py`（`compile_in_process`、`resolve_compiler`、`_apply_stack_dialect`），导出位于 `assetpkg/runtime.py`（`export_runtime`、`_compile_usd`、`_compile_glb`、`_compile_xml`）。`package` 模式执行 `model.py` 的 `build_runtime`，`declarative` 模式读字面量与 `assembly.resolve_assembly` 调用 `export_runtime`（省略 `build_runtime` 或目标栈存在 `PHYSICS.dialects` 补丁时自动走声明式路径）。`_assetpkg_import_bridge` 兼容历史独立仓旧包导入。`conventions/stacks.py` 注册四条运行栈（`isaac`、`newton`、`continuum`、`coupled`，输出 `.usda`）与三条交换栈（`mujoco`、`urdf`、`gltf`）。`_compile_usd` 统一写出 Z-up 米制千克制、复制贴图至 `./textures/` 并写回柔体 API，跨格式导出仅投影核心 PBR 槽位。`AssetLibrary.instantiate` 在产物旁原子写出 `<asset>.receipt.json` 供防火墙校验。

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

## 4. 目录标识、裁决准入、去重与撤销

### 4.1 身份目录、SQLite v3 与包布局

- **身份与 SQLite v3**。`conventions/identities.py`（`register_many`、`seed_catalog_if_missing`）维护 `<library_root>/identities.json`，`shared/` 键用 `uuid5`，其余用 `uuid4`，入库时经 `admission.canonicalize_shared_identities` 将孤立 worker 签发的 `shared/*` 材质与物理材质重映射为中央 UUID。`asset_library/catalog_db.py` 维护 WAL 模式的 `catalog.sqlite`（`meta`、`revisions`、`current`、`dedup_index`、`visual_embeddings` 五表与四条辅助索引）。`_apply_schema_atomic` 在单次 `BEGIN IMMEDIATE` 事务内原子建表消除初始化竞态，不可写目录回退 `mode=ro&immutable=1` 打开并在 `-wal` 非空时告警。
- **包布局与预览图**。包目录按 `packages/<domain>/<uuid>/<pkg_sha12>/` 存放 `object/`、`card.json`、`verdict.json`、`verdicts/<safe_rev>.json` 与预览图。同目录下首批预览图写入顶层 `previews/`，后续 revision 检测到 `previews/` 已存在时再写入 `previews/<safe_rev>/` 子目录。顶层 `card.json` 与 `verdict.json` 会随新 revision 或当前版本覆写更新。

### 4.2 裁决准入、编译复用、去重与软撤销

- **裁决准入与编译证据复用**。`AssetLibrary.admit` 经 `asset_library/admission.py`（`load_accepted_verdict`、`check_subject_binding`、`stage_candidate`）核验 `verdict/v1`、证据哈希与主体绑定（`asset_package` 目录树或 `robot_body` 全层哈希），并做域写入、`+X` 朝向规范化、共享 UUID 规范化与包契约校验。入库不必每次重编。若同 `(uuid, revision)` 已在库中且包树与裁决哈希一致、无新预览图，`_lookup_verified_state` 直接快速返回。若裁决含已通过的 USD 编译门禁（`verdict_compile_verified_sha`）、冻结发布提供匹配 `compile_verdict`，或历史目录已有相同 `package_sha256`，且规范化后的 `staged_sha` 命中 `verified_compile_shas`，`stage_candidate` 复用编译证据并跳过冒烟编译。
- **四级单调与按栈分级**。`conventions/grades.py`（`derive_grade`、`assert_no_downgrade`）定义 `verified_static`、`verified_visual`、`verified_physics`、`verified_real_physics` 四级，禁止同 revision 或 `current` 降级，也禁止同 UUID 跨域。`conventions/verdict.py`（`derive_stack_grades`）与 `asset_library/card.py`（`build_asset_card`）在卡片记录 `primary_stack` 与按栈聚合的 `stack_grades`。
- **显式查重条件**。`admit` 默认 `dedup=False`，仅显式传 `dedup=True`（且非冻结发布）才经 `asset_library/dedup.py`（`find_existing_duplicate`）尝试复用同域且等级不低于候选的已有资产。同时提供 `source_sha256` 与 `resources_sha256` 时要求双键同中，无 `source_sha256` 仅有 `resources_sha256` 时仅按资源哈希匹配，源后缀为 `.glb` 或 `.usdz` 时允许回退按自包含 `source_sha256` 匹配。两类键只覆盖源文件或 `object/resources/`，不等同于含 Python 声明脚本的整包树哈希 `package_sha256`。
- **软撤销范围与重提分支**。`revoke_current` 调用 `catalog_db.revoke_current_revision` 删除 `current` 与 `dedup_index` 条目并写 `revoked.json`，常规基于 `current` 的检索与列表不再返回该资产。拦截发生在两处，其一是 `publication.check_publication_target`（及 `_install_batch`）在发布预检与安装时遇到 `revoked.json` 抛出 `AdmissionError`，其二是 `AssetLibrary.admit` 进入 `_commit_staged_revision` 时检测到同 `(uuid, revision)` 已存在且目录含 `revoked.json` 会抛出 `AdmissionError`。但若调用 `admit` 重提完全重复的 `asset_package`（同 `uuid`、`revision`、`package_sha256` 与 `verdict_sha256`，无新 `preview_images` 且未降级、磁盘 `object/` 存在），`_lookup_verified_state` 会在提交前命中快速路径且不检查 `revoked.json`，直接返回原修订元数据，同时不修改目录也不恢复 `current` 或 `dedup_index`。此外 `revisions` 历史表与 `object/` 文件仍保留，带显式 `revision` 参数的 `get`、`get_card`、`instantiate` 不检查 `revoked.json`，软撤销不拦截显式按版本直读。

## 5. 检索链开销、共享空间差异与尺寸模式

### 5.1 检索路径与实际开销

检索由 `asset_library/search.py`（`search_catalog`、`_filter_candidates`、`_batch_dot`、`_score_candidate`）实现，编码器位于 `asset_library/embeddings.py`（`RemoteMultimodalEmbedder` 与离线回退 `DualModalEmbedder`）。

- **无索引全量扫描开销**。当前本地基线没有倒排、空间或近似近邻索引。每次 `search_catalog` 先对查询做向量编码（远端模式经 `ProxyHandler({})` 直连触发同步 HTTP 请求），再通过 SQLite 拉回匹配 `domain` 与 `kind` 的全部活跃行（含完整 `card_json` 与向量 BLOB），在 Python 循环中逐行 `json.loads` 并过滤等级、锚点与尺寸，随后拼装稠密矩阵做全量点积并完整排序。离线近重 `asset_library/near_dup.py`（`_scan_upper_triangle`）为 $O(N^2)$ 上三角稠密矩阵乘。`asset_library/reembed.py`（`reembed_library`）将推理放在锁外并分批提交，降低重嵌对并发写入的阻塞。
- **按栈等级与共享空间评分差异**。`_filter_candidates` 在指定 `target_stack` 时仅认 `card["stack_grades"][target_stack]` 且至少达到 `verified_static` 与 `min_grade`，未指定栈时则看整体 `grade`。打分阶段存在明显模式差异。远端多模态编码器开启 `shared_space=True`（默认 1024 维共享空间，另可存辅助视觉近重向量），同时计算同模态与跨模态点积并附带名称或别名精确匹配平局分，对于无匹配编码器文本与图像向量的过时行直接赋 `-2.0 + size_bonus` 沉底。离线回退 `builtin-hybrid-v1` 的 `shared_space=False`（文本与图像维度分离），不做跨模态点积，改为把同模态点积与词面子串命中分融合，且不会将过时编码器行置为 `-2.0`。

### 5.2 尺寸模式选项

尺寸求解由 `assetpkg/geometry.py`（`compute_aabb_flu`、`reachable_bounds`、`match_size`）与 `search.py`（`SIZE_MODES = ("strict", "prefer")`）配合完成，并已贯通 `AssetLibrary.search`、CLI、`wb.library.search` 与 `video2sim/library_tools.py`（`search_asset_library`）。

| 模式 | 过滤与求解行为 | 返回标记与加分 |
| --- | --- | --- |
| `size_mode="strict"`（默认） | 依次检查默认包围盒容差与 `PARAMS` 可达缩放，均不满足则过滤丢弃 | 标为 `exact_default`（`+0.25`）或 `param_override`（`+0.15`）并附带 `recommended_overrides` |
| `size_mode="prefer"` | 要求三维有限非负 `target_size_m`，保留不匹配资产作为可编辑基座 | 不匹配项标为 `requires_edit` 且 `recommended_overrides` 为空，仅给三轴平均比例贴合度弱平局分 |

## 6. 物理、材质与形状门禁边界

- **物理契约与全局规则**。`assetpkg/physics_schema.py`（`validate_physics_schema`）校验 `physics-schema/v1` 结构、接触材质 UUID、刚体模式、非负质量摩擦、惯量三角不等式与碰撞体原语类型。`conventions/physics_rules.py`（`asset_physics_errors`、`composed_scene_physics_errors`）禁止单资产内嵌 `UsdPhysics.Scene`，要求组合场景唯一 `/World/PhysicsScene` 并保留被动关节语义。
- **静态审计与确定性修补**。`object_convert/completeness_audit.py`（`audit_package`）覆盖几何、外观、运动学、动力学与语义五类审计，阻断动态 `exact`/`none` 网格碰撞器、零厚度薄片碰撞器、异常表观密度、碰撞体与视觉包围盒比例失真以及多动态体无连接分裂。漏斗前期由 `object_convert/tier0_physics_fixes.py`（`repair_thin_sheet_and_density`）和 `assetpkg/analysis.py`（`weld_compact_rigid_pack`、`add_default_damped_drives`、`effective_density_volume`）执行薄片碰撞体换盒、密度夹紧、刚体焊接与默认阻尼补齐。
- **材质与形态边界**。`object_convert/oversized_routing.py`（`classify_source_lane`）负责整场景、贴花公告牌与重型资产预分流。`assetpkg/material_schema.py`（`validate_material_recipes`）校验材质 UUID 与语义槽位完整性。`VALID_KINDS` 仅含 `rigid`、`articulated`、`deformable`，真实柔体要求存在柔体条目方可豁免刚体质量与碰撞体报错，流体、颗粒与线缆尚无独立契约类型。

## 7. 具身复用与 video2sim 草稿发布链路

### 7.1 具身打包、装配与已知接口缺陷

`AssetLibrary` 的标准域为 `DOMAINS = ("object", "robot", "attachment")`。`admission.DOMAIN_ANCHORS` 强制 `robot` 暴露 `base_mount` 与 `flange` 锚点、`attachment` 暴露 `flange` 锚点，装配变换由 `conventions/anchors.py`（`compose_mated_pose`）计算。机器人入库由 `robot_fidelity/fidelity_tools/robot_admit.py`（`admit_accepted_robot_to_library`）收口，附件由 `robot_fidelity/attachment_flow.py`（`package_and_admit_attachment`、`resolve_or_create_attachment`）处理，场景固连由 `video2sim/assembly/composer.py`（`compose_scene`）完成。当前基线存在两处明确的具身链路限制。

- **读取器 `kind` 与 `domain` 契约错配**。`asset_library/card.py`（`build_asset_card`）将 `"robot"` 或 `"attachment"` 写入 `card.json` 的 `domain` 字段，而在 `kind` 字段写入物理形态（如 `"articulated"`）。但 `../embodiments/wb_package.py`（`load_wb_robot_package`）读取的是 `card.json` 的 `kind` 并与 `{"robot", "attachment"}` 比对，直接对标准入库包调用该加载器会触发校验失败。
- **附件复用筛选与版本漂移风险**。`attachment_flow.py` 的 `resolve_or_create_attachment` 仅按所需锚点角色名与较宽松的相似度阈值挑选首个命中项，仅凭锚点同名与相似度达标无法确认机械安装面、自由度或负载兼容。同时该函数调用 `library.instantiate` 时未传入 `revision=chosen_hit["revision"]`，实际编译的是调用时刻的 `current` 版本，可能与搜索结果卡片对应的版本不一致。

### 7.2 video2sim 草稿构建、验证与发布边界

`video2sim` 采用库优先检索、场景本地草稿隔离、评审通过后由控制器批量发布的链路，涉及 `video2sim/library_tools.py`、`video2sim/drafts.py`、`video2sim/assembly/composer.py`、`video2sim/verification/assets_lock_audit.py`、`video2sim/verification/firewall_audit.py`、`video2sim/delivery.py` 与 `asset_library/publication.py`。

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
2. **选用锁定与场景审计**。`composer.compose_scene` 仅对场景规格实际选中的 `draft_id` 调用 `drafts.resolve_draft` 校验目录树、裁决、编译产物与附属资源哈希，并将选中项写入 `assets_lock.json`。随后 `audit_workspace_assets_lock` 与 `audit_contract_firewall` 核对 `active_layers` 与选中构建集合完全一致、检查目标库无冲突或撤销记录、校验所有收据摘要并禁止场景层覆写物理属性。
3. **先提交目录，再更新场景锁**。仅当场景裁决为 `accepted` 且独立 Reviewer 为 `pass` 时，`drafts.commit_scene_acceptance` 经 `drafts.publish_scene_drafts` 调用 `publication.publish_reviewed_packages`。发布先在锁外暂存并以 `compile_verdict` 做冻结校验（禁止规范化改写与去重），再持 `library_lock` 在单次 SQLite 事务内写目录并重命名包目录（故意不写 `dedup_index`，防场景派生版污染去重索引）。目录事务提交后再原子覆写 `assets_lock.json` 与 `final_acceptance.json`。两者分步顺序提交，中断后靠 `check_publication_target` 与 `check_resumed_drafts` 幂等重试。`delivery.package_scene_delivery` 拒绝未发布草稿并忽略废弃 `build-*` 目录。
4. **资产等级不自动升格**。草稿随场景通过门禁与 Reviewer 发布入库后，目录记录的仍是草稿自身裁决等级（通常为 `verified_static`），不会因场景通过而自动升格为 `verified_visual` 或 `verified_physics`。

## 8. 当前基线未实现项与演进边界

下表归纳 `aa1f38a4` 本地代码基线尚未落地或存在遗留债的范围，规划时须与提案文档严格区分。

| 类别 | 当前 V1 基线（`aa1f38a4`）未实现项或遗留债 |
| --- | --- |
| 百万级存储与索引（v4 规划） | `catalog_version = 4`、压缩卡片表、SQLite 身份表、分桶存储与 CAS 硬链接去重池、float16 mmap 向量、HNSW ANN、FTS5、RTREE、不可变快照及运维子命令，详见 `workspace/worldbuilder/common/million-scale-asset-library-design.md` |
| 分类体系、治理与业务复用（v4 规划 / V2 提案） | 统一分类法、`environment` 域、`family_id`、将 `domain` 移出 `model.py`、纪元转域、血缘合规列与按来源批量撤回属 v4 规划，详见 `workspace/worldbuilder/common/million-scale-asset-library-design.md`（§2–§3、§5–§7）。轻量适配器与统一操作契约、分层配方与血缘派生、两层准入分离、引用安全缓存回收及按受影响面重验属 V2 业务提案，详见 [asset-library-v2.md](asset-library-v2.md) |
| 物理形态扩展 | `fluid`、`granular`、`cable` 独立契约与对应求解器门禁 |
| 已知遗留技术债 | `../embodiments/wb_package.py` 读取 `card["kind"]` 错配、`robot_fidelity/attachment_flow.py` 复用未钉搜索 `revision` 且缺少机械兼容校验、`asset_library/cli.py` 的 `--domain` 仍含 `asset` 与 `material` 旧域选项（`store.py` 只将 `asset` 映射为 `object`）、`raw_intake/triage.py` 与 `object_convert/oversized_routing.py` 双份分诊规则未收口 |
