# 2026-12-05 多轮 Opus 5.5 审计闭环、Claude Code (`deepseek-flash`) + 网关 VLM 接入与全量恢复生产

## 1. 四轮独立审计与全量修复基线

围绕 `code/WorldBuilder`（L0–L4）与 `runs/world-builder` 线上台账完成了四轮独立审计-修复闭环（含原生单实例 `claude-opus-5-5-high` 第 2/3/4 轮复审）：

1. **L1 统一 Agent 执行与沙箱隔离（`runtime/agent.py`、`runtime/claude_cli.py`、`runtime/confinement.py`、`runtime/procs.py`）**：
   - 全仓（`object_convert`、`robot_fidelity`、`video2sim`、`simscale`）100% 经由单一 `AgentRunner` 执行，CI `check_single_agent_runner` 静态门禁强制校验。
   - 新增原生 **Claude Code CLI（`claude -p --output-format stream-json`）后端**：按模型族（`deepseek-*`、`claude-*`、`glm-*`、`qwen*`、`gemini-*`）或 `WB_AGENT_BACKEND` 自动路由；支持 `--json-schema` 结构化输出、`--input-format stream-json` 首轮多模态图片直传、只读权限收窄（`--tools Read,Glob,Grep`）以及 `bwrap` 内只读挂载 `/tmp/.claude_home/settings.json`。
   - 新增直连本地 AI 网关 `/v1/messages` 的轻量高并发多模态客户端 `runtime/gateway_vlm.py`（`call_gateway_vlm_json` / `annotate_vlm_batch`，并支持 `WB_TIER1_BACKEND=gateway`），单轮看图 JSON 批处理无需承受 CLI 启动与工具提示词开销。
   - 全部外部子进程（含 `robot_fidelity/_proc.py`、`video2sim` 合成/探针/Isaac 首帧抓取）统一收敛至 `runtime/procs.py`（进程组 `start_new_session=True` + 超时强杀 `SIGKILL`）。
   - 建立独立 `/data/zhouzihao/zzh_ws/runs/world-builder/runtime/metrics-venv` 与 `/data/zhouzihao/zzh_ws/runs/world-builder/models/torch_home`，`sites/default.json` 彻底清零对历史外部目录的引用；清理 `robot-fidelity-agents/*/cli/auth.json` 落盘副本，改为 `bwrap` 只读挂载。

2. **L2/L3 准入与唯一评审签发链路（`review/engine.py`、`asset_library/`、`conventions/`）**：
   - `robot_verdict.py` 与 `scene_verdict.py` 100% 经由 `review.engine.run_review` 签发（CI 禁止业务层直接引用 `ENGINE_ID`）；支持 `gating`/`reviewing` 中断态 `reactivate()` 重入恢复。
   - `stage_candidate` 在复制后的暂存目录上核验 `check_subject_binding` 消除 TOCTOU；入库同步落盘 `card.json`（`0644` 权限），并对已撤销（`revoked.json`）版本实施粘性阻断防止重入复活。
   - `catalog.sqlite` 已清理全部非 `verdict/v1` 历史条目与 `legacy_assets` 旧表（`non_verdict_revisions: 0`，当前有效 `current` 共 `1,526` 件）。

3. **L4 工作流修复（`object_convert`、`robot_fidelity`、`video2sim`）**：
   - `object_convert`：Tier-1/1.5 删除陈旧 `output.json` 防串包；Tier-1 视觉门绑定 `contact_sheet` SHA-256 证据；盲审直读 `AssetLibrary.get(uuid)["card"]` 并在降级撤销时校验 `expected_revision`；API 配额/超时中断保持 `tier2_queued` 不误判隔离；`verify.py` 的 `run_id` 纳入候选包哈希前缀避免多轮重跑 revision 冲突。
   - `robot_fidelity`：`verify_usd_body` 捕获子进程非零退出避免监控崩溃；独立 `formal_physics_verified` 与强制 `rwr_package_verified`；`supervise_guard.py` 保护 `model/versions.json` 防篡改。
   - `video2sim`：Builder 纳入 `bwrap` 保护 `out_root`，重入时重验 `verdict.json` 与 `scene_usda_sha256`，扩充 USD 物理防火墙属性并校验资产库锁一致性。

4. **门禁验证**：
   - `ci/check_standards.py --run-tests`：`[standards:OK]`，**91/91 单元测试通过**。
   - `wb.py doctor`：`ok=true`（含 `codex_bin=true`、`claude_bin=true`、`metrics_python=true`）。

## 2. 双线高吞吐生产编排

- **资产转写漏斗（Claude Code `deepseek-flash` 接管 `sol` 槽位 + `flock` 双分片并行）**：
  - `wb-object-funnel`：先清空 `stage1-200`（8 件 `tier2_queued`）与 `stage2-2000`（396 件 `tier2_queued`，`--tier2-model deepseek-flash --t2-workers 12`），随后自动推进 `stage3-shard01..07` 全量分片。
  - `wb-object-shard`：并行启动 `--only-stage3`，立即拉起 `stage3-shard01`（2,000 件，`t0=14, tier1=10, tier2=deepseek-flash x12`），与 Stage-2 同步满载运行。
- **机械臂保真度优化（Codex `gpt-6.2-astra` `xhigh` `priority` 6 槽双卡均衡）**：
  - `wb-robot-queue`：在双卡 RTX 3090 上以 `3+3` 并发槽推进 11 台待验收机械臂（保留历史 `resumed_thread` 续跑）。
