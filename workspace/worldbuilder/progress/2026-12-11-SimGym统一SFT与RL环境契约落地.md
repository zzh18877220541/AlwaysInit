# 2026-12-11 SimGym 统一 SFT 与 RL 环境契约落地

## 背景与目标

`v2s`（`video2sim`）场景重建已具备 OpenUSD 底座、重置复现与扰动验收，但此前输出停留在工作区草稿（带宿主机绝对路径与手写 `run_rollout.py`），尚未接通 `robo-vlm` 的 SFT（`robo.action_events/v1.1` + Topic 2 极简 `<think>`）和常驻多槽 RL（`EmbodiedEpisodeLoop` v5/v6）。同时，内部 VLA/VLM 在线 RL 不需要面向 Coding Agent 的三容器 Harbor 隔离开销。

本次按 `code-taste`（零重复造轮子、单一真相源、核心/站点分离）与 `review` 四层漏斗规范，在 `robo-sim` 与 `robo-vlm` 各自独立 worktree 中落地 `SimGym`（`robo-sim.simgym/v1`）。

## 交付内容

1. **`robo-sim`（分支 `feat/simgym`，worktree `.scratch/wt-simgym`）**：
   - 新增薄核心包 `src/robo_sim/simgym/`（`spec.py`, `randomizer.py`, `compiler.py`, `entry.py`, `__main__.py`）：对齐 `robo.action_events/v1.1` 规范 Action100 `parts` 顺序、全载荷 `simgym_sha256`/`reset_state_sha256`/`task_revision` fail-closed 校验、确定性 `reset(seed)` 物体/光照/相机/System 0 随机化，提供 `python -m robo_sim.simgym {build,validate,record,serve}` 唯一权威入口。
   - 新增 `src/robo_sim/data/semantic_export.py`：与 `robodata_export.py` 并列，消费同一份录制流，导出 `robo-vlm data export-semantic-sft` 兼容 JSONL（`m→cm`、`wxyz→xyzw`、`fine_captions`、时钟对齐、`hands`/`binary_arms`）与不含外层标签的 3 行 `sim_truth` `<think>`。
   - `src/robo_sim/rl/stage_progress.py`：注册 `simgym` 可验证阶段进度评估器。
   - `src/robo_sim/world_builder/video2sim/delivery.py`：新增单向桥接函数 `deliver_simgym`（零循环依赖）。
   - `docs/SIMGYM.zh-CN.md`：同步落盘契约、CLI 与环境变量 Hook 文档。
2. **`robo-vlm`（分支 `feat/simgym-remote-rl`，worktree `.scratch/wt-robo-vlm-simgym`）**：
   - `src/robo_vlm/training/rl/rollout/episode.py`：放开 `action_protocol='action_events'` 对 `session_backend='remote'` 的支持，核对 `simgym_sha256` 并下沉 `libero.semantic` 延迟导入。
   - `src/robo_vlm/envclient/embodied.py`：为 `EmbodiedSession` 补齐 `source_observation_message(settlement=None)`（优先读取 `environment['state_field']`）。
   - `src/robo_vlm/envclient/session_plan.py`：校验并透传 `simgym_id` 与 `simgym_sha256`。
   - `src/robo_vlm/data/pipeline/semantic.py`：将 `frame.get('think')` 传入 `convert_record(..., thinking=...)`。

## 验证与 Review 收据

- **L1 静态检查**：两仓全部新增/修改文件 `py_compile` 通过；`ci/check_standards.py` 对触及模块 0 新增违规。
- **L2 单元测试**：`robo-sim`（`tests/test_simgym.py` + `tests/test_stage_progress.py`）9/9 passed；`robo-vlm`（`tests/test_simgym_remote_rl.py`）2/2 passed。
- **L3 独立只读 Loop Review**：共 3 轮（Round 1 发现 4B/4H/4M/3L，Round 2 发现 1B/1H，Round 3 全部 17 项闭环，`PASS`）。
- **L4 端到端闭环**：基于真实 `runs/world-builder/v2s-live-20261211/lite-01-duck-hand` 场景实跑 `python -m robo_sim.simgym {build,validate,record,serve}`，成功产出 `simgym_sha256=8ca9e5b8...`、4 条确定性录制计划与 8 槽 RL `sessions.jsonl`。
