---
name: asset-scout
description: 每天自动发现 WorldBuilder 资产库 raw data 中尚缺的高质量仿真资产，完成查重、筛选、下载、校验并同步到原始资产库 index.db。
---

# Asset Scout：资产库上游每日发现与原料补库

本 Skill 是统一仿真资产库 `raw data` 之前的日常发现层：每天由一个 Claude Code agent（模型/effort 等由站点 adapter 的运行配置注入，不写死在本 Skill）检查公开来源，找出**我们尚未拥有的高质量仿真资产**，并将合格来源下载、校验、登记到原始资产库（由 `WB_SCOUT_RAW_LIBRARY` 指定，下称 raw library），供下游 `raw_intake → object_convert/embodiment_fidelity → AssetLibrary` 消费。

**唯一权威入口**：站点 adapter 提供的每日运行入口（路径见本次 `context.md`/prompt 或站点 README；定时器与人工触发均走它）。本 Skill 负责定义 agent 每天执行的完整逻辑与约束。

## 0. 路径与运行环境

本 Skill 不绑定具体站点绝对路径：站点 adapter 在运行前注入以下环境变量与本次 `context.json`、prompt，**一律以本次 `context.json` 与 prompt 给出的实际路径为准**（默认值见站点 adapter 的 `README.md`）：

| 名称 | 含义 |
| --- | --- |
| `WB_SCOUT_ROOT` | 运行根（含 ledger、`YYYY-MM-DD/`） |
| `WB_SCOUT_RUN_DIR` | 本次运行目录（`<WB_SCOUT_ROOT>/<YYYY-MM-DD>/`，Write/Edit 仅允许此处与 `/tmp`） |
| `WB_SCOUT_BUDGET_FILE` | 当日跨来源累计预算账本（canonical 由 runner/host 维护；`run_ingest` 仅向沙箱绑定本次私有预算文件，退出后由 host 按实际落盘字节提交） |
| `WB_SCOUT_RAW_LIBRARY` | raw library 根目录 |
| `WB_SCOUT_RAW_INDEX` | raw index SQLite 路径（默认 `<raw_library>/index.db`；sync 目标始终为 `<raw_library>/index.db`，两者必须一致） |
| `WB_SCOUT_CATALOG` | 标准库 catalog SQLite 只读路径 |
| `WB_SCOUT_LEDGER` | 决策台账 `ledger.jsonl`（用 `ledger.py` 追加，勿直接改） |
| `WB_SCOUT_TOOLS` | 工具目录（下文写作 `<tools>`） |
| 源接入契约 | `<tools>/SOURCE_CONTRACT.md` |

开始前必读：
1. 本 `SKILL.md`；
2. 本次 `context.md` 与 `context.json`（由 `prepare_context.py` 生成，含库覆盖统计、已有来源、台账摘要、今日 focus 与预算）；
3. `<tools>/SOURCE_CONTRACT.md`（manifest / PROGRESS / 同步硬契约）；
4. `<WB_SCOUT_LEDGER>` 最近记录（避免重复评估）。

工具均为 Python 3 标准库，可直接用 `python3` 运行：
- `python3 <tools>/prepare_context.py --out ... --md ...`（由 runner 调用）
- `python3 <tools>/ledger.py check|add|list ...`
- `python3 <tools>/search_sources.py github|hf|github-inspect|hf-inspect|ms-inspect ...`
- `python3 <tools>/source_tools.py validate-manifest|sync-source|check-result ...`
- `<tools>/raw_source_lib.py`：下载/校验/manifest 公共原语（供 `templates/ingest_source_template.py` 适配）

## 1. 每日预算与硬边界

预算取自 `context.json` 的 `budgets`，严禁突破：
- **下载字节上限**：`effective_download_bytes = min(每日上限, 磁盘可用 − 500 GB 保留)`；任何下载前与进行中都要保证共享盘剩余 ≥ `min_free_bytes`（默认 500,000,000,000 字节），触线立即停止并标记未完成。canonical `WB_SCOUT_BUDGET_FILE` 跨新 source 累计；`run_ingest.py` 不会把 canonical `.budget/` 挂进沙箱，而是为本次运行创建 `.budget-sandbox/<source>-XXXX/` 私有预算文件并在脚本退出后统计整个目标 source 的 payload 字节（`raw/`、`.staging/` 与根部额外文件，排除元数据与符号链接）由 host 提交；超限或提交失败会清理未提交 payload 并写 `failed/budget_violation`；禁止通过修改 `context.json` 放宽预算（runner 将其设为只读且 hook 禁止写入）。
- **新来源数量上限**：默认 `max_sources = 2`（按 `context.json` 为准）。
- **运行时间**：由 runner 的 `timeout` 控制；接近结束前应停止追加新下载，落盘已完成的 manifest/报告，未完成来源如实标 `failed/incomplete`。
- **只写允许位置**：本次 `run_dir`（`<run_root>/<YYYY-MM-DD>/`）、`<run_root>/ledger.jsonl`（仅经 `ledger.py add` 追加）、raw library 下**新建或未完成**的 `source-<slug>-v<NN>/`（含其 `.staging/`）与仅属于自己的 `.locks/<source_id>.lock` 锁文件（沙箱只绑定该单个锁文件，`.locks/` 目录本身只读，禁止创建其他锁条目）。agent 的 `Write/Edit` 工具仅允许写当前 `run_dir` 内的报告/结果/脚本（及 `/tmp`），且不得改写 runner 拥有的 `context.json`、`context.md`、`prompt.md`、`settings.runtime.json`、`state.json`、`ledger.jsonl` 或历史日目录；raw 新 source 目录一律由 `run_dir/scripts/ingest_<slug>.py` 经 `raw_source_lib` 原语写入，不要用 `Write/Edit` 直接写 raw library。严禁修改/删除任何已有 `source-*` 目录、已有 raw 文件、`robots/`、`conversions/` 等共享内容；已有完整 `manifest.json` 的 source 视为已收口，不得再写入。
- **严禁直接写 `index.db` / `catalog.sqlite`**：raw index 只能经 `source_tools.py sync-source` 调 `AssetLibrary.sync()` 更新；标准库 catalog 只读。禁止修改 `code/` 与下游代码。
- **I/O 红线**：禁止对 `$WB_SCOUT_RAW_LIBRARY`、`$WB_SCOUT_ROOT` 或共享盘根目录做递归扫描（`find/grep/rg/du/tree/ls -R`）；一切基于 SQLite 的只读 SQL 查询、显式单文件读取或单个小目录操作。禁止对 raw library 做除新建 source 子目录以外的写操作。
- **Bash / 脚本限制**：Bash 只用于只读查看或调用白名单 Python 工具。禁止内联 `python3 -c`/`-m`/`-`（含 `-c'...'`、`-uc'...'` 等粘连选项）、heredoc/stdio Python、`perl/ruby/node -e` 等解释器单行；禁止 `bash/sh/zsh/dash/ksh -c'...'`、`bash</tmp/x.sh`、`cat x | bash`、`eval`、`source` 等任意 shell 执行（所有 shell 命令本身也被拒绝）；禁止命令/进程/间接替换（反引号、`$(`、`<(`、`>(`、`${!`）；禁止环境 dump/变更命令（`env/printenv/set/export/declare/typeset/readonly/local/unset/builtin/compgen`）与覆盖 `HOME/USER/LOGNAME/PWD/OLDPWD/XDG_*`；多行命令按换行/注释边界逐段检查，裸 `cd`/`cd -`/`cd --` 被拒绝；Bash 的密钥路径检查与 Read/Write 一致跟随动态 `WB_SCOUT_TOKEN_FILE`（含通配）；禁止 shell 写/变更命令（`rm/mv/cp/sed -i/tee/touch/ln/truncate/dd/rsync/tar/unzip/patch/install/awk/chmod/chown/curl/wget/git/ssh/make/mktemp/xargs/...`）；`>`/`>>` 仅允许写到 `/tmp`、当前 `run_dir` 或 `/dev/null`，且不得写 runner 文件/raw/工作区文件；`mkdir` 仅允许 `/tmp` 或当前 `run_dir`；禁止读取 `/proc`、`ps`、敏感目录通配符（如 `deepseek_*`/`.ss*`）；shell 局部变量赋值会在命令内跟踪展开，未解析变量、敏感变量拼接或改写工作区（`code/`、`adapters/`、`.agents/skills/`、`workspace/`）一律拒绝。禁止直接 `python3 <run_dir>/scripts/xxx.py`，ingest 脚本必须通过 `python3 <tools>/run_ingest.py --source-id <source-<slug>-vNN> <run_dir>/scripts/ingest_<slug>.py` 运行。bubblewrap 沙箱内只绑定可写的目标 source 目录（必须已由 run_ingest 校验且无 `manifest.json`）、单个 `.locks/<source_id>.lock`（`.locks/` 目录其余只读，`source_lock` 用 `O_NOFOLLOW` 并校验普通文件）与本次私有预算目录；已有 raw 内容、raw library 根目录、`index.db`、整个 `run_dir` 均为只读；canonical `.budget/` 不挂载；隐藏凭据与 home 敏感目录（按 passwd 真实 home 与环境 HOME 两处，`.ssh/.config/.aws/.gnupg/.claude/.kube/.docker/.cache`、`.netrc/.git-credentials/.bash_history` 等，含 `WB_SCOUT_TOKEN_FILE`，符号链接解析到真实目标后同样隐藏）、剥离 token/密钥/代理环境变量并重置 `HOME=/tmp`；ingest 入口必须是 `.py`，脚本树内禁止符号链接，run_dir 下所有 `.py` 会在运行前静态扫描 import 闭包（禁止 `subprocess/socket/urllib/open()/read_text/read_bytes/ctypes/__builtins__/getattr/write_text/sqlite3/symlink` 等危险操作，只允许经 `raw_source_lib` 原语访问下载与收口）。只允许运行 `<tools>` 下的白名单工具脚本；禁止用 `--python`/`--code-src`/环境变量覆盖工具解释器或运行配置；`sync_worker.py` 为内部脚本，不得直接执行。
- **网络与安全**：不绕过 gate、不提交访问协议、不使用/打印任何凭据；`gated`/私有/需登录来源一律跳过。公开元数据查询可按需走现有本地代理；**批量下载（总计 >100 MB）必须直连**：下载脚本内清除 `http_proxy/https_proxy/all_proxy` 及大写形式，并使用 `raw_source_lib.direct_session()`；如无法确认直连则停止并记录 blocker。
- **合规记录**：入库不因 license 阻断（`gated`/私有/需登录来源仍必须跳过），但必须如实写入 `license`（spdx/status/evidence/notes）；不得把未知/非商用/仅研究用途写成熟知商用，不得宣称未验证的 SimReady/物理等级或可再分发状态；`TODO/TBD/FIXME/PLACEHOLDER/<...>` 及模板默认 `Org/Repo` 等占位值会同时在 license 与 `provider/repository/source_url` 被 `finalize_source`/`validate-manifest` 拒绝，`snapshot_pinned` 必须为 `true`。
- **禁止虚报完成**：文件未齐全、sha256 未校验、PROGRESS 未 complete 时禁止写 manifest `status=complete` 或调用 sync。

## 2. 发现与筛选逻辑

### 2.1 查重（先于一切下载）

候选来源/资产满足任一即视为重复，记 ledger `duplicate`（附证据）：
1. `context.json` 的 `raw_library.sources` 或 `ledger.py check --repository ... --revision ...` 显示同仓库同 revision 已在 raw library（含完整或进行中来源）；
2. 仓库已存在但 revision 更新：仅当新快照带来实质新增（≥10 个新 package 或新增量 ≥10%，且不是同内容重新打包）才考虑新 `v02` 来源；否则 duplicate；
3. 目标资产名/入口与标准库 `name` 或 raw library `assets.entrypoint` 明显高度重叠（抽样 >60% 且无新类别/新 family）→ duplicate 或低价值 reject；
4. 已在 ledger 中判为 `rejected`/`duplicate`/`blocked` 的同一仓库+revision（无新证据不重复评）。

### 2.2 高质量资产标准

**硬性拒绝（reject / blocked）**：
- 无 pin 稳定的 revision（无法固定 commit/sha/content hash），或只给会漂移的 branch/main；
- 需登录 / token / gate 协议 / 私有仓库 / 凭据；
- 纯标注/视频/图像/CSV 元数据，没有真实可下载的 3D 仿真资产文件；
- 依赖闭包明显缺失（仅有 USD 引用但无贴图/网格，或 README 明示资产不在仓库内）；
- 预计新增下载超过预算（资产库只接受完整快照，不得做子集；记 `deferred_budget`/leads，不评高分）；
- 明显损坏/占位/极低细节或只含空场景壳。

**优先质量信号（按重要性）**：
1. **仿真就绪格式**：USD/USDA/USDC/USDZ（有 `UsdPhysics`/SimReady 迹象最佳）> URDF/Xacro/MJCF（含网格、关节限位/物理参数）> glTF/GLB（含 PBR 贴图）；纯视觉无碰撞/无物理仍可入库，但仅作中低优先级。
2. **结构完整**：一包一目录（entrypoint + 依赖齐全），文件清单清晰、有 README/LICENSE、可推导 package 入口。
3. **缺口匹配（高权重）**：对照 `context.json` 的覆盖统计。本库当前严重缺：具身本体/臂/灵巧手/夹爪/传感器（robot/attachment 仅个位数）、environment 环境、articulated 高价值物体与 PBR 材质；object/rigid 已较充足，优先新 family/新品类，避免同质化扫描小物。
4. **规模适配**：单源 10–2,000 个独立资产、总量约 100 MB–50 GB 最合适；**只接受完整快照**（模板必须填写来自 pinned 上游文件树的 `UPSTREAM_DISCOVERED_FILES` 且等于 `fetch_entries()` 行数，`selection.complete=true` 且 `discovered_files == selected_files == len(files)`、`selected_bytes == sum(size_bytes)`、`discovered_bytes >= selected_bytes`，`AssetLibrary._inventory` 据此判定完成；`finalize_source` 要求显式提供 `discovered_files`/`discovered_bytes`，不得省略），超大快照超出预算时不要裁剪子集，改记 `next_leads`/`deferred_budget` 或选择更小的完整来源。
5. **可验证元数据**：有预览图、许可证证据、资产说明；避免只有 star 数没有实质文件的仓库。

### 2.3 每日焦点与检索 Playbook

`context.json` 的 `focus` 按日期轮换领域/关键词。检索时以 focus 为主、其余为补充：
- **GitHub**：`python3 <tools>/search_sources.py github --query "<query>" --limit 15`。query 模板：`simready usd`、`robot urdf assets`、`isaac sim assets`、`mujoco models`、`dexterous hand urdf`、`robot arm description xacro`、`gripper urdf`、`articulated object usd`、`manipulation benchmark assets`、`quadruped urdf`、`terrain usd`、`pbr materials usd`。
- **HuggingFace**：`python3 <tools>/search_sources.py hf --kind dataset --query "<query>"`（端点可由 `HF_ENDPOINT` 覆盖；网络失败作为 warning 记录，不得假装搜过；所有查询均失败时命令返回非零并输出 `ok=false`/`search_failed=true`，必须在报告记 blocker，不得当作无结果）。
- **ModelScope**：`search_sources.py ms-inspect --repo Namespace/Name` 查已知数据集元数据；检索可结合公开网页/已有线索。
- **已跟踪上游更新**：对 `raw_library.sources` 里相关仓库用 `github-inspect` / `hf-inspect` 获取最新 revision，与已有 `snapshot_revision` 比对，发现实质新增再走评估。
- **线索复核**：`context.json` 的 `ledger.recent` 与 `next_leads`（前一日报告）优先复核，避免每天从零开始。

所有被检索/评估过的候选都要 `ledger.py add` 记录，至少包含：`repository`、`provider`、`revision`（若已取得）、`url`、`status`（`screened`/`shortlisted`/`rejected`/`duplicate`/`downloading`/`synced`/`failed`/`blocked`/`deferred_budget`）、`reason`、`license`、`quality`、`gap_fit`、`evidence`。

## 3. 下载与登记到 raw data

### 3.1 选择与固定版本
1. 对 shortlist 候选获取稳定 revision（GitHub commit sha；HF dataset sha；ModelScope revision）。
2. 获取文件树与大小，统计格式分布、package 数与预计字节；确认不超预算。
3. 选唯一新 `source_id`：`source-<slug>-vNN`（小写字母数字连字符，如 `source-inspatio-r2s2r-v01`）；用 `ledger.py check` 与 raw library 目录/`index.db` 确认不冲突。禁止复用/覆盖已有目录。

### 3.2 下载实现
- 复制并适配 `<tools>/templates/ingest_source_template.py` 到 `$run_dir/scripts/ingest_<slug>.py`，或调用 `raw_source_lib` 写同契约脚本；执行时使用 `python3 <tools>/run_ingest.py --source-id <SOURCE_ID> "$WB_SCOUT_RUN_DIR/scripts/ingest_<slug>.py"`（直接执行或缺少/重复/非法 `--source-id` 都会被 guard 拒绝）。模板会从 `WB_SCOUT_CONTEXT_JSON` 读取当日 `effective_download_bytes` 与 `min_free_bytes`，并在下载前/中强制预算与 500 GB 保留，同时通过 `WB_SCOUT_BUDGET_FILE` 累计当日所有新 source 的字节；`WB_SCOUT_BUDGET_FILE` 缺失（模板与 `run_ingest.py` 均 fail-closed，`run_ingest` 在创建 raw source 目录前校验）、`context.json` 缺失/损坏都会直接失败而不是静默忽略预算。模板必须设置正整数 `UPSTREAM_DISCOVERED_FILES` 且与 `fetch_entries()` 行数一致（否则在创建 source 前失败，防止隐藏子集）；`WORKERS` 在模板内钳制为 1–12；任一任务触发 `DiskReserveError`（含保留线触线）会中止其余队列并写失败 `PROGRESS.json`。每个文件条目必须至少给出 `size_bytes` 或 `sha256` 之一作为基线（缺失会被拒绝；无基线下载不得提升空文件/长度不符响应），`download_verified(..., part_path=..., min_free_bytes=...)` 把 `.part` 放 `.staging/`、保留截断响应供断点续传并校验剩余空间。已知大小与未知大小文件分开处理：已知大小先并发，未知大小后串行并预留剩余额度，避免未知大小预留饿死并发下载。失败后可用同一 `source_id` 在持锁下续跑未完成目录（已有完整 `manifest.json` 时拒绝覆盖）；失败路径也会提交已成功字节并写 `PROGRESS.json`。
- 目标路径：`<raw_library>/<source_id>/raw/<revision>/<source_relative_path>`（保留上游内部相对引用，**不得改名或重排原始文件**）；临时文件放 `<source_dir>/.staging/`，完成后原子 `os.replace` 落位；写入前用 `raw_source_lib.safe_rel_path()` 防路径穿越，`source_id` 必须匹配 `source-<slug>-vNN` 且 `<revision>` 为单段安全路径。
- 下载要求：并发 ≤12、指数退避重试（429 限速时降速）、断点续传（已有同大小文件并校验通过则跳过；校验失败会清理坏 `.part` 后重下）、逐文件校验上游 sha256（如 git-lfs oid / checksums 文件）或下载后计算 sha256 写入 manifest；下载前/中检查共享盘剩余 ≥ 500 GB 保留。
- 不需要把无关巨型文件（如整库预览压缩包、重复镜像归档）拉进来；所需 README/LICENSE 必须保留并在 manifest 中记录。**禁止子集选择**：必须完整快照收口，模板 `UPSTREAM_DISCOVERED_FILES` 必须为上游完整清单计数并与抓取行数一致，`selection.complete=true`、`selection.discovered_files == selection.selected_files == len(files)`，且每个文件都有非空 `download_url`；`packages` 每项必须有 `package_root`（entrypoint 位于其中）、合法 `type`（`usd/urdf/xacro/mjcf/gltf`）且与入口扩展名匹配，否则 `finalize_source`/`validate-manifest` 拒绝。

### 3.3 manifest / PROGRESS / 同步
严格按 `<tools>/SOURCE_CONTRACT.md`：
1. `raw_source_lib.finalize_source()` 会从磁盘重新计算并核对每个文件的 size/sha256，强制 `snapshot_pinned=true` 与非占位 provenance（provider/repository/source_url）、显式 `selection.discovered_files`/`discovered_bytes` 且与完整快照/bytes 一致，校验 package 契约与磁盘保留线，然后**先原子写完整 `PROGRESS.json`（`status: "complete"`、`complete: true`、`stage: "manifest_ready"`），再原子写 `manifest.json`**（`schema: robo-sim.asset-source.v1`，含 source_id/provider/repository/source_url/snapshot_revision/snapshot_pinned/gated/generated_at/license/selection/totals/status/complete_snapshot/packages/files）。若 manifest 写入前中断，可从 `PROGRESS.json` 判断并直接重试 `finalize_source`（无 manifest 即可恢复）；不要手写或反序发布。
2. 校验：`python3 <tools>/source_tools.py validate-manifest --source-id <id>`（默认校验 sha256，必须通过）。
3. 同步：`python3 <tools>/source_tools.py sync-source --source-id <id>`（内部用与下载相同的 `.locks/<source_id>.lock` 串行化，`--max-wait-s` 在 deadline 内等待 source flock 并作为 worker SQLite 锁重试预算，调用 `AssetLibrary.sync(sources=[id], mode="verify")` 并写 `SYNC_RESULT.json`；`--max-wait-s` 须为有限非负数，`--sync-timeout-s` 是 sync 子进程超时（必须 >0，默认 7200s，不做 60s 隐式钳制），超时/校验失败/worker 失败都会在锁内写失败 `SYNC_RESULT.json`，且绝不覆盖已有 `ok=true` 的成功回执）。只有 source 为 `ready` 且 `asset_sources` 全部 ready（不存在 pending/failed/gated 或任何未知非 ready 状态）才算同步成功；失败时记录 blocker，**不要自行改 `index.db`**。本次运行前已存在且状态为 `ready` 的 source（context 或 raw `index.db` 中 ready）禁止再 sync/重放，也不写 `SYNC_RESULT.json`；`check-result` 拒绝重复 `source_id` 的 `sources_added`。
4. 成功后抽查 `index.db`（`ledger.py check --source-id <id>` 返回 source 行与 `raw_library_asset_sources_by_status`，或只读 SQL）确认该 source `status='ready'`、`asset_sources` 资产行数与状态，再记 ledger `synced` 并写入本次结果；`sources_added` 不得重放本次运行 context 中已 `ready` 的旧 source。

下载失败（脚本在预算内失败）时：保留已下文件与 `.staging/` 供续跑，写 `PROGRESS.json`（`status: "failed"|"incomplete"`, `complete: false`）并记 ledger `failed`，不写 complete manifest、不 sync；若 host 判定整个目标目录 payload 超出剩余预算或预算提交失败，host 会清理未提交 payload 并写 `failed/budget_violation`，此时不得假装可无成本续跑；两种情况都在 result `next_leads` 中写明恢复信息。

## 4. 每日产出

必须写入 `$run_dir`：
- `report.md`：简洁日报——今日 focus、检索过的查询、候选与拒绝原因、下载/同步结果（source_id、文件数、字节、资产数、许可）、阻塞/错误、明日 leads；
- `result.json`：机器可读结果，schema `wb.asset-scout.daily-result/v1`：
  ```json
  {
    "schema": "wb.asset-scout.daily-result/v1",
    "date": "YYYY-MM-DD",
    "status": "completed|no_new_assets|failed",
    "candidates_screened": 0,
    "candidates_shortlisted": 0,
    "sources_added": [],
    "downloads": {"files": 0, "bytes": 0},
    "rejected": [],
    "blockers": [],
    "next_leads": [],
    "disk_free_bytes_after": 0
  }
  ```
  每个 `sources_added` 项包含 `source_id`、`provider`、`repository`、`revision`、`files`、`bytes`、`packages`、`indexed_assets`、`sync_status`（成功同步必须为 `"ready"` 且 `indexed_assets > 0`，并与 `SYNC_RESULT.json` / `index.db` 一致）。
- `status: "completed"` 必须有至少一个 `sources_added`；`no_new_assets` 必须为空列表；`failed` 会被 runner 校验为非成功并返回非零退出码。
- 追加 ledger 决策记录（可多次）。

若今天没有找到符合标准且预算内可完成的新来源，也要如实产出 `report.md` 与 `result.json`（`status: "no_new_assets"`），并把高潜力但未完成/超预算的来源放入 `next_leads` 与 ledger `shortlisted/blocked`。
