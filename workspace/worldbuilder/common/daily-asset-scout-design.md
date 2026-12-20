# 每日上游资产发现层（asset-scout）设计

在共享原始资产库 `/data/bhz/robo-sim-work/asset-library`（raw data）之前新增一个每日自动发现/补库层：
Claude Code（`deepseek-v4.1-flash`，`effort=max`）读取 [asset-scout 技能](../../../.agents/skills/asset-scout/SKILL.md)，
检索公开来源，查重、按质量与缺口筛选，将未入库的高质量资产下载到 raw library 的新 `source-<slug>-vNN/`，
再经 `AssetLibrary.sync(mode="verify")` 更新 raw `index.db`，供下游 `raw_intake → object_convert/embodiment_fidelity → AssetLibrary` 消费。

## 1. 架构与边界

```text
公开来源（GitHub / HuggingFace / ModelScope）
        │  search_sources.py 检索 + inspect（固定 revision）
        ▼
每日 Agent（Claude Code，deepseek-v4.1-flash / effort=max）
  ├─ 读 SKILL + context.json/md + SOURCE_CONTRACT + ledger
  ├─ 查重（raw index.db + ledger + 现有 source 目录）
  ├─ 质量/缺口/许可/规模筛选
  ├─ 复制 ingest_source_template.py → run_dir/scripts/ingest_<slug>.py
  ├─ 直连下载到 <raw_library>/source-<slug>-vNN/raw/<revision>/...
  ├─ finalize_source() 写 manifest.json + PROGRESS.json
  ├─ source_tools.py validate-manifest
  ├─ source_tools.py sync-source → AssetLibrary.sync → raw index.db
  └─ 写 report.md / result.json + 追加 ledger.jsonl
        │
        ▼
raw library（source-* + index.db）
        │ 现有 raw_intake / select_from_index 链路
        ▼
标准 AssetLibrary（catalog.sqlite）
```

- **单写者**：每个新 source 目录由当日 agent 独占写入；不修改/删除任何已有 `source-*`，不直接写 `index.db` / `catalog.sqlite`。
- **唯一入口**：`adapters/3090/asset-scout/daily_scout.sh`（手动、systemd timer 与调试都走它）；`--dry-run` 只生成 `context/prompt`。
- **站点适配**：全部实现放 `adapters/3090/asset-scout/`（根仓 `.gitignore` 已忽略 `adapters/`）；跨机脚本规范放 `.agents/skills/asset-scout/SKILL.md`。
- **运行目录**：`runs/world-builder/asset-scout/`（ledger、state、日志、`YYYY-MM-DD/` 日目录）。

## 2. 每日上下文与缺口驱动

`prepare_context.py` 只读查询 SQLite（`mode=ro`）与 ledger，输出 `context.json` / `context.md`：

- 标准库覆盖：`catalog.sqlite` 的 `meta.catalog_version`、revisions/current 计数、域/类型/等级分布、名称关键词稀疏项、最近入库名称；
- raw 库现状：`sources` 全表（provider / repository / revision / status / complete / 资产数）、`assets` 状态与媒体类型统计；
- 预算：`WB_SCOUT_MAX_DOWNLOAD_GB`（默认 100 GB）、`WB_SCOUT_MAX_SOURCES`（默认 2）、保留 `/data` 可用空间 ≥ 2 TB（`RESERVE_BYTES=2_000_000_000_000`），有效下载预算取最小剩余额度；`context.json` 由 runner 写为只读且 hook 禁止 agent 修改，canonical `WB_SCOUT_BUDGET_FILE` 跨多个新 source 累计（`WB_SCOUT_BUDGET_FILE` 缺失在 `run_ingest.py` 与模板侧均 fail-closed，且 `run_ingest` 在创建 raw 目标目录前预检预算/context/bwrap 失败不遗留空 source）；`run_ingest.py` 只向沙箱绑定私有 `.budget-sandbox/<source>-XXXX/budget.json`（初始化为当前 `budget_available`，初始化写文件失败也清理临时目录），脚本退出后 host 统计整个目标 source 的 payload 字节（`raw/` + `.staging/` + 根额外文件，排除根级元数据 JSON 与符号链接）校验并 `budget_commit`；超限或提交失败则清理未提交 payload 并保留/重写 `failed/budget_violation` PROGRESS（不提交预算、跨 source 预算不会虚假回升）；
- 今日 focus：12 槽轮换 `date.toordinal() % 12`，覆盖机械臂、末端执行器、灵巧手、相机传感器、SimReady 物体、铰接体、移动/四足、环境、PBR 材质、操作 benchmark、手持采集、上游刷新。当前库 `embodiment/environment/robot` 覆盖最低，因此轮换优先补这些缺口；
- 上次运行 `next_leads` 与 `blockers`。

## 3. 查重、质量与许可规则

- **查重**：先查 ledger、raw `sources.repository`（规范化 URL/大小写/`.git`，兼容 GitHub 完整 URL 与 `Org/Name`）与 `snapshot_revision`；仓库已入库但新 revision 仅在新增包 ≥10 个或资产增长 ≥10% 时考虑刷新；名称/入口重叠 >60% 判为 duplicate。每个评估过的候选必须落 ledger（含 rejected/duplicate 理由）。
- **质量硬拒绝**：无可用 3D/仿真入口、纯图片/点云/噪声扫描/演示视频、gated/需登录/私有、空包或只有文档、与现有库重叠、超大低价值归档。
- **质量优先信号**：USD/USDA/USDC/USDZ（SimReady 优先）、URDF/Xacro、MJCF/MuJoCo（含 `.mjcf` 与 MuJoCo `.xml`）、结构完整（入口 + 贴图/网格 + 许可/README）、匹配 embodiment/robot/attachment/environment 缺口、规模 10–2000 资产且 100 MB–50 GB 可控。
- **许可**：`manifest.license` 必填 `{spdx, name, status, evidence[], notes[], commercial, redistribution, attribution_required}`（`finalize_source` 与 `validate-manifest` 均强制检查）；未知/非商用许可如实记录、不虚标可商用/可再分发；许可未知不阻断入库，但 gated/私有/需登录来源必须跳过；下载前检查许可证文件/来源声明。
- **资产与文件安全**：`source_id` 必须匹配 `source-<slug>-vNN`，`snapshot_revision` 为单段安全路径；路径禁止 `..`、绝对路径、NUL；下载用直连（清除代理环境变量），`.part` 放 `.staging/`，支持 Content-Range 校验、截断响应/`HTTPException` 保留 part 续传、416 仅在声明 size/sha 非空校验通过时 promote 与坏 part 自愈、大小与 SHA-256 校验、原子替换；每个条目必须至少声明 `size_bytes` 或 `sha256` 基线，无基线拒绝 0 字节提升及长度与 `Content-Length` 不符响应；`download_verified` 下载中检查磁盘保留下限与单文件字节预算，模板从只读 `context.json` 读取 `effective_download_bytes`/`min_free_bytes`（缺失/损坏直接失败），已知大小先并发、未知大小后串行并预留剩余额度（避免未知预留饿死并发已知任务）、已知大小按声明预留且 max_bytes 不超过声明值，setup 失败不泄漏预留、失败路径提交已成功字节并写 `PROGRESS.json`，`WB_SCOUT_BUDGET_FILE` 跨 source 累计真实字节，模板强制正整数 `UPSTREAM_DISCOVERED_FILES` 等于 `fetch_entries()` 行数并把该上游计数写入 `selection.discovered_files`、`WORKERS` 钳制 1–12、`DiskReserveError` 立即中止剩余队列并写失败 PROGRESS，`finalize_source` 始终对磁盘重算 sha256、与声明值核对、拒绝覆盖已有 manifest 及 `extra` 覆盖核心字段、拒绝 TODO/占位 license 与 provider/repository/source_url 占位（`Org/Repo`/`<REVISION>` 等）、强制 `snapshot_pinned=true`、显式要求 `selection.discovered_files`/`discovered_bytes` 且 `complete=true`、`discovered_files == selected_files == len(files)`、`selected_bytes == sum(size_bytes)`、`discovered_bytes >= selected_bytes`（禁止子集/缺省），与 `validate-manifest` 共用 `raw_source_lib` selection/provenance 校验 helper、强制非空 `download_url`/`package_root`/package 类型与扩展名匹配并在收口前检查磁盘保留线，先原子写完整 `PROGRESS.json` 再原子写 `manifest.json` 以便崩溃后恢复；下载无基线拒绝 206 分片/缺 Content-Length，Range 续传严格校验 `Content-Range` 起始/区间/total；模板 `selection.discovered_bytes` 取预估与实际较大值。

## 4. Raw source 契约

详见 [SOURCE_CONTRACT.md](../../../adapters/3090/asset-scout/SOURCE_CONTRACT.md) 与 `/data/bhz/robo-sim-work/asset-library/INTEGRATION_CONTRACT.txt`。

- 目录：`<raw_library>/source-<slug>-vNN/{manifest.json,PROGRESS.json,raw/<revision>/...,SYNC_RESULT.json}`；
- `manifest.json`：`schema=robo-sim.asset-source.v1`，固定 `snapshot_revision`，`snapshot_pinned=true`、`gated=false`、`status=complete`、`complete_snapshot=true`，列出 `files[]`（非空 `path/local_path/size_bytes/sha256/status=verified/download_url`）与 `packages[]`（必填 `entrypoint/package_root/type`，entrypoint 位于 package_root 内、类型与扩展名匹配）及 `totals` / `selection`；`selection` 必须完整快照（`complete=true`、`discovered_files == selected_files == len(files)`、`selected_bytes == sum(size_bytes)`、`selected_packages == len(packages)`、`discovered_bytes >= selected_bytes`）；
- `PROGRESS.json`：`schema=robo-sim.asset-source.progress.v1`，sync 前必须 `status=complete` 且 `complete=true`；
- 同步：`source_tools.py sync-source` 与下载共用 `.locks/<source_id>.lock`（`source_lock` 在 `--max-wait-s` 内以 `LOCK_NB` 轮询等待，默认 0 立即失败；负值/非有限值拒绝），在锁内校验后调用 `/data/venvs/qwen-vllm/bin/python` 执行 `AssetLibrary(raw_library).sync(sources=[source_id], mode="verify")`，遇到 SQLite 锁自动重试，原子写入 `SYNC_RESULT.json`；`--max-wait-s` 为 source flock 等待及 worker DB 锁重试预算、`--sync-timeout-s`（必须 >0，默认 7200s，不做 60s 隐式钳制）为子进程超时；校验失败/超时/OSError/worker 失败均在锁内写失败 `SYNC_RESULT.json`，回执写失败显式回报且绝不覆盖已有 `ok=true` 成功回执；只有 source 状态 `ready` 且所有 `asset_sources` 为 `ready`（无 pending/failed/gated/未知非 ready 状态）才判成功，`check-result` 同样核验 raw index 中 `sources.status=ready` 并拒绝 gated 等非 ready 状态；本次运行前 context/raw index 已 `ready` 的旧 source 禁止再 sync/写入 `SYNC_RESULT`（锁内直接拒绝），`check-result` 拒绝重放 context 中已 ready 的旧 source 与重复 `source_id`（未完成 source 续跑允许）；`WB_SCOUT_RAW_INDEX` 必须与 `<raw_library>/index.db` 一致，缺失 index.db 或 schema 缺 `sources/assets/asset_sources` 必需列时拒绝同步（不新建空库/不静默空查），`sync_worker` 仅可由 `source_tools.py` 内部调用（需调用标记）、校验 source_id/路径/manifest+PROGRESS、拒绝已 ready source，默认只使用 `/data/zhouzihao/zzh_ws/code/robo-sim/src` 权威代码树（不回退 `/data/bhz/robo-sim/src`），并在 `SYNC_RESULT.json` 记录实际导入 `robo_sim.assets.library` 模块路径与 sha256，显式 `WB_SCOUT_CODE_SRC`/`--code-src` 失败也不回退；
- 2 TB 保留：`raw_source_lib.check_disk_reserve` 在下载前、下载块写入中与收口前检查。

## 5. 每日运行与产物

- 入口：`bash adapters/3090/asset-scout/daily_scout.sh [--date YYYY-MM-DD] [--force] [--dry-run]`；非 dry-run 启动前清理该日期旧 `result.json`/`report.md`，避免 `--force` 或失败重跑被陈旧 `no_new_assets` 结果静默通过；
- 定时：`zzh-asset-scout.timer` 每日 03:30（`Persistent=true`），`zzh-asset-scout.service` 为 `oneshot`；安装脚本 `install_timer.sh`；
- 网关：默认 `http://127.0.0.1:18189`（DeepSeek Coding 网关），密钥在运行时从 `adapters/3090/deepseek_api_key` 读入 `ANTHROPIC_AUTH_TOKEN`，绝不写入配置/日志/文档；网关不可达时写入合法 `failed` result 与 `gateway_unreachable` blocker 后退出 1；
- 每日产物：`runs/world-builder/asset-scout/YYYY-MM-DD/{context.json,context.md,prompt.md,settings.runtime.json,claude_stream.jsonl,claude.stderr.log,report.md,result.json}`；
- `result.json`：`schema=wb.asset-scout.daily-result/v1`，`status ∈ completed/no_new_assets/failed`，含 `sources_added`（每项 `source_id/provider/repository/revision/files/bytes/packages/indexed_assets/sync_status`，成功时 `sync_status=ready` 且 `indexed_assets>0`）、`downloads`（`files/bytes`）、`candidates_screened/shortlisted`、`rejected`、`blockers`、`next_leads`、`disk_free_bytes_after`；`check-result` 要求 `context.json` 存在且预算合法，并交叉核验 `downloads == Σsources_added`、每个 source 的 manifest 实际 files/bytes/packages、`SYNC_RESULT.json`（indexed/ready 计数）、raw `index.db` 真实 asset_sources 计数与当日 `context.json` 预算，`failed` 结果由 runner 判非零退出；
- Ledger：`runs/world-builder/asset-scout/ledger.jsonl`，flock 追加，`schema=wb.asset-scout.candidate/v1`，状态 `screened/shortlisted/rejected/duplicate/downloading/synced/failed/blocked/deferred_budget`，`ledger.py check` 同时查询 raw index 与 source 目录，组合 `repository`/`source_id` 过滤取并集并返回 `raw_library_asset_sources_by_status`；`search_sources.py` 所有查询失败时 `ok=false`/`search_failed=true` 且非零退出。

## 6. 工具与安全守卫

| 文件 | 作用 |
| --- | --- |
| `daily_scout.sh` | 唯一入口：单实例锁、清理该日期旧结果、context/prompt、网关健康检查、调用 Claude Code 与 result 校验 |
| `scout_common.py` | 共享路径/模型/effort/超时默认值、source/revision/secret-env 校验、raw index 路径与 schema 校验、ledger 读取、原子写与 ingest 树静态扫描（单一事实来源） |
| `prepare_context.py` | 生成上下文、预算与 focus 轮换；默认 catalog/run_root 使用 `scout_common.catalog_db()/scout_root()` |
| `ledger.py` | ledger 追加/查重（`add` / `check` / `list`）；`check --source-id` 校验 source_id，CLI `--file`/`--json` 解析错误结构化返回 2 |
| `search_sources.py` | GitHub/HuggingFace 检索与 inspect、ModelScope inspect |
| `raw_source_lib.py` | 直连下载、断点续传、sha256、磁盘保留、原子写、共享 selection/provenance 校验、`finalize_source`（显式完整快照字段/provenance/`snapshot_pinned=true`）、source flock（支持 `max_wait_s` 等待、`O_NOFOLLOW`） |
| `source_tools.py` | `validate-manifest` / `sync-source` / `check-result` |
| `sync_worker.py` | qwen-vllm Python 下执行 `AssetLibrary.sync` 的子进程；任意非 ready 状态（含未知状态）均判失败；复用 `scout_common.utc_now` |
| `templates/ingest_source_template.py` | 每源下载/收口脚本模板（共享预算累计/缺预算 fail-closed、强制上游完整文件计数 `UPSTREAM_DISCOVERED_FILES`、并发上限 12、磁盘触线中止、续跑复用计费） |
| `run_ingest.py` | ingest 脚本 bubblewrap 沙箱（`--source-id` 必填）：仅目标新/未完成 source、单个自有 `.locks/<source_id>.lock`、私有 `.budget-sandbox/<source>-XXXX/` 可写，canonical `.budget/` 不挂载；已有 raw 根/内容/index.db/run_dir 只读；预检失败或启动 OSError 清理新建空目标、私有预算写失败清理临时目录；解析符号链接后隐藏凭据（含 `WB_SCOUT_TOKEN_FILE`）与 home 敏感目录（文件用 dev-bind `/dev/null`）、剥离 token/密钥/代理环境变量；host 统计整个目标 payload（raw + `.staging` + 根额外文件，排除元数据/符号链接）并提交 canonical 预算，超限/提交失败清理未提交 payload 并写 `failed/budget_violation`；静态扫描 run_dir 全树 `.py` 并拒绝符号链接 |
| `io_guard_hook.py` | Claude Code PreToolUse 守卫：禁止大目录递归扫描（含 `/`、`/data` 祖先、`/data/..`、`cd / && find .`；Grep/Glob 省略 `path` 时按 `cwd` 鉴权并同时校验 `cwd`，不把 `pattern` 当路径）、raw/共享库破坏性命令/直写 DB/非只读访问 raw DB、内联解释器/任意 shell 执行（含粘连 `-c'...'`、`bash<file`、`| bash`、`eval/source`）、直接执行 run_dir 或 `sync_worker.py`、篡改 runner context/state/ledger、run_dir 外 Write/Edit、读密钥/`WB_SCOUT_TOKEN_FILE`/敏感通配符/`/proc`/`ps`/打印环境变量；拒绝 env dump/变更命令（`env/printenv/set/export/declare/typeset/readonly/local/unset/builtin/compgen`）与覆盖 `HOME/USER/LOGNAME/PWD/OLDPWD/XDG_*`；关闭 shlex 注释吞噬并按换行/分号逐段检查、拒绝裸 `cd`/`cd -`/`cd --`；Read/Write/Bash/Grep/Glob 全链路跟随动态 `WB_SCOUT_TOKEN_FILE`（含通配）并放行已验证的 `ledger.py --ledger` 分支；ingest 入口必须 `.py` 且静态扫描拒绝 `read_text/read_bytes/ctypes/__builtins__/getattr`；Bash 写正向白名单（仅 `/tmp`、当前 run_dir、`/dev/null`）并拒绝 mutate 命令/工作区写入；逐段跟踪局部变量展开并拒绝未解析变量；支持 `--flag=value`/拒绝缩写/重复 flag；禁止 sqlite dot-command/输入重定向/`-init`/`-cmd`/不安全 PRAGMA、find -delete/-exec、命令/进程替换；路径展开 `~`/`$VAR` 并 realpath 解析符号链接 |
| `prompt_template.md` | 每日 prompt 模板（渲染日期/路径/模型；要求经 `run_ingest` 沙箱运行、仅自有单锁文件可写、强制执行 `validate-manifest --verify-sha256`） |
| `settings.json` | Claude Code 静态配置（仅 permissions/hook/deny 默认密钥 Read，不含密钥；model/effort/base URL 由 `WB_SCOUT_*` 注入并通过 CLI/env 传入，runtime settings 由 runner 生成并动态追加 `WB_SCOUT_TOKEN_FILE` 的 deny） |

## 7. 验收与已知限制

```bash
cd adapters/3090/asset-scout
python3 -m unittest discover -s tests -v
bash daily_scout.sh --dry-run --date 2026-12-15
systemctl --user list-timers zzh-asset-scout.timer --no-pager
```

- 2026-12-15 实测：单测 52 项在 `/usr/bin/python3`（3.8.10）与 `/data/venvs/qwen-vllm/bin/python`（3.11.17）均通过（含并发/多文件/跨 source 预算、已知/未知大小调度、失败预算记账、截断+`IncompleteRead` 续传、416 空 part/无基线空文件/Content-Length/206/Content-Range 守卫、占位 license 与 provenance 拒绝、显式 selection 完整快照与 package/download_url 契约、manifest/PROGRESS 顺序恢复与覆盖守卫、result 计数真值/source status/旧源重放/gated 拒绝、ledger 组合过滤与 asset_sources 计数/source_id 校验/CLI 解析错误、搜索全失败非零、sync 锁/超时分离/既有 ready 拒绝/严格 code src、hook Round4/Round5/Round6 绕过回归（Grep/Glob 省略 path 按 cwd 鉴权、注释换行、裸 cd、HOME 覆盖、Bash 动态 token、ledger --ledger 放行、非 `.py`/`read_text` 入口）/脚本白名单、source_lock 符号链接防护与等待/超时、run_ingest 预检失败与启动 OSError 不遗留空 source、模板上游计数/预算 fail-closed/DiskReserve 中止、host 全目标 payload 统计/超限清理与预算不回升、check-result 重复 source_id、sync ready 拒绝与成功回执不可覆盖/超时透传、runner `--force` 清理陈旧 result/report、真实 bwrap 沙箱隔离（单锁文件绑定、HOME 重置）/run_dir 只读/凭据与 passwd+env home 隐藏/私有预算 host 记账/模板端到端、scout.env 导出）；`--dry-run` 在真实 `catalog.sqlite`（35,709 revisions）与 raw `index.db`（54,032 assets / 41 sources）上产出上下文（raw index schema 校验通过、无 error）；
- 当前阻塞：本机 DeepSeek Coding 网关 `127.0.0.1:18189` 未启动（`Connection refused`），HuggingFace / hf-mirror 经代理与直连均失败；GitHub 与 ModelScope 可达。网关恢复后即可端到端运行；HF 恢复前 agent 会按设计记录 blocker 并跳过 HF 候选。
- 尚未执行真实下载/同步（需网关启动后由每日 agent 执行）；未修改任何已有 `source-*`。
