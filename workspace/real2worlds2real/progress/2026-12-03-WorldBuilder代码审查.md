# 2026-12-03 WorldBuilder 代码审查

**结论：当前资产库里的等级和交付包的 `pass` 还不能当作验收依据。** 三条工作流都有构建方自己写 verdict、自己定等级的入库路径，底层入库校验只看 `status` 字段。交付校验会放过带绝对路径的包。多处门控在缺输入时默认通过。这批问题修完之前，库内等级和交付结论都要人工复核。

## 范围与证据

- 代码 [`code/WorldBuilder`](../../../code/WorldBuilder/AGENTS.md)，commit `2a476d3`。对照的规则是该仓 `AGENTS.md`。
- 审查期间，`robot_fidelity/fidelity_tools` 和 `tools/arm` 有他人尚未提交的改动。第 3 节的行号以 HEAD 为准，等这批改动落定后需要复查。
- 规范门禁和测试的输出见 [收据](../../../runs/world-builder/code-audit-20261203/README.md)。门禁失败 5 项，测试 40 项中 1 项失败。
- 每条末尾标出核实程度：
  - **实测**：实际运行过。
  - **复核**：本人对照代码或数据确认过。
  - **读码**：来自分模块只读审查，未逐条重跑。

只做了审查，没有改代码。`code/` 属于受限目录，改动需要先获得许可。

---

## 1. video2sim

### 高

- **V1 交付校验放过绝对路径**。`conventions/scene_delivery.py:65-104` 不扫描 `scene.usda` 和 `assets_lock.json` 里的路径。拿 `runs/world-builder/l1-closed-loop-20261202/scene_delivery_l1` 实测，校验返回 ok，但它的 `assets_lock.json` 仍有 5 处 `/data/...`；该包早于当前的 `delivery.py`，不过校验器本身确实没拦。
  **改**：用 `UsdUtils.ComputeAllDependencies` 解析 USD 依赖，同时扫描 JSON 中的路径字段，出现绝对路径或解析后越出交付目录的路径即拒绝。〔实测〕
- **V2 `file_sha256` 只覆盖 7 个固定文件**。见 `delivery.py:249-268` 和 `scene_delivery.py:87-104`。`assets/`、`scene_local/` 下打包的资产没有哈希，被改动也查不出来。
  **改**：对整个目录递归算哈希；校验时要求 manifest 列出的文件集合等于实际文件集合（manifest 自身除外）。〔校验器侧复核〕
- **V3 回执门控弱，可由 Builder 自交**。`scene_delivery.py:82-85` 接受 `pass/passed/accepted`，不检查子维度，不核对 `review_id`，也不绑定 scene sha。prompt 让 Builder 自己调用 `package_scene_delivery`。
  **改**：只接受 closed loop 产出的 `final_acceptance`，按 profile 跑 `validate_reviewer_verdict`，并绑定改写前的 scene sha。〔复核〕
- **V4 扰动门控缺字段即放行**。`closed_loop.py:350-358, 405-410`：只要有一条 trial 缺 `task_completed`，状态就变成 `delegated_to_independent_reviewer`，于是 `pert_ok=True`。trial 数据由 Builder 自报，阈值也没读 profile。
  **改**：缺字段判失败；扰动由 gate 自己重跑，或由 Reviewer 签名。〔复核〕
- **V5 续跑把未验证的结论当作通过**。`closed_loop.py:484-555`：
  - 续跑时不重跑 `validate_reviewer_verdict`；
  - 重算时 `thin_gate_ok = usd_ok and visual_ok` 漏掉了 `pert_ok`（第 518 行）；
  - `usd_audit` 缺失时按 ok 处理；
  - 已有的 `final_acceptance.json` 直接信任。

  **改**：续跑和正常路径共用一个回执函数，并完整复验。〔第 518 行复核，其余读码〕
- **V6 fidelity 闭环实际没跑 LPIPS、IoU 和质心检查**。`closed_loop.py:300, 364, 378` 直接使用 Builder 自报的 `similarity`。probe 对象由 Builder 选，旧的 probe manifest 直接复用。
  **改**：gate 内调用 `verify_scene_candidate`；probe 覆盖 `assets_lock` 里全部非机器人参与者；manifest 记录 `asset_sha256`。〔读码〕
- **V7 lite 拿不到模型时静默降级**。`dino_depth_metrics.py:647-653, 672-678` 中 `require_neural` 默认为 False，权重加载失败后改用亮度梯度和网格特征，结果仍可 `pass`。`closed_loop.py:384` 和 `wb.py eval-lite` 都没有强制开启。
  **改**：gate 路径强制 `require_neural=True`；`backend_id` 以 `fallback_` 开头时直接拒绝。〔复核〕
- **V8 LPIPS 出错时回退到 L1，却仍按 LPIPS 阈值判定**。见 `scene_verifier.py:28-40`。
  **改**：去掉回退；模型只加载一次。〔读码〕
- **V9 `verify_scene_candidate` 缺输入时默认通过**。`scene_verifier.py:101-112, 142, 191-222`：缺 audit 时伪造 `{"ok": True}`，缺 relight 或 mask 也不报错。
  **改**：按 profile 的 `require_*` 把缺失输入记为失败。〔读码〕
- **V10 直接给 `usd_path` 的参与者绕过资产库**。见 `assembly/composer.py:348-355, 397-401`。最低等级只统计带 grade 的条目，所以场景里有未入库的机器人时，仍可能报告 `verified_physics`。
  **改**：robot、attachment、object 一律使用 `library_uuid`，未入库的只能放进 `ephemeral_props`；只要有未入库参与者，最低等级记为 `unadmitted`。〔读码〕

### 中

- **场景层改写了资产的关节**。`composer.py:204-271` 改写 joint 的 `localPos/Rot`，删除 ArticulationRoot，停用 world joint，与单向契约冲突。**改**：挂载组合移到 `attachment_flow`，作为新 revision 入库；至少要把这些覆盖写进 `assets_lock` 以便审计。〔读码〕
- **交付时路径改写会静默跳过**。`delivery.py:150-184` 有四个问题：
  - 缺失的文件直接 `continue`；
  - 外部 USD 只复制单个文件，它的贴图和子层都丢了；
  - `symlinks=True` 会把指向包外的软链原样保留；
  - 输出目录等于源目录时，会先把源删掉。

  〔读码〕
- **校验器的物理约定检查不全**。不读 USD 里实际的重力和 PhysicsScene 路径，不查 `kilogramsPerUnit`；子进程分支也不查 composition errors（见 `world_frame.py:188-230`）。〔复核〕
- **USD 审计用子串识别机器人**。`ood_scene_eval.py:112-128` 里的 `"g1"` 会命中 `mug1`，导致这类物体跳过空腔检查。**改**：按 `assets_lock` 中的 domain 判断。〔读码〕
- **反作弊有漏洞**。任务物体用 world FixedJoint 固定、或设成 kinematic，都只记录不判失败；重力允许 ±0.25 的幅值误差和约 18° 的倾斜（`ood_scene_eval.py:186-299`）。〔读码〕
- **Reviewer 的只读保护靠事后比对哈希**。快照漏掉软链和工作区外的文件，Reviewer 以 `danger-full-access` 运行（`closed_loop.py:42-142`）。codex 调用没有超时，`max_rounds=0` 时轮数无上限。〔读码〕
- **Builder 可以自审入库**。`library_tools.py:117-138` 由 Builder 自己传 verdict 和等级；`search_asset_library` 不透传 `min_grade`。〔读码〕
- **Isaac 适配器和 composer 的产物对不上**：
  - prim 布局一边是 `/World/Scene/Objects`，一边是 `/World/Objects`；
  - 资产包一边找 `asset_bundle.json`，一边产出 `asset.usda`；
  - `photograph` 检查的文件名是 `isaac_lab_scene_adapter.py`，实际文件叫 `isaac_scene_adapter.py`；
  - 依赖 `code/real2worlds2real` 里的 `isaac_physx_compat` 和 `real2sim_harness`，没有声明。

  〔读码〕
- **引用了不存在的文件**。`observation/blender_fit.py:19` 和 `measurement.py:188` 引用的 worker 和 harness 在仓里都没有。〔读码〕
- **路径和环境变量**：
  - `closed_loop.py:38-39` 的默认值指向 `runs/real2worlds2real/...`；
  - reviewer prompt 写死了 `/data/venvs/qwen-vllm` 和 `/data/bhz/.../deps`；
  - 没有使用 `cfg.codex_bin`；
  - 用了 `ZZH_OUTPUT_DIR`、`RW2R_RENDER_GPU_INDEX` 这类非 `WB_*` 变量；
  - DA3 加载时做 `sys.path.insert`，缺 `addict` 时伪造一个模块塞进 `sys.modules`（`dino_depth_metrics.py:406-466`）。

  〔读码〕

### 扩展性

- **profile 是写死的**：
  - `prompts.py:30, 102` 用 `if prof.name == "fidelity"`，其他一律按 lite 处理；
  - `wb.py` 的 `--profile` choices 写死；
  - profile 里的 `max_lpips`、`min_object_iou`、`max_centroid_shift`、`min_relight_*`、`min_perturbation_rate` 都没有消费者；
  - `render_isolated_probes.py:151` 的默认 prim 写死为 `/World/Objects/black` 和 `peach`。

  **改**：提供 `register_profile()`，profile 自带 gate、相似度后端和 prompt 片段，阈值只从 profile 读取。
- **重复代码**：`render_ood_probes.py` 几乎是 `render_isolated_probes.py` 的复制；sha256 函数有 5 份；续跑路径和正常路径各构造一遍回执。
- **零散问题**：
  - lite 续跑读取 `dino_depth/dino_depth_report.json`，但进程内调用不写这个文件，已通过的轮次续跑后会被判失败（`closed_loop.py:507`）；
  - delivery 丢掉了 composer 产出的 `actuation_contract.json`；
  - `selected_assets.json` 和 `scene_local/manifest.json` 没有消费者。

---

## 2. 资产转写（object_convert）

### 高

- **O1 重复入库，等级被写死的值覆盖**。`run_funnel.py:979` 以 `--admit-library` 调用 dispatcher，先入库一次。但 `library_admission` 没有写回 `status.json`，`tier15_runner.py:29-39` 读不到，于是用写死的 `grade="verified_physics"` 再入库一次；同 revision 的 upsert 把等级覆盖掉。
  **改**：只保留一处入库，等级取自 verdict。〔写死值复核，调用链读码〕
- **O2 构建方自写 verdict，并自评 physics**。见 `run_funnel.py:598-628` 和 `tier15_runner.py:130-136`。只要有碰撞体就给 `verified_physics`，没有跑过仿真。
  **改**：这两层最多给 `verified_visual`。〔读码〕
- **O3 复用上一轮的视觉产物**。`run_funnel.py:306-433` 不清理 `work/visual_metrics.json` 和 `contact_sheet.png`；渲染包在 `except Exception: pass` 里，也不检查返回码。本轮渲染失败时，上一轮的指标会被当成本轮结果入库。
  **改**：每轮开始先清空；失败要写进状态。〔读码〕
- **O4 入库失败被吞掉**。`dispatcher.py:358-361` 只改了内存里的返回值，`status.json` 仍是 `accepted`（测试日志里出现 `library admission failed` 后流程照常继续）。`admit_batch.py:169-176, 233` 把失败的也计入 admitted，并返回 0。
  **改**：持久化 `failed` 状态并抛出异常。〔dispatcher 复核〕
- **O5 不能作为包导入**。模块用 `from common import ...` 加 `sys.path` 注入。实测 `import WorldBuilder.object_convert.dispatcher` 报 `ModuleNotFoundError: No module named 'common'`。`store.py` 导入 phase1 时会把 `object_convert/` 塞进全局 `sys.path`。
  **改**：改为相对导入，CLI 用 `python -m`。〔实测〕
- **O6 生成的包写死了本机路径**。`phase1/transcribe.py:45, 471` 和 `generate_batch_tasks.py:476, 536, 625` 往 `model.py` 里写入 `os.environ.get("RWR_ASSET_REBUILD_ROOT", "<本机路径>")` 和 `sys.path.insert`，入库后的包换台机器就失效。
  **改**：生成的代码改为 `from WorldBuilder.object_convert import decomposed_runtime`。〔读码〕

### 中

- **运行时用文本或 AST 改写包的源码**。`auto_enrich.py:71-151` 和 `dispatcher.py:65-95` 匹配不到时，会在文件末尾追加一份重复定义；这段逻辑两处各写一份，而当前模板已经不需要这种迁移。**改**：删除迁移代码，参数化的 limit 做成模板里的数据字段。
- **Gold 复用在 verdict 出具后又改了包**。`run_funnel.py:686-739`：入库的字节和 verdict 覆盖的字节不一致，异常时 `return None`。
- **缺成对渲染时默认通过**：
  - `visual_verify.py:444-452` 在 `unpaired_visual_health_only` 时返回 passed；
  - `completeness_audit.py:370` 在 IoU 为 None 时放行；
  - `run_funnel.py:436` 没有指标时记为 `not_run`，不加标记。
- **字段名读错**。`run_funnel.py:149` 读的是 `issues`，`transcribe.py` 写的是 `source_gaps`，错误被 `except: pass` 掩盖，权限检测永远为空。〔复核〕
- **超时和退出码**。blind audit 超时没有捕获，整轮崩溃且不写 ledger（`run_funnel.py:771`）；`run_funnel` CLI 恒返回 0；`generate_single_task` 出错时静默返回 None。
- **子进程环境**。dispatcher、verify、visual_verify、run_funnel、tier1_luna、tier15_patch 都没有用 `cfg.subprocess_env`。
- **USD 不写 `kilogramsPerUnit`**（`decomposed_runtime.py:709`）。规则要求同步换算，底层校验也没检查这一项。
- **写死单个资产的特例和模型名**。`phase1/transcribe.py:325-338` 写死了 `benchmark_dishwasher_001` 和 `/root/Looks/ml_body`；`gpt-6.2-sol` 写死在多处。**改**：用 case 里的 `identity_key_override` 字段；模型名由 CLI 或配置注入。

### 扩展性与重复

- `phase1/package_runtime.py`（434 行）没有任何调用方，内容与 `decomposed_runtime.py` 重复。
- **等级推断有两份**（`dispatcher.py:309`、`admit_batch.py:50`），只要有 contact sheet 就给 visual。IoU 阈值在三处分别是 0.95、0.97、0.98。**改**：建一个 `grading.py`，放一张阈值表和一份从 gate 到等级的映射。
- registry 缺失时静默回退到 `DEFAULT_REGISTRY`（`dispatcher.py:45`）；后缀到格式的映射有三份；`shader_definitions.json` 和 `shader_port_map.json` 没有声明为包数据。
- **机器路径**。`visual_verify.py`、`runtime_probe.py`、`select_from_index.py` 里的已冻结为债务；`run_funnel.py` 的 `"/data"` 磁盘检查没被 CI 发现。

---

## 3. 机器人保真度优化（robot_fidelity）

审查期间本节涉及的目录正在被修改，结论需在改动提交后复查。

### 高

- **R1 等级虚标**。`robot_packager.py:192` 的默认等级是 `verified_real_physics`，`wb robot package` 不传等级，任意 USD 都按最高等级入库；arm_physics 的标定证据没有任何消费路径。
  **改**：等级改为必填；`verified_real_physics` 必须附 arm_physics 报告，并校验其中的 provenance。〔复核〕
- **R2 打包函数自己写 verdict**。见 `robot_packager.py:293-302` 和 `attachment_flow.py:158-166`；`resolve_or_create_attachment`（第 253 行）直接使用 `builder_fn` 返回的 verdict。
  **改**：verdict 由独立 reviewer 产出，并绑定 review sha、submission sha 和 `model_revision`。〔读码〕
- **R3 `model_revision` 只绑定根 layer**。`fidelity_tools/workspace.py:105-112` 和 `turntable.py:200` 只对根文件算哈希。OpenArm 的 `v12.usda` 子层引用了未登记的 `v12-wrist-roll.usdc`；UR5-CB 的 `current-stage.usda` 子层指向 `runs/...`。送审后改子层，照样能入库。
  **改**：`versions.json` 记录 `GetUsedLayers()` 返回的全部 layer 的 sha，逐层校验。〔读码〕
- **R4 数据集的关节符号映射只作用于 q**。`arm_physics/datasets.py:32, 46, 63` 的 `_map` 只对 q 加 sign 和 offset，qd、qdd、tau、current 都不跟着变号；同一份 `joint_map` 在 `to_model`（第 93 行）又映射一次。sign=-1 的关节逆动力学会算错。
  **改**：adapter 只输出硬件约定，映射统一放在 `to_model` 里做。〔adapter 侧复核〕
- **R5 arm_physics 没有接入**。没有 CLI，也没有调用方；SKILL.md 第 16 行写的命令并不存在；`hardware_joint_map` 也没有生产者。
  **改**：增加 `tools/arm physics MODEL CONFIG`，输出报告和 provenance，供打包时读取。〔读码〕

### 中

- **入库前不复核 gate**。`start.py:280-281` 在 host review 之后以 `formal=False` 重读 submission，不比对 `submission_sha256`，存在 TOCTOU 窗口。
- **版本信息没有进入资产库**。`model_revision`、submission sha 和物理溯源都不写进包、card 或 verdict（`start.py:314-327`），`assets_lock` 因此无法追溯到哪一版 body。
- **先改中央注册表，后做校验**。`robot_packager.py:67-82` 和 `attachment_flow.py:93-105` 先调用 `register_many`，后续步骤失败时会留下没有对应包的身份；而 `admit` 内部本来就会注册。**改**：删除这两处预注册。
- **被动关节没有守护**。`verify_usd_body.py:45-54` 的 `profile()` 不比较 drive 的 stiffness、damping、maxForce，也不比较 MassAPI。把 0 改成 400 也能通过 formal 校验，违反规则 5。
- **夹爪装配位姿算错**。`attachment_flow.py:231-234, 266-269` 忽略了部件的 `rest_pose`，与 `composer.py:101-108` 的算法不一致；测试 `test_robot_and_attachments.py:248` 把错误的值固定了下来；锚点缺失时静默返回 `None`。
- **`describe.py` 加载 USD 的问题**：
  - 未设限位时 USD 回退为 ±inf，代码却当作有限位处理（第 72 行）；
  - 没有 world 关节的根 link 会被静默丢弃（第 118 行）；
  - 不检查 upAxis 是否为 Z；
  - `find(...) or SubElement` 用了 Element 的真值判断，会重复追加（第 19 行）。
- **导出和建模**：
  - `export.py:32-39` 写了质量属性，却没有 prepend `MassAPI`；
  - armature 没有做单位换算，导出的增量会覆盖声明值；
  - `arm.py:66` 没有清零 `body_gravcomp`，带 gravcomp 的模型算出的重力矩是错的。
- **宽泛 except**。`start.py:399-418` 把基础设施异常（例如缺少 codex）当成 gate 未通过，会再起一轮 Builder；`workspace.py:33-49` 和 `tools/arm:36-49` 的解释器链会静默回退。
- **硬编码路径和非 `WB_*` 变量**：
  - `tools/arm` 写死了 `/data/zhouzihao/.../.runtime`、`/data/bhz/.../isaac` 和 blender 路径；
  - 用的是 `ARM_METRICS_PYTHON`、`BLENDER_BIN`、`ARM_USD_PYTHON`，而 config 里已有对应的 `WB_*` 项；
  - `start.py` 用 `shutil.which('codex')`，没有用 `cfg.codex_bin`；
  - `worker.py:15` 由 `ROOT.parents[1]` 推出 runs 目录。
- **静默忽略参数**：
  - `base_part` 或 `tool_part` 拼错时，落到启发式结果；
  - `hardware_joint_map` 中无效的条目被丢弃；
  - 非 USD 格式时忽略 `drop_subtrees`。
- **`builder_fn` 的返回值有两种含义**（`attachment_flow.py:253` 和第 284 行）；scene_local 分支不检查 FLU 和 PhysicsScene；附件复用阈值 `text_sim > 0.15` 过低，且不要求锚点和尺寸匹配。

### 扩展性

- **flange 和工具 link 靠臂型命名猜**。`robot_packager.py:96` 按 `"wrist_3"`、`"link7"` 匹配，猜不到就取最后一个 part；没给 flange 时默认用单位位姿。G1、OpenArm、Vega 会选错。**改**：每个臂在 `anchors.json` 里显式声明 base、tool 和 flange，缺失就报错。
- **打包流程重复**。robot 和 attachment 的打包流程约 70% 相同，两边都 import 私有函数 `_replace_top_level_literal`。
- **arm_physics 的扩展限制**：
  - 只支持 `franka_yaml` 一种覆盖格式；
  - 符号求解穷举 `2^nj` 种组合，29 自由度跑不动；
  - body 名取叶子名，双臂左右同名时会冲突；
  - `residual_structure` 是空桩。
- **`arms/*` 内部布局不统一**：
  - panda 的 protocols 是平铺文件，其余是子目录；
  - kuka 的 model 用子目录，其余是平铺；
  - kinova 在 model 目录里放了代码；
  - ur5-cb 的 46 个版本中有 41 个用越出仓库的相对路径；
  - 多个 arm 有未登记的 usd。

  **改**：在 `arms/README.md` 里定下 schema，由 `new_model` 和 CI 校验。

---

## 4. 底层（asset_library、conventions、config、CLI、CI、打包）

### 高

- **B1 入库只看 verdict 的 `status` 字段**。`asset_library/store.py:187-197` 接受 `accepted/passed/pass/verified`，不绑定包 sha、reviewer 或 `model_revision`。三条工作流里的自写 verdict 都是靠这一点入库的。
  **改**：定义 `verdict/v1`，必填 `reviewer_id`、`package_sha256`、`model_revision`（含全部 layer 的 sha）和各 gate 的结果；等级由 gate 结果推导，不再接受调用方传入。〔复核〕
- **B2 等级可被覆盖，且没有历史**。`store.py:482` 用 `ON CONFLICT(uuid) DO UPDATE`，不检查等级是否只升不降；旧 revision 的记录被覆盖，`instantiate` 只能拿到最新一版。
  **改**：以 `(uuid, revision)` 为主键，另存当前指针；等级只升不降。〔复核〕
- **B3 不能作为包安装**。`pyproject.toml` 直接放在包目录里，`find_packages` 得到的是 `asset_library`、`video2sim`、`tests` 这些顶层包，没有 `WorldBuilder`，入口 `WorldBuilder.wb:main` 无法解析。`config.py` 用 `parents[1]` 推出 zzh_ws 根目录；全仓有 26 处 `sys.path.insert`。
  **改**：改为 `src/WorldBuilder/` 布局，或显式配置 `package-dir`；机器相关的路径改为必须配置。〔实测 find_packages〕
- **B4 CI 是红的，门禁也不全**。HEAD 本身已超过冻结值。`check_standards.py` 只查裸 `except:`，只匹配 `/data/zhouzihao/` 和 `/data/bhz/` 两个前缀，查不到 `except Exception`、`/data/venvs`、`"/data"`，也查不到非 `WB_*` 的环境变量。〔实测〕

### 中

- **尺寸匹配用子串找轴**。`card.py:131` 和 `store.py:227` 判断 `"y" in "body_height_m"` 为真，于是高度参数同时扩大了 Y 和 Z；`box_size_m` 因为含 "x" 被映射到 X 轴；两份 `axis_map` 的顺序还不一样。**改**：PARAMS 显式声明 `axis` 字段，或按完整词匹配。〔实测〕
- **编译失败时静默换编译器**。`store.py:338-354` 在 `ValueError` 后改用 decomposed_runtime，子进程失败后再换一次；还会改写全局 `os.environ`；`resolve_assembly` 抛出的 `TypeError` 被吞掉（第 277-279 行）。**改**：编译器由包自己声明，失败就直接抛出。〔复核〕
- **`admit` 静默跳过不存在的预览图**（第 437 行）。〔复核〕
- **`config.py` 的问题**。doctor 里的 `library_root_parent ... or True` 恒为真；`mujoco_fallback` 写死了 `/data/zhouzihao/.local/bin/python3.12`；机器相关的默认路径都集中在这里，而 CI 豁免了这个文件。**改**：把默认值移到站点配置（`adapters/`），代码里只留相对路径默认值。〔复核〕
- **检索**。`embeddings.py` 实际是哈希 n-gram 加颜色直方图；`embedding_model_path` 被接收但从未使用，属于空转字段；`search` 每次全表扫描，并逐行解析 JSON。**改**：embedder 做成插件接口，硬过滤下推到 SQL。〔复核〕
- **约定校验不全**。`validate_usd_stage_conventions` 不检查 `kilogramsPerUnit`，子进程分支也不检查 composition errors（`conventions/world_frame.py:188-230`）。〔复核〕
- **重复与私有依赖**。`_literal_assign` 有 6 份，sha256 函数有 5 份；`store.py` 引用了 `world_frame` 的私有函数 `_replace_top_level_literal`。**改**：集中到一个公开模块，例如 `conventions/pyliteral.py`。
- **CLI**。`wb.py:18-19` 残留一段空的 `if ... pass`；`run-loop` 的 `--model gpt-6.2-astra` 和 `--profile` 的可选值都写死了。
- **重名**。`code/robo-sim/src/robo_sim/showcase/world_builder.py` 里也定义了 `WorldBuilder` 和 `WorldBuilderConfig`，接入时容易混淆。

---

## 修改顺序

后一步依赖前一步。每项修复先补一个能复现问题的测试。

1. **底层 B1、B2**：定义 `verdict/v1`；等级由 gate 推导，只升不降；保留 revision 历史。
2. **去掉自写 verdict 和写死的等级**：O1、O2、R1、R2，以及 video2sim 的 `library_tools`。
3. **门控在缺输入时判失败**：V4–V9、O3，以及视觉缺成对渲染的情况。
4. **交付校验**：V1–V3，再用新的校验器重验现有交付包。
5. **包化和配置**：B3、O5、O6；路径统一走 `WorldBuilderConfig`；CI 门禁补上 `except Exception`、`/data` 和非 `WB_*` 变量的检查；拆分超长文件，让 CI 回到绿色。
6. **逻辑 bug**：R4 和 arm_physics 的其余问题、尺寸匹配、夹爪装配位姿、Isaac 适配器。
7. **扩展性**：profile 注册表、每臂 `anchors.json`、PARAMS 轴声明、抽取重复代码。
