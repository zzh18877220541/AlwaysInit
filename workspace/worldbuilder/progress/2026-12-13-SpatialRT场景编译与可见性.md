# 2026-12-13 SpatialRT 场景编译、位姿回放与 GPU 可见性阶段记录

本记录汇总截至 `2026-12-13 13:48 UTC`、`code/robo-sim` 独立分支提交 `33e008e6` 的阶段产出、灯光配置决策与 GPU 原型权衡。记录当时 4 个代码单元仍停留在 `feat/wb-spatial-render` 独立分支且未合入 `code/robo-sim` `main`，原生 GPU 渲染、灯光配方接线与几何导出仍在开发与审查中，本阶段不宣称端到端集成或最终通过。规则与冻结输入以 [研究方案与固定评测协议](../common/wb-spatial-render-protocol.md)（本轮于保留集开启前仅补充灯光范围澄清）和 [分组冻结清单](../common/wb-spatial-render-splits-freeze.md)（未改，未打开保留集内容）为准。

## 1. 已核准提交与阶段证据

以下测试日志与诊断原型均位于临时目录 `.scratch/wb-spatial-dev/`，仅作开发阶段诊断参考且随时可清理，不作正式结项收据。正式收据须待代码合入后按协议落盘至 `runs/robo-sim/` 并经 `verify_run.py` 验真。

| 仓库与分支状态 | 提交 SHA | 交付单元与实测范围 | 核准日志与复审状态 |
|---|---|---|---|
| 根仓 `main`（已合入） | `44bd71dee2beef2d5e1046f09916eb8732db036a` | 立项简版、可复算协议、7 组 50 项冻结入口与 2 项可选佐证、17 条相对链接 | A1 至 A5 独立复核闭环 |
| `code/robo-sim` `feat/wb-spatial-render`（未合入 `main`） | `80b12565370c44987e770766b8f6c33efb738fd0` | 刚体场景包契约 v1 与内容寻址存储（`src/robo_sim/render/spatialrt/`），36 项单测通过 | 独立复审 A/B/C R2 闭环，低级别备注记录字符串型 JSON 数值强制转换边界 |
| `code/robo-sim` `feat/wb-spatial-render`（未合入 `main`） | `d1ecd001015564d144a58163ce27ade6760e6ce3` | USD 编译前端（`src/robo_sim/world_builder/runtime/spatialrt/usd_*.py`），新增 11 项、合流 47 项单测通过 | 独立复审 A/B R3 闭环（A1 至 A8、B1 全关闭） |
| `code/robo-sim` `feat/wb-spatial-render`（未合入 `main`） | `fab894ffdf5ad013f0e7504555f46c0fe1b1f472` | 无头 Blender USD 导入、材质重绑与夹爪空族面子集回归，开发集 3 场 `246/246`（`64+115+67`）几何体全映射，修复材质 40 项，最大顶点误差 `5.82e-8 m`，累计 56 项单测通过 | R3 F1 至 F6 闭环，核准 `.scratch/wb-spatial-dev/import-logs/l2_real_scenes_smoke_commit.json`（SHA `b73fbb02da073104`）与 `l2_pytest_commit.log`（SHA `0df59489dda17095`） |
| `code/robo-sim` `feat/wb-spatial-render`（未合入 `main`） | `33e008e62b84a59355fb58577372bda6207041f8` | 开发集 3 场 `520` 帧（`228+138+154`）位姿回放与双碗独立运动学，合流 66 项测试全通过（含 `test_articulation_fk_mimic_reversed_body_nonzero_and_sign_conventions` 按已落盘 `1e-6` 测试门限通过） | R3 A1 至 A7、S1/S2、B1 闭环，核准 `.scratch/wb-spatial-dev/usd-logs/pytest_replay_rebased.log`（SHA `295cc0e3271f1993`），较早的 `usd-logs/replay_real_audit.json`（SHA `679be7c4f324ba73`）仅作辅助 |

## 2. 核心灯光与背景烘焙决策（`wb_isaac_v1`）

主管目检 9 张灯光诊断原图后，于 `2026-12-13 13:05 UTC` 确认本批真实 WB 场景的通用显式灯光配置 `wb_isaac_v1`。

- **统一缩放与作用范围**。保留 Blender `4.5.3` 导入后的全部 USD 灯光（含附着于机械臂等刚体的动态灯）与 World Background Strength，整体统一同乘 `1/512`，不缩放材质自发光（emission），色彩管理固定为 `AgX`、`Medium High Contrast`、`0 EV`。该设定仅作用于共用离线输入场景、Track 1 Cycles 完整参考与静态背景烘焙（固定视角与移动探针同设定）。未改 Track 2 上游 SpatialRT 动态前景使用写死 `l_sun`/`l_fill` 与 ACES，无法消费同源 USD 灯。Track 3 候选对前景光照与色调映射的任何差异须逐项显式说明。
- **配置边界与配方绑定**。该系数仅作本批 WB 真实场景通用显式配置，不宣称物理单位校准，也不按单个场景定制。调用方可显式指定非 WB 输入原值（`1.0`）或自定义系数，并强制写入配方字段参与缓存包 ID 哈希，严禁对输出图像做随意后处理或反向用参考图调色。
- **参考重画与背景烘焙隔离**。完整离线参考须独立逐帧使用源几何加全部灯光重画。背景烘焙时关闭动态物体与动态附着灯（明确固定不动的支撑体可参与次级光反弹），并单独审计烘焙背景与完整参考的差异。既有 `.scratch/cache-compare-Z7Yfh71q/market/teacher-v1`（旧 `D`）仅属合成超市叠入的早期诊断，不可冒称正式对照。

## 3. GPU 可见性原型评估（非正式代码）

原型位于 `.scratch/wb-spatial-dev/raster-spike`，核准依据为 `results_r2/summary_r2.json`（SHA `58885a6f2747944d`）、`results_r2/spike_r2_report.json`（SHA `23ab82208422c317`）、`logs/run_r2.log`（SHA `dcea15e754426bfe`）及源码 `csrc/raster_kernels.cu`（SHA `436a5a9e69d85193`）、`raster_wrapper.py`（SHA `bd9d90b42962cb6a`）与 `verify_and_bench_r2.py`（SHA `a00d6af921c9f88f`）。该原型不是正式引擎，只测量已给定世界空间顶点 `[B, V, 3]` 下的动态操作区 Z-buffer 加原始三角形 ID 光栅化，不含 GPU 刚体 SE(3) 连杆 FK、着色光照属性与背景合成，不能宣称全帧提速或总显存低于 SpatialRT。

- **正确性与回归**。19 项合成及 F1 至 F8 回归通过。针对旧诊断参考 `D`（`market/teacher-v1`，非 WB 开发集）的 9 个视角（333k 原始网格），前景 IoU 为 `0.99946` 至 `1.00000`（`nb=0`），2000 射线抽检 `mm=0/0`。`B=8` 与 `B=32` 批量由旧 `D` 3 帧资产复用叠加三维相机绕 Z 合成扰动构成，逐样本与 `B=1` 比特级一致，仅作开发诊断，不能称大批量真实独立轨迹。
- **V4 自适应分组与 V5 动态瓦片池大批量折中**。单帧近距腕部（`droid71_B1` 333k）V5 占优（冷 L2 p50 `0.1864 ms` 对 V4 `0.2499 ms`），但批量升至 `B=8` 与 `B=32` 后 V4 全面领先（333k 原始 `fixed/wrist` `B=8` 冷 L2 p50 为 `0.6636`/`0.7946 ms` 对 V5 `0.7363`/`0.8417 ms`，`B=32` 为 `2.3296`/`2.6143 ms` 对 V5 `2.8006`/`3.1406 ms`，100k 复用网格 `wrist B=32` 为 `1.4572 ms` 对 V5 `1.6968 ms`）。
- **512 断崖与 L2 / 回传开销区分**。在 `wrist_hetero_B8` 将 giant 三角形数压过 512 阈值（`s32_m2048` `gnt=536` 对 `s32_m4096` `gnt=312`）未出现断崖退化（V4 冷 L2 p50 `0.8059` 对 `0.7967 ms`）。未插桩热/冷 L2 kernel 差异极小，而冷 L2 同步 wall-clock（含相机准备与 H2D）在 `fixed/wrist B=8` 为 `0.7321`/`0.8689 ms`，计入整帧 D2H 拷贝至主机后升至 `24.5319`/`13.8511 ms`。显存账本显示 333k 原始 `fixed B=32` 独立顶点合计 `581.69 MiB`（共享顶点 `437.30 MiB`），表明正式实现须将刚体 SE(3) FK 融入顶点投影核以消除 `[B, V, 3]` 顶点复制。

## 4. 工作树映射与续接恢复清单（截至 `2026-12-13 13:48 UTC` 状态）

| 工作树相对路径 | 所属仓库与分支 | 记录当时角色与工作树状态 |
|---|---|---|
| `.scratch/wb-spatial-dev/docs` | 根仓 `docs/wb-spatial-research` | 文档与阶段记录，基线与根仓 `main`（`44bd71d`）齐平，含本轮在审文档改动 |
| `.scratch/wb-spatial-dev/base` | `code/robo-sim` `feat/wb-spatial-render` | 主开发集成分支，记录当时干净指向 `33e008e6`（未合入 `code/robo-sim` `main`） |
| `.scratch/wb-spatial-dev/gpu` | `code/robo-sim` `feat/wb-spatial-cuda` | 原生 GPU 渲染器开发分支，记录当时含在研未提交文件（`deploy/spatialrt/`、`native_*.py` 等） |
| `.scratch/wb-spatial-dev/import` | `code/robo-sim` `feat/wb-spatial-import` | Blender 导入与导出单元分支（已合入 `base` 至 `fab894ff`），记录当时含在研未提交提取代码改动 |
| `.scratch/wb-spatial-dev/usd` | `code/robo-sim` `feat/wb-spatial-usd` | USD 前端与回放单元分支（已合入 `base` 至 `33e008e6`），记录当时含在研未提交源码解析文件 |

### 下一执行者恢复清单

1. 动工前先在全部现存工作树核对 `git status` 与分支基线（记录当时根仓 `main` 为 `44bd71d`、`code/robo-sim` `main` 为 `aa1f38a4`、`base` 为 `33e008e6`），严格保护 `gpu`/`import`/`usd` 及主工作树既有未提交与未跟踪文件，严禁打开盲测保留集内容。
2. 在 `.scratch/wb-spatial-dev/base` 使用含 `pxr` 的 Python 解释器（可迁移占位 `<USD_PYTHON>`），配置 `WB_BLENDER_BIN=<BLENDER_4_5_3_BIN>` 与 `WB_SPATIAL_DEV_SCENES_DIR=<DEV_SCENES_DIR>` 后运行全部 7 份测试文件（`tests/test_spatialrt_package.py` 与 `tests/world_builder/test_spatialrt_{usd_frontend,usd_cameras_and_scenes,blender,blender_regressions,replay,replay_real_scenes}.py`）复核 66 项基线单测（缺少上述前置环境时裸跑会跳过 USD/Blender/实景用例），再推进 `wb_isaac_v1` 灯光配方接线、局部几何导出器与 `feat/wb-spatial-cuda` 原生 GPU 渲染器（含 SE(3) 融合 FK）并完成独立复审。
3. 待全部代码单元合入 `code/robo-sim` `main` 后，按 [研究方案与固定评测协议](../common/wb-spatial-render-protocol.md) 通过 `adapters/local-gpu/adapter.py` 以 `kind="collect"`、`component="robo-sim"` 产出正式开发集与盲测集收据至 `runs/robo-sim/`，验收收口由用户决定。

返回 [立项简版](../human/2026-12-13-wb-spatial-render-research.md)。
