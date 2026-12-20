# 2026-12-07 WorldBuilder 合入 robo-sim 与 Raw Intake 栈分诊闭环

## 背景与目标

按 mentor 要求将 `WorldBuilder` 合并进 `robo-sim`，同时解决两套资产库并列、分层边界不清与 raw 资产吸纳效率低的问题：
- 将 `robo-sim` 本地 `main` 快进到 `93581251`，切出独立分支 `feat/merge-worldbuilder`；
- 把原框架资产库的上游原料吸纳职责收编进 `world_builder/raw_intake/`（只测第一档完整性、完全不管 license，并做纯 CPU 静态栈/类型预分诊）；
- 补齐 `robo-sim` 核心接线（`world/usd_bindings.py`、`video2sim/robosim_provider.py`、`embodiments/wb_package.py`、`operation_handlers/world_builder_ops.py`、`ci/check_standards.py`）；
- 运行“实现 → 测试 → 独立审阅 → 判断是否找茬 → 修复”循环，直至清零 P0/P1。

## 关键改动

1. **静态规范与分层门禁**：新增 [ci/check_standards.py](/data/zhouzihao/zzh_ws/code/robo-sim/ci/check_standards.py) 与 [ci/legacy_debt.json](/data/zhouzihao/zzh_ws/code/robo-sim/ci/legacy_debt.json)，接入 `.gitlab-ci.yml` `lint-compile`。冻结 `robo-sim` 存量超长文件/函数与 26 对存量环（只减不增），对 `src/robo_sim/world_builder/` 实行 L0→L6 严格分层、四工作流隔离、核心包禁 import 工作流与 0 硬编码路径校验。
2. **`WorldBuilder` 核心迁移**：将 L0–L5 纯代码迁入 `src/robo_sim/world_builder/`，全量改写为 `robo_sim.world_builder.*`（零向后兼容垫片），修复 `config.py` 子进程 `PYTHONPATH`（`root_dir.parents[1]`），`sites/default.json` 置为无机器路径的可移植空默认；排除 3.1GB `arms/`。
3. **Raw Intake 第一档 + 栈/类型预分诊**：在 `src/robo_sim/world_builder/raw_intake/` 下实现 `models.py`、`usd_probe.py`（基于 `Sdf.Layer` prim 树遍历，支持 >16MB 二进制 USD、子层相对路径解析、损坏子层隔离、`.usdz` zip 内部引用、`pending_pxr` 三态）、`probes.py`（URDF/XACRO/MJCF/glTF/GLB/OBJ/DAE）、`triage.py`、`store.py`（SQLite WAL + `json_each` SQL 先过滤后 LIMIT + 原子 link/copy + 路径穿越拦截）与 `legacy_import.py`（`ROW_NUMBER()` 保证多来源一致行）。
4. **核心对接与 E2E-1 闭环测试**：
   - `robo_sim.world.usd_bindings.infer_usd_bindings` 下沉进 `world/`；
   - `WorldBuilderAssetReconstructionProvider` 接入 `Real2SimProviderRegistry`（`physical_ready=False`）；
   - `robo_sim.embodiments.wb_package.load_wb_robot_package` 支持真实 `AssetCard` 嵌套锚点与 `object/model.py`；
   - `operation_handlers/world_builder_ops.py` 暴露 `wb.stacks.list` / `wb.intake.{ingest,queue,summary}` / `wb.library.search`（含 `context.home` 路径约束）；
   - 新增 [test_world_builder_raw_intake.py](/data/zhouzihao/zzh_ws/code/robo-sim/tests/test_world_builder_raw_intake.py)、[test_world_builder_e2e.py](/data/zhouzihao/zzh_ws/code/robo-sim/tests/test_world_builder_e2e.py) 及 5 组核心 `tests/world_builder/` 测试，全部纳入 `ci/test-selection.txt`。

## 三轮独立审阅闭环

- **Round 1（Claude Opus 5.5, effort=high）**：发现 3 个 P0（CI 未接门禁、`AssetLibrary.search` 字段名读错、同包多入口 `asset_id` 冲突）与 14 个 P1（`query_queue` 先 LIMIT 后过滤、父目录 `rglob`、路径穿越、单文件丢依赖、>16MB USD 截断、缺 pxr 误隔离、`usdz` 内部引用、机器人/场景误判、MJCF/xacro/glTF 边界、ops 路径约束、`wb_package` 契约对齐、门禁漏洞）。经评估全部为真实缺陷，逐项修复并补单测。
- **Round 2（Claude Opus 5.5, effort=high）**：P0 清零，复现并指出 5 个真实 P1（子层相对引用基准目录、子层损坏未捕获异常、`top_bodies` 重复计数、`wb.intake.ingest` 未约束 `source_path`、`legacy_import` `MIN` 跨行错配）。全部修复并补 5 项回归测试。
- **Round 3（独立干净上下文 Reviewer）**：`ci/check_standards.py` 通过，21/21 测试全部通过，结论 **READY TO MERGE（0 P0 / 0 P1）**，仅余 2 条极细边界 P2（嵌套子目录 `.usdz` 与含空格 `.obj mtllib`），判定无需继续循环，退出并提交。

## 验收命令

```bash
/data/venvs/qwen-vllm/bin/python /data/zhouzihao/zzh_ws/code/robo-sim/ci/check_standards.py
WB_USD_PYTHON=/data/venvs/qwen-vllm/bin/python WB_USD_DEPS_DIR=/data/bhz/robo-sim-work/deps \
  PYTHONPATH=/data/bhz/robo-sim-work/deps:/data/zhouzihao/zzh_ws/code/robo-sim \
  /data/venvs/qwen-vllm/bin/python -m pytest \
  /data/zhouzihao/zzh_ws/code/robo-sim/tests/test_world_builder_raw_intake.py \
  /data/zhouzihao/zzh_ws/code/robo-sim/tests/test_world_builder_e2e.py \
  /data/zhouzihao/zzh_ws/code/robo-sim/tests/world_builder/ -v
```
