# 2026-12-14 SpatialRT 三轨基线与近场外观阶段记录

本记录以 `code/robo-sim` 独立分支 `feat/wb-spatial-render` 提交 `abe33253`（`2026-12-14 14:09+08:00`）为截点，汇总三轨实测、授权资源界限与近场外观分项进展。所有改动仍停留在独立分支且未合入 `code/robo-sim` `main`（`aa1f38a4`），支撑顶视图图集、独立 GPU 接触阴影与同源灯光尚未完成整帧 GPU 联合集成，不宣称近场闭环或最终通过。遵循用户先打好大盘、不陷入 `0.01` 微调的指导，本阶段聚焦完整可用工作流、场景覆盖、显著收益与硬伤边界，所有契约与保留集纪律仍以 [研究方案与固定评测协议](../common/wb-spatial-render-protocol.md) 为准（本轮未改协议与冻结清单，未查阅保留集）。

## 1. 已审提交与授权资源界限

以下产物与日志均位于临时诊断目录 `.scratch/wb-spatial-dev/`，仅作开发阶段参考且随时可能被清理，不作正式结项收据。正式收据须在代码合入 `code/robo-sim` `main` 后按协议经本机适配器落盘至 `runs/robo-sim/` 并通过 `verify_run.py`。

| 阶段提交 SHA（`code/robo-sim` `feat/wb-spatial-render`，未合入 `main`） | 交付单元与验证规模 | 独立复审与边界说明 |
|---|---|---|
| 前置基础 `a04a7ff4`、`85530e43`、`87298602`、`fd30d3ae` | 源闭包与预烘焙计划、CUDA 可见性与 SE(3) 投影、原版教师适配器、全分辨率网格与 PBR 提取 | 承接 `33e008e6` 后合入 `G/base` 形成三轨骨架 |
| `4a716e358510dfde2e5307fb8d47c951ba3fdb7d` | 整帧延迟着色与背景合成（CUDA ABI 1.2），50 项 GPU 测试通过 | 三方复核 `sR2` 闭环 |
| `d079d9e35ccb1477783aceeba523fd9cc2c2f2da` | 三轨离线质量指标与核对核心，49 项单测通过 | `mR2` 复审闭环 |
| `397da722b0168f4d6e65ae805164a60358f79fae` | Blender Cycles 预烘焙、P0-S 双变体（`live_support`/`baked_support`）与独立 Track 1 完整参考，111 项测试通过（`build-logs/r2` 118 项合流通过） | `bR2` 审核闭环 |
| `10cb7198b4acf8c19af501f709d2f82d1098c2da` | 同包隔离三轨渲染与性能基准运行器，41 项测试通过 | `benchR2` 复核闭环 |
| `422f60e43e2dbc9ecc4e6135c17a6f88ea6c8d22` | 静态支撑顶视图图集契约、I/O 与 Blender 烘焙器（含掩码防穿透），44 项测试通过 | `surfR` 复审闭环，当前仅 CPU 分析未接入 GPU |
| `abe33253f3f517e88317e78683311db9ab46b1b1` | P0-L 同源场景灯光、AgX u8 LUT 与 CUDA ABI 2.0，57 项 GPU 测试通过 | `lightR` 复审闭环，腕机前景尚存恶化边界 |

- **授权批量与显存硬红线**。首轮开发 GPU 压测仅授权 `B=1/8/32` 且严格限制单卡显存上限 `6144 MiB`。原 `run_20261214_p0_v2` 未经授权跑出的 `B=128/256/512` 旧大批量（66 点）**全部无效并作废**，其中 7 个 `fidelity_01_scene_028` / `teacher_calibrated` 点实测驱动显存达 `6433` 至 `9139 MiB` 超过上限，已在离线勘误 `.scratch/wb-spatial-dev/p0/full/run_20261214_p0_v2/corrected/ERRATA.md`（SHA `c7f3bc61bb50658a`）中全部降级标记为 `failed_vram_limit`。

## 2. 开发集 35 帧真值与 P0 三轨旧基线（ABI 1.2）

依据 `.scratch/wb-spatial-dev/build-logs/r2/real_3scenes_r2_handoff.json`（SHA `2b87760c365c3834`）与离线纠正报告 `.scratch/wb-spatial-dev/p0/full/run_20261214_p0_v2/corrected/REPORT.md`（SHA `e529afde39ea9993`），3 个开发场景共生成 **35 帧独立 Cycles 完整参考真值**（`lite_01_duck_hand` 1 机 7 帧、`fidelity_01_scene_028` 3 机 21 帧、`lite_05_bowl_hand` 1 机 7 帧，静置支撑漂移 `0.0 m` / `<= 0.000925 deg`）。旧 `.scratch/cache-compare-Z7Yfh71q/market/teacher-v1`（`D`）仅作只读历史对照，不计作正式结果。

- **原版教师失败、变体分母与偏心主点门禁**。35 帧真值由原生主点固定 14 帧、偏心主点固定 14 帧与移动腕机 7 帧组成（`35 = 14 + 14 + 7`）。`live_support` 覆盖全量 35 帧，`baked_support` 仅适用固定机位（`28/35`，腕机 `7/7` 为 `NA`）。未改原版 `teacher_raw` 在 2 个偏心主点固定机位（14 帧）与 1 个腕部机位（7 帧）全部 `unsupported_feature`，有效覆盖仅固定 `14/28`、全量 `14/35`。`teacher_calibrated` 经重采样虽覆盖固定 `28/28` 与腕机 `7/7`，但 35 次变体-帧评估（对应 21 个唯一偏心主点帧）对接原生 Cycles 参考时全部触发 fail-closed 拒收（`AlignmentMismatchError`），仅在降标子池 `Native-K=False` 记诊断分。
- **授权档位（`B=1/8/32`，可执行 66/66 达标，另 5 条 `teacher_raw` 为 `unsupported` 共 15 档）旧基线结论**。在 ABI 1.2 旧基线（未合入同源灯与接触阴影）下，原生候选 `B=1/8/32` 延迟为 `0.17–0.44` / `0.57–1.49` / `1.94–5.89 ms`（峰值驱动显存 `<= 771 MiB`），显著优于 `teacher_calibrated`（`1.23–1.61` / `2.75–4.17` / `8.24–12.96 ms`，驱动显存高达 `3947 MiB`），且前景 IoU `0.99997–1.00000`、全图深度误差 `0.0004–0.3586 mm`。P0-S 烘焙支撑（`baked_support`）在固定机位将 `Support` MAE 从 `36.0–42.2` 降至 `3.35–8.55`、全图 MAE 从 `20.1–21.6` 降至 `5.07–9.32`，但旧基线在近场仍有两处硬伤 —— 固定/腕部前景灯光失配（`DynFG` `23.9–25.5`）与桌面对动态体缺少接触阴影（固定烘焙下 `ObjNearSup` `13.6–27.2`）。

## 3. 近场外观三条子线实测与严格边界

- **同源灯光 P0-L（已合入 `G/base` `abe33253`）**。依据 `.scratch/wb-spatial-dev/lighting-logs/r2/p0l_r2_e2e_gpu.log`（SHA `8c293dae0684ad7e`）、`p0l_r2_e2e_gpu_report.json`（SHA `56b561aab43cf66f`）与 `post_rebase_gpu.log`（SHA `8cbbee8888d5be58`），57 项 GPU 测试通过，3 场 9 组 `B=32` 真实异位姿实测 `torch_alloc=234.48 MiB`、`smi_max=596.0 MiB`，P0-L 耗时 `2.28–8.07 ms`（`fidelity_01` `default` 3 机位耗时增幅 `+10.8%` 至 `+16.5%`，分别为 `Ext1` `3.28 -> 3.82 ms`、`Ext2` `4.73 -> 5.24 ms`、`WristCamera` `7.26 -> 8.07 ms`）。固定外视 4 机位 `dyn_fg` 7 帧 MAE 明显收敛（`lite_01` `18.02 -> 7.28`、`lite_05` `33.57 -> 14.47`、`fidelity_01` `Ext1` `24.76 -> 19.47`、`Ext2` `23.32 -> 18.80`），`live_support` 下静态支撑 `sup` 同步大降（`lite_01` `34.5 -> 4.0`、`lite_05` `48.7 -> 3.2`、`fidelity_01` `Ext1` `30.6 -> 15.7`、`Ext2` `42.8 -> 18.9`）。**硬边界** —— `fidelity_01` `WristCamera` 虽将静态支撑 `sup` 从 `25.5` 降至 `16.7`，但 `dyn_fg` 由 `25.51` 恶化至 `44.0`，须在后续联合管线排查腕机近距光照与材质交互。
- **静态支撑顶视图图集（已合入 `G/base` `422f60e4`）**。依据 `.scratch/wb-spatial-dev/surface-logs/r2/l2_verify_6_store_packages_r2.log`（SHA `95bba67a1ea1875b`）与 `l2_post_commit_targeted.log`（SHA `1c397e1418e3a50f`），R2 重跑 6 个开发包全验证通过且 44 项定向测试通过。另据 R1 诊断日志 `.scratch/wb-spatial-dev/surface-logs/l2_real_3scenes_surface.log`（SHA `eb74d170b9b55f6d`，`13:42`，含额外 `f=68` 共 37 帧，非 35 帧协议集），3 场向上表面命中率 `0.99991–1.0`，动态体与静态背景泄漏均为 `0`，离线向上表面 MAE 为 `3.68–15.56`。**硬边界** —— 当前仅完成离线烘焙与 CPU 诊断分析，尚未接入 GPU 实时着色与桌面采样。
- **独立 GPU 接触阴影（位于 `.scratch/wb-spatial-dev/teacher` 在研，未合入 `G/base`）**。依据 `.scratch/wb-spatial-dev/contact-logs/r2/gpu_contact_shadow_r2_report.json`（SHA `ef40fd529075e2f2`）与 `pytest_contact_r2.log`（SHA `a5273a8151113710`），5 项单测通过，CPU/GPU 相关性 `1.0`（`fp16_max_diff=2.441e-4`），`B=1/8/32` 独立核耗时 `0.30–0.35` / `0.83–1.28` / `2.87–4.66 ms`（峰值驱动显存 `575.12 MiB`），在仅 2 帧/场（`f=0,68`）抽测中（非 35 帧全集）固定机位阴影区 MAE 改善 `-2.74` 至 `-7.07`。**硬边界** —— 当前仅验证独立 GPU 阴影核加 CPU 图像合成，未接入整帧 GPU 管线。且在 `fidelity_01` `WristCamera`（使用 `live_mesh` 桌面，未光照底色约 `140` 明显暗于 Cycles 约 `181`），直接叠乘接触阴影使抽测阴影区 MAE 反向恶化 `+5.87` 至 `+6.57`，必须与支撑顶视图图集底色在整帧 GPU 管线中联合接入才能修复。
- **整帧联合现状**。同源灯光 ABI 2.0、顶视图图集与接触阴影三者尚未在整帧 GPU 管线中联合验证，不得将分项收益简单相加或宣称全链路达标。

## 4. 源三轨获取方法与下一步大盘计划

- **开发集源三轨获取方法**。以 3 个开发场景（`runs/world-builder/v2s-live-20261211/{lite-01-duck-hand/scene.usda,fidelity-01-bowl-hand/scenes/scene-028/scene.usda,lite-05-bowl-hand/scene.usda}` 及对应原生 rollout）为只读输入，在 `.scratch/wb-spatial-dev/base`（`feat/wb-spatial-render`）经 Blender `4.5.3` 预烘焙生成 `live_support` / `baked_support` 双变体包与独立 Track 1 完整参考（`32 spp`、`seed=37`、OIDN、`AgX` `Medium High Contrast`、`0 EV`、`wb_isaac_v1`），再由同包隔离基准运行器驱动 Track 2（未改 `xkqin/SpatialRT@3efb6ca` 原始与重采样对照）与 Track 3（原生 CUDA 候选），严格限定 `B=1/8/32` 且显存 `<= 6144 MiB`。正式结项评测须在合入 `code/robo-sim` `main` 后通过 `adapters/local-gpu/adapter.py` 以 `kind="collect"`、`component="robo-sim"` 落盘至 `runs/robo-sim/` 并过 `verify_run.py`。
- **下一步（先打大盘、拒微调）**。
  1. 在整帧 GPU 管线联合接入同源灯光 ABI 2.0、支撑顶视图图集与 GPU 接触阴影，优先解决 `WristCamera` 桌面底色缺失与近距前景恶化两项硬伤，避免在固定机位 `0.01` 级差异上反复微调。
  2. 完成整帧联合版本的 `B=1/8/32` 开发集三轨复测与独立审查，形成合规正式收据并决策合入 `code/robo-sim` `main`。
  3. 合入后再由用户拍板是否解锁盲测保留集执行单次正式盲测与最终收口。

返回 [立项简版](../human/2026-12-13-wb-spatial-render-research.md) 与 [研究方案与固定评测协议](../common/wb-spatial-render-protocol.md)。
