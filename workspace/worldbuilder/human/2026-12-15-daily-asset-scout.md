# 每日上游资产发现（asset-scout）简版（2026-12-15）

已在统一资产库 raw data 之前加上每日自动发现层：Claude Code 每天用 `deepseek-v4.1-flash`（`effort=max`）自动检索公开来源，查重后把库中缺失的高质量仿真资产下载到 raw library 新 `source` 目录，经校验与 `AssetLibrary.sync` 进入 raw `index.db`，产出日报与决策台账。

## 核心规则

- **唯一入口**：`adapters/3090/asset-scout/daily_scout.sh`（手动/定时共用）；`--dry-run` 只生成上下文与 prompt；已安装 `zzh-asset-scout.timer`，每日 03:30 自动跑。
- **只写新 source，不改旧数据**：agent 只允许在 `/data/bhz/robo-sim-work/asset-library/` 下新建 `source-<slug>-vNN/`；禁止修改已有 source、禁止直接写 `index.db` / `catalog.sqlite`，同步只能走 `source_tools.py sync-source`（`AssetLibrary.sync` + 锁重试）。
- **每日 focus 缺口**：`prepare_context.py` 只读 catalog 与 raw index，统计覆盖缺口、预算与 12 槽轮换主题（embodiment/robot/attachment/environment 等低覆盖项优先）。
- **查重与质量**：查 ledger + raw `sources.repository/revision` + source 目录；名称/入口重叠 >60% 判重复；优先 USD/URDF/MJCF、结构完整、规模 10–2000 资产；gated/私有/需登录跳过；许可如实记录不虚标。
- **安全边界**：禁止递归扫描大目录；下载直连并要求每文件有 size/sha256 基线（`.part` 断点续传、截断恢复、空文件/长度不符/非法 206 与 Content-Range 拒绝）；仅接受完整快照（禁止子集裁剪：模板必须填写 `UPSTREAM_DISCOVERED_FILES` 且等于抓取行数并写入 `discovered_files`；`finalize_source`/validator 共用契约强制显式 `discovered_files`/`discovered_bytes`、`discovered_bytes >= selected_bytes`、`snapshot_pinned=true` 并拒绝 `Org/Repo`/`<REVISION>` 等 provenance 占位），manifest 校验 download_url/package_root/package 类型；当日预算跨新 source 累计（缺 `WB_SCOUT_BUDGET_FILE` fail-closed）、保留 `/data` ≥2 TB，并发 ≤12、触线即中止剩余任务，沙箱使用私有预算文件由 host 统计整个目标 payload（raw + `.staging` + 根额外文件，超限清理未提交 payload 并写 `failed/budget_violation`，预算不虚假回升）；Grep/Glob 省略 path 按 cwd 鉴权；`--force`/失败重跑启动前清理该日期旧 result/report；source flock 在 `--max-wait-s` 内等待；`settings.json` 不含密钥，token 运行时读入且 runtime settings/hook/沙箱跟随 `WB_SCOUT_TOKEN_FILE` 隔离；PreToolUse hook 拦截扫描/破坏性命令/直写 DB/内联解释器/任意 shell 执行/环境变量 dump 与篡改（含 HOME/USER/XDG）/注释换行注入与裸 `cd`/参数缩写与 `--flag=value` 绕过/命令替换/符号链接逃逸，密钥路径全链路跟随 `WB_SCOUT_TOKEN_FILE`（含 Bash/通配），Bash 写采用 `/tmp`+当前 run_dir 白名单并跟踪局部变量拼接；ingest 脚本必须为 `.py` 且经 `run_ingest.py --source-id ...` bubblewrap 沙箱执行（仅目标来源目录、单个自有 `.locks/<source_id>.lock` 与私有预算目录可写，`.locks/` 其余只读且 flock 用 `O_NOFOLLOW`；canonical 预算/已有 raw/index.db/run_dir 只读；预检失败先于创建 raw 目标目录；解析隐藏凭据与 passwd/环境 HOME 敏感目录、重置 HOME=/tmp 并剥离 token/代理 env；全树静态扫描脚本并拒绝 `read_text/read_bytes/ctypes/__builtins__/getattr` 等）。
- **如实报告**：每天落盘 `report.md` 与 `result.json`（`wb.asset-scout.daily-result/v1`），阻塞写 `blockers`，不能只给建议或虚报完成。

## 当前验证状态

- 单测 52 项在 Python 3.8 与 3.11 均通过（含并发/跨 source 预算、已知/未知大小调度与失败预算记账、截断/416/206/Content-Range 续传、空文件/Content-Length 基线、占位 license/provenance 拒绝、显式 selection 完整快照与 package/download_url 契约、manifest/PROGRESS 崩溃恢复、sha256 复核、manifest/result 真值/旧源重放/gated 拒绝、ledger 组合过滤/source_id 校验、搜索全失败非零、sync 锁/超时分离/严格 code src、hook Round4/Round5/Round6 绕过回归（Grep/Glob 省略 path 按 cwd、注释换行、裸 cd、HOME 覆盖、Bash 动态 token、ledger --ledger 放行、非 `.py`/`read_text`、重复 source_id、成功 SYNC_RESULT 不可覆盖、超时透传）、source_lock 等待/超时、host 统计 `.staging` 并在超限时清理且预算不回升、runner `--force` 清理陈旧 result/report、真实 bwrap 沙箱读写/凭据与 HOME 隔离/单锁文件绑定/私有预算 host 记账与模板端到端、scout.env 导出）；真实库 `--dry-run` 成功生成 2026-12-15 上下文（catalog 35,709 revisions；raw 54,032 assets / 41 sources，raw index schema 无错误）。
- 阻塞：本机 18189 DeepSeek Coding 网关当前未启动；HuggingFace 当前不可达（GitHub / ModelScope 可用）。网关启动后即可真实执行每日补库；届时才会产生首个新 raw source。

详细规范见 [每日上游资产发现层设计](../common/daily-asset-scout-design.md)，运行说明见 [适配器 README](/data/zhouzihao/zzh_ws/adapters/3090/asset-scout/README.md)。
