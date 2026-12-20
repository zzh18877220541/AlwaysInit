# 百万级统一仿真资产库架构与平滑切换方案（v4 Design — Final）

- **状态**：Final（已通过 Claude Opus 5.5 三轮独立 Loop Review：0 Blocking / 0 High / 0 Suspected）
- **日期**：2026-12-11
- **权威代码仓**：`code/robo-sim`（`src/robo_sim/world_builder/` 及集成面）；旧独立仓 `code/WorldBuilder` 在 Phase 0 冻结归档，其 `sites/*.json` 迁入 `robo-sim` 站点配置，规范与配置以 `robo-sim` 为单一事实来源
- **目标规模**：**1,000,000 活跃资产**（~1.5M revisions，5–20 TB 包体），支持当前 3.4 万存量资产平滑无损切换

---

## 1. 实测基线、硬件边界与百万级瓶颈

基于 2026-12-11 本机实测（[catalog.sqlite](/data/zhouzihao/zzh_ws/runs/world-builder/asset-library/catalog.sqlite)、`df`/`lsblk` 与 200k 合成压测）：

| 维度 | 实测现状（33,689 活跃 / 34,772 rev / 938 已撤销） | 百万级推演与硬瓶颈 |
| --- | --- | --- |
| 磁盘容量 | `/data` 为 LVM 线性拼接机械盘（sda 1.8T + sdb 16.4T，ROTA=1），总 19T、已用 15T（86%），**仅剩 2.5 TB**；另有 `nvme0n1` 剩 148 GB、`nvme1n1` 3.7 TB（待挂载/分配） | **5–20 TB 包体超出 `/data` 现余量**；当前余量仅够约 10–25 万资产，扩至百万前必须落地 CAS 去重 + 存储扩容 |
| `catalog.sqlite` | **783 MB**（`card_json` 3.18 KB/条 + 4 路 1024-d fp32 向量共 16 KB/条）；SQLite `3.31.1`（FTS5=1, RTREE=1，**无 trigram**） | 线性膨胀至 **23+ GB**；单表混存 BLOB 导致 Page Cache 失效 |
| `identities.json` | **5 MB** 单文件，全局锁下整文件序列化 | 膨胀至 **150–300 MB**，写吞吐崩塌 |
| `packages/` 目录 | `packages/object/` 单目录平铺 **34,438** 子目录；4 个包目录被 8 个 revision 共用（覆写 `card.json`） | 单目录 100 万子目录导致文件系统与备份瘫痪 |
| 检索 (`search.py`) | 全表拉取 + 逐行 `json.loads` + 全量点积（33.7k 仅 SQL 读 0.28s；fp16 matmul 47.2 ms → 1M 约 1.5s 热缓存 / 13s+ 冷 HDD） | 百万级冷/热均超时且内存爆炸；具身类仅占 **0.045%**，先 Top-K 再过滤必然召回塌陷 |
| 近重 (`near_dup.py`) | 上三角 $O(N^2)$ 稠密矩阵乘（$5\times10^8$ 次点积） | 百万级 $5\times10^{11}$ 次点积（1000× 膨胀），不可算 |
| 分类与转域 | 3 域 + **11,021 种**自由 `category`；`domain` 写入 `model.py` 参与 `tree_sha256`；无转域通道 | `object` 混入大量机器人/外设/地板，且转域与历史审计链冲突 |

---

## 2. 非功能性硬约束（Must-Satisfy）

1. **与 `robo-sim` 零冲突**：绝不改动 `robo_sim.assets.library.AssetLibrary`（`<home>/assets/library/index.db`、A0–A3、`asset_library_ops`、`native_asset_ops`、Harbor、`importers`）；严格遵守 [ci/check_standards.py](/data/zhouzihao/zzh_ws/code/robo-sim/ci/check_standards.py)（L0→L6 单向分层、L5 工作流隔离、核心包禁导工作流、单文件 ≤ 400 行、单函数 ≤ 80 行、零硬编码路径、零环）。
2. **零代码兼容垫片 + 平滑数据切换**：运行时代码不保留 v3/v4 双读逻辑或 `"asset"`/`"material"` 遗留别名；通过 `meta.catalog_version = 4` 快速失败门禁 + **Phase 0 防打回补丁** + **幂等可追平迁移工具 `wb library migrate`** + Blue/Green 原子切换实现无损演进。
3. **只读挂载与零守护进程可移植性**：读路径零写盘、零创建锁文件、零强制外部常驻服务；**严禁对活跃写库使用 `immutable=1`**，跨主机/只读挂载读者仅打开写者发布的不可变代际快照。
4. **最小基础依赖**：不向 `robo-sim` 基础 `dependencies` 引入重型 C++ 依赖；`usearch` 仅作为可选 extra `[project.optional-dependencies] library = ["usearch>=2.16,<3"]`，卡片压缩使用 Python 标准库 `zlib`（零额外依赖）。
5. **容量与带宽现实约束**：
   - 新增 **85% 磁盘水位硬熔断**（触线拒绝新入库并告警）；
   - 将 **CAS 内容寻址硬链接去重（`blobs/sha256`）提前至 Phase 2**；
   - 吞吐目标按真实 `/data` 顺序写带宽（150–250 MB/s）建模：单机持续入库目标 **5–25 admissions/s**（18,000–90,000/h，均包 10–50 MB），元数据提交层通过 NVMe 放置 + 锁外后台 checkpoint + Group Commit 消除 WAL 停顿。
6. **唯一真相源与不可变审计链**：
   - **`domain` 与 `asset_role` 彻底移出 `object/model.py`（包字节树）**，唯一真相源为 `catalog.sqlite` + per-revision `card`；
   - 历史 revision 的 `object/`、`card`、`verdict` 永不覆写；撤销状态存数据库，包目录 100% 不可变。
7. **许可证与血缘合规（对齐 `robo-sim` `AGENTS.md` §5）**：入库不因 license 阻断，但 `revisions` 全量持久化 `source_dataset_id`、`source_uri`、`license_spdx`、`license_status`（复用 `robo_sim/assets/licenses.py` 词表），支持按来源批量撤回与按许可证过滤导出。
8. **多编码器演进与重任务隔离**：`meta.active_encoder[modality]` 控制生效编码器（新编码器覆盖率 ≥ 99.9% 才原子切换）；`compact` / `near-dup` / `migrate` 等重任务一律在独立子进程中运行（带 `nice`、超时、RSS 上限与 `--resume`）。

---

## 3. 逻辑分类体系与工作流对齐（L0 `conventions/taxonomy.py`）

### 3.1 唯一真相源与三层受控分类

将分类定义下沉至 **`conventions/taxonomy.py`（L0）**，供 L1.5 `raw_intake`、L2 `assetpkg`、L4 `asset_library`、L5 工作流共享：

| 层级 | 字段名 | 性质 | 取值与职责 |
| --- | --- | --- | --- |
| **L1 顶层域** | `domain` | 硬枚举（3 个） | `object`（通用可交互物体）、`embodiment`（机器人本体/末端/传感器/工装）、`environment`（地形/地面/墙体/静态建筑/光照环境） |
| **L2 受控角色** | `asset_role` | 受控枚举（首版 ~15 个，避开与 `anchor_roles` 重名） | 决定锚点门禁与下游筛选；每个 `domain` 有明确合法子集 |
| **L3 语义细类** | `category` / `tags` / `family_id` | 开放词表 + 型号聚簇 | 用于检索与展示，不承担门禁；`family_id`（如 `realsense/d435`、`robotiq/2f-85`）聚合多源同型号资产 |

- **从 `object/model.py` 移除 `domain`**：v4 `assetpkg/contract.py` **显式忽略 `ASSET` 中的历史 `"domain"` 键、不校验其取值**，并删除 `admission.py:set_asset_domain()`。新建包与所有工作流均不写 `ASSET["domain"]`（由 `ci/check_standards.py` 或单测静态断言禁止）；历史 v3 不可变包树中残留的 `"robot"`/`"attachment"`/`"asset"` 字面量不修改（保持历史 `package_sha256` 100% 不变且不会被新契约拒收），运行时一律以 `catalog.sqlite` + revision `card` 为唯一真相源。
- **正交物理形态 `kind`**：保留 `rigid`、`articulated`、`deformable`，并按 `robo-sim` §6 显式声明 `fluid`、`granular`、`cable` 为 `blocked`（禁止以刚体替代冒充）。
- **复合多体资产（如 ALOHA 整站）**：不拍扁成巨型单包，通过可选 `composite_refs: [{uuid, revision, mount_anchor}]` 引用已入库子资产。

### 3.2 首版 `asset_role` 词表与分角色锚点门禁

工作流 `robot_fidelity` 一次性更名为 **`embodiment_fidelity`**（`object_convert` → `object` / `environment`；`embodiment_fidelity` → `embodiment`）。

锚点命名**复用现有标准角色**（`base_mount`、`chassis_base`、`flange`、`left_flange`、`right_flange`、`camera_mount`、`tcp`、`left_tcp`、`right_tcp`、`grasp_site`、`rim_center`），仅在 `conventions/anchors.py` 增量补充 `camera_optical`、`suction_tcp`、`tool_mount`、`floor_contact`（不再造 `mount_base` / `robot_flange_mount` 制造歧义）：

| `domain` | `asset_role` | 准入必选锚点 (`REQUIRED_ANCHORS`) | 额外卡片必填字段 / 说明 |
| --- | --- | --- | --- |
| `embodiment` | `body_arm` | `base_mount`, `flange` | `hardware_revision` |
| `embodiment` | `body_bimanual` | `base_mount`, `left_flange`, `right_flange` | `hardware_revision` |
| `embodiment` | `body_humanoid` | `chassis_base` | `hardware_revision`（可选 `left_flange`/`right_flange`） |
| `embodiment` | `body_mobile_legged` | `chassis_base` | `hardware_revision`（轮式/四足/移动底盘/特种移动体） |
| `embodiment` | `end_effector` | `flange` + (`tcp` 或 `suction_tcp`) | 平行夹爪/吸盘/工具末端 |
| `embodiment` | `dexterous_hand` | `flange`（多指可选各指尖 `finger_tip_*`） | **必填 `handedness` (`left`/`right`/`ambidextrous`)** + `hardware_revision` |
| `embodiment` | `handheld_capture` | `base_mount`, `tcp` | UMI 等手持采集设备（`robo-sim` §5 核心项） |
| `embodiment` | `sensor_camera` | (`base_mount` 或 `flange`), `camera_optical` | RGB/RGB-D/双目/鱼眼相机及腕部环灯相机 |
| `embodiment` | `mount_fixture` | `base_mount` 或 `floor_contact` 或 `flange` | 底座/立柱/龙门架/快换盘/力矩转接/标定板（转接类另配 `tool_mount`） |
| `embodiment` | `unverified_embodiment` | `()`（**仅允许 `verified_static`**） | **迁移/初收过渡态**：不满足正式锚点时先落此角色，待 `embodiment_fidelity` 补齐锚点后再升格转正，绝不写入违反不变量的正式角色 |
| `object` | `container` / `tool` / `support_surface` / `articulated_furniture` / `manipulable_prop` | `()`（可选 `grasp_site`/`rim_center`） | `support_surface` 覆盖桌/架/台面高频支撑面 |
| `environment` | `ground_terrain` / `architectural_surface` / `lighting_env` | `()` | 地面/墙体/建筑结构/HDRI 灯光环境 |

> **同步修复 `embodiments/wb_package.py` 与 `test_world_builder_e2e.py`**：`wb_package.py:67-69` 改为校验 `card["domain"] == "embodiment"` 并透出 `asset_role` / `handedness` / `hardware_revision`；`test_world_builder_e2e.py:170,180` 改用真实入库生成的 card 替换伪造 `"kind": "robot"`。

---

## 4. 物理存储布局与硬件放置 Hook

### 4.1 Core 配置 Hook（零硬编码路径，站点 Profile 决定放置）

`WorldBuilderConfig` 新增两个可选路径 Hook（默认均回退到 `library_root`，保证单目录可移植）：
- `catalog_root`：存放 `catalog.sqlite`、只读代际快照 `snapshots/`（3090 站点 Profile 指向 NVMe，1M 约 5–8 GB）；
- `vectors_root`：存放 `vectors/` 分代 mmap 矩阵与可选 ANN 索引（3090 站点 Profile 指向 NVMe，4 路 1M 约 10–18 GB）；
- `library_root`：存放大容量 `packages/` 与 `blobs/`（放 `/data` 或大容量共享存储）。

### 4.2 不可变目录布局

```text
<library_root>/
 ├─ .library.lock                         # 仅单机写路径使用；读路径绝不触碰
 ├─ .staging/<hostname>-<boot_id>-<pid>-<rand>/   # 必须与 packages/ 同文件系统，含 lease.json 心跳
 ├─ blobs/sha256/<h[0:2]>/<h[2:4]>/<sha256>       # [Phase 2 启用] 只读 CAS 去重池（包内硬链接引用）
 └─ packages/by-uuid/<u[0:2]>/<u[2:4]>/<uuid>/<pkg_sha12>/
     ├─ object/                           # 不可变 asset/v1 包树（同 pkg_sha12 多 revision 共享）
     └─ revisions/<safe_rev>/             # 按 revision 严格隔离，历史永不覆写
         ├─ card.json                     # 该 revision 不可变完整 AssetCard（单包移植用）
         ├─ verdict.json                  # 该 revision 绑定 verdict/v1
         └─ previews/*.png

<catalog_root>/                           # 默认 == <library_root>，3090 Profile 放 NVMe
 ├─ catalog.sqlite                        # 活跃写库（仅同机 RW 盘读/写使用）
 └─ snapshots/
     ├─ CURRENT -> gen-00042              # 原子 symlink 指针（仅切换不可变快照）
     └─ gen-00042/catalog.sqlite          # 由写者定期 VACUUM INTO 生成的不可变快照（RO/NFS 读者专用）

<vectors_root>/                           # 默认 == <library_root>，3090 Profile 放 NVMe
 └─ <encoder_id>/<modality>/
     ├─ CURRENT -> gen-00018              # 原子 symlink 指针（发布前强制目录+文件 fsync）
     ├─ gen-00018/
     │   ├─ manifest.json                 # {gen, encoder_id, modality, dim, count, base_max_rev_id, magic, bytes, sha256}
     │   ├─ base.f16                      # 连续 float16 mmap 矩阵（1M×1024 = 2.0 GB）
     │   ├─ row_ids.u64                   # 严格升序 rev_id（8 MB，供 np.searchsorted O(log N) 定位）
     │   └─ [hnsw.usearch]                # 可选 ANN 索引（仅安装 robo-sim[library] 时生成）
     └─ delta/
         └─ seg-<gen>-<seq>.vdelta        # 单文件固定帧长 [rev_id(u64) + vec_f16(2*dim)] mmap 追加段（彻底移出 SQLite）
```

**关键收益**：
- 百万资产分布在 65,536 个桶中，**每桶 ~15 个子目录**；
- `packages/by-uuid/...` 与 `domain` 完全解耦，且按 `revisions/<safe_rev>/` 隔离，**零历史覆写、零转域文件搬迁**；
- 取消快照内 `tombstones.bin`，撤销/过期过滤统一在查询时与 SQLite `current` 表 JOIN，快照 100% 不可变；
- 撤销状态存 SQLite `revocations` 表，不再往包目录写 `revoked.json`。

---

## 5. 数据模型、索引与检索引擎（`catalog_version = 4`）

### 5.1 瘦身且完备的 `catalog.sqlite` Schema

1. **`meta` 表**：`catalog_version = '4'`、`active_encoder_text`、`active_encoder_image`、`active_encoder_visual`、`last_snapshot_gen`。
2. **`identities` 表（由 L0 `conventions/identities_db.py` 拥有，彻底取代全局 `identities.json`）**：
   `(kind TEXT, key TEXT, uuid TEXT UNIQUE NOT NULL, name TEXT, aliases_json TEXT, description TEXT, updated_at TEXT, PRIMARY KEY (kind, key))`
3. **`revisions` 表**：
   - `rev_id INTEGER PRIMARY KEY AUTOINCREMENT`（防删除后 rowid 复用导致向量 `row_ids.u64` 错指）；
   - 标识：`uuid TEXT`, `revision TEXT`, `epoch_seq INTEGER NOT NULL DEFAULT 1`（每次经 `reclassify_domain` 切换 domain 递增 1）, `UNIQUE(uuid, revision)`；
   - 分类：`domain TEXT`, `asset_role TEXT`, `kind TEXT`, `family_id TEXT`, `category TEXT`, `name TEXT`, `norm_model_key TEXT`（去分隔符小写型号键，供精确/前缀匹配）；
   - 质量与契约：`grade TEXT`, `grade_rank INTEGER`, `primary_stack TEXT`, `semantic_status TEXT`, `admission_contract TEXT`（原 `provenance` 常量改名）, `compiler TEXT`；
   - 血缘与合规：`source_dataset_id TEXT`, `source_uri TEXT`, `license_spdx TEXT`, `license_status TEXT`；
   - 几何与物理热列：`size_x/y/z REAL`, `min_x..max_z REAL`, `params_json TEXT`（绝大多数为 `NULL`，使 `match_size()` 零磁盘读！）, `mass_kg REAL`, `dof_count INTEGER`, `anchor_mask INTEGER`（固定只追加 64 位标准锚点位图）, `extra_anchors_json TEXT`（极少数非标准锚点兜底）, `preview_count INTEGER`；
   - 指针与审计：`package_dir TEXT`, `package_sha256 BLOB(32)`, `verdict_sha256 BLOB(32)`（**明确口径：原始送审 verdict 文件字节的 SHA-256**，与存储时写入 `pre_normalization_sha256` 区分）, `reclassified_from_json TEXT`, `admitted_at TEXT`；
   - 索引：`(domain, asset_role, kind, grade_rank)`、`(family_id)`、`(norm_model_key)`、`(source_dataset_id)`、`(license_status)`。
4. **`revision_cards` 表（解决 `card.json` 读放大与 per-revision 审计）**：
   `(rev_id INTEGER PRIMARY KEY, card_zlib BLOB NOT NULL)`——标准库 `zlib` 压缩完整 `AssetCard`（~1.0 KB/条，1M 约 1.0 GB）；`get()`、`list_assets()`、`reembed`、`near_dup` 均零 HDD 小文件读！
5. **`revision_stack_grades` 表（解决 `target_stack` 无索引扫描）**：
   `(rev_id INTEGER, stack TEXT, grade_rank INTEGER, PRIMARY KEY (stack, grade_rank, rev_id)) WITHOUT ROWID`。
6. **`current` 表**：`(uuid TEXT PRIMARY KEY, rev_id INTEGER NOT NULL UNIQUE) WITHOUT ROWID`（去掉冗余 `revision` 列）。
7. **`revocations` 表**：`(uuid TEXT, rev_id INTEGER, reason TEXT, operator TEXT, batch_id TEXT, revoked_at TEXT, PRIMARY KEY (uuid, rev_id))`。
8. **`dedup_index` 表**：`(uuid TEXT PRIMARY KEY, rev_id INTEGER, source_sha256 BLOB(32), resources_sha256 BLOB(32), is_self_contained INTEGER) WITHOUT ROWID` + 双哈希索引。
9. **`vector_presence` 表（支撑 `reembed --only-stale` 与编码器切换覆盖率统计）**：
   `(rev_id INTEGER, encoder_id TEXT, modality TEXT, PRIMARY KEY (encoder_id, modality, rev_id)) WITHOUT ROWID`。
10. **`size_rtree` 虚表（SQLite RTREE）**：`rtree(rev_id, min_x, max_x, min_y, max_y, min_z, max_z)`，保证 `base_size ∈ [min, max]`；查询时使用精确超集公式：当 `tol < 1` 时 **`max_i >= t_i * (1 - tol) AND min_i <= t_i / (1 - tol)`**（当 `tol >= 1` 时仅 `max_i >= 0`），100% 覆盖 `match_size()` 的 `exact_default` 与 `param_override` 双路径，零漏召。
11. **`assets_fts` 虚表（SQLite FTS5，external-content + `detail=column`）**：索引 `name`、`aliases`、`family_id`、`norm_model_key`、`category`、`tags`、`description`（含中文二元切词辅助列）；写入用 `DELETE + INSERT`（兼容 SQLite 3.31.1），FTS5 `automerge` 移至锁外维护任务避免提交抖动。

**100 万资产诚实容量账（1.5M rev / 1M current）**：`revisions` + 索引 ~1.5 GB + `revision_cards` (zlib) ~1.5 GB + `assets_fts` ~1.5 GB + `size_rtree`/`dedup`/`identities`/`stack_grades`/`vector_presence` ~1.0 GB = **合计 ~4.5–5.5 GB**（对比旧架构 23+ GB 缩小 ~4.5×，且 NVMe 可轻松承载）。

### 5.2 语义保真的混合检索引擎（按候选规模自适应路由）

彻底修复“高选择性召回塌陷”与“默认改变检索语义”：

1. **Step 1：全量 SQL 硬过滤与基数估算**
   - 用 SQL 组合过滤 `current` JOIN `revisions`（`domain`、`asset_role`、`kind`、`family_id`、`grade_rank >= min_rank`、`revision_stack_grades`、`anchor_mask` + `extra_anchors_json`、`license_status`、`size_rtree` 超集框）。
   - **纯过滤模式（无 `query_text` 且无 `query_image`）**：直接按 SQL 过滤 + `params_json` 内存 `match_size()` + `grade_rank` 排序返回 `top_k`，完全对齐 v3 行为。
2. **Step 2：后端无关的候选规模路由（`N_exact = 50,000`）**
   - 执行 `SELECT COUNT(*) FROM (SELECT 1 ... LIMIT 50001)`：
   - **路径 A（`C <= 50,000`，覆盖所有高选择性查询如 `embodiment/sensor_camera`、`size_rtree` 窄区间）**：
     - 直接拉出全部 `C` 个 `rev_id`，用 `np.searchsorted(row_ids, rev_ids)`（**必须做相等校验 `idx < len(row_ids) and row_ids[idx] == rev_id`**）定位 `base.f16` + 扫描 `delta/*.vdelta`，做**100% 精确融合打分 + 内存 `match_size()`**（不截断、不走 ANN，零召回塌陷！）。
   - **路径 B（`C > 50,000`，如无过滤全库 1M 语义搜）**：
     - **默认安全模式 (`search_mode="exact"`)**：同时扫描 **`base.f16`（按 8,192 行分块，峰值 ~32 MiB，融合 `fp16→fp32` 与点积）与全部 `delta/*.vdelta`**，并对 `row_ids` 应用 SQL 生成的 **`current` + 硬过滤有效 `rev_id` 掩码**（不漏新入库资产，也不混入被替代/撤销的旧 revision，语义 100% 等价 v3）；
     - **显式加速模式 (`search_mode="ann"`，需安装 `robo-sim[library]` 且通过黄金 query Top-10 重合度 ≥ 0.95 验收)**：多路并发召回（文本/图像/跨模态 ANN + `delta/*.vdelta` 精确扫描 + FTS5 + `norm_model_key` 精确/前缀匹配），按选择率自适应扩大召回 `k' = min(4000, ceil(200 / max(selectivity, 0.05)))`，所有召回结果强制与 SQLite `current` + 硬过滤条件 JOIN；若二阶段 `match_size()` 后不足 `top_k`，自动加倍 `k'` 重试一次。
3. **Step 3：水合与返回**
   - 仅对最终 `top_k` 从 `revision_cards` 批量解压 `card_zlib`（0 次 HDD `card.json` 随机读！），返回结构与现有 `AssetLibrary.search()` 兼容（新增 `asset_role`、`family_id`、`license_status`）。
   - 同时为 `list_assets()` 增加 `limit` 保护与分页迭代器 `iter_assets(batch_size=1000)`，防止百万级 OOM。

**端到端延迟预算（1M 资产，不含远程 embedding HTTP 50–200 ms）**：
- **NVMe 放置（3090 站点 Profile，热缓存）**：路径 A（`C <= 50k`）**15–45 ms**；路径 B (`ann`) **20–50 ms**；路径 B (`exact`) **~1.2–2.0 s**；
- **NVMe 冷启动**：首次经 `wb library warmup` 顺序预热（22 GB ÷ 2 GB/s ≈ 11 s）后即达热缓存水平；未预热单次冷查 ~100–400 ms；
- **纯 HDD 放置（未配 NVMe Hook，诚实标明）**：热缓存同上；冷启动首次全扫 ~13–20 s，不承诺毫秒级冷启动。

### 5.3 增量近重检测（`near_dup.py`）

- 基于 `vectors/dinov3-vitl16-fg@1024/visual` 的 **ANN Top-16 ∪ `delta/*.vdelta` 精确扫描**，彻底覆盖同批次刚入库的近重资产；
- 旋转不变尺寸比例与 `source_dataset_id`（`cross_source_only`）直接读 SQLite `revisions` 热列，**0 次 `card.json` 读盘**；总复杂度 $O(N \log N)$，运行在独立子进程中。

---

## 6. 高并发写入、崩溃恢复、只读快照与生命周期治理

### 6.1 单机与多机安全写入

1. **锁外并发阶段**：`verdict/v1` 校验、包契约与 `(domain, asset_role)` 锚点检查、FLU 归一化、编译冒烟、`resources_sha256`、Embedding 计算、**跨文件系统复制到同盘 `.staging/<hostname>-<boot_id>-<pid>-<rand>/`（绝不在持锁状态下跨盘 copy）**。
2. **持锁短临界区 + 提交后追加 Delta + 后台 Checkpoint**：
   - `os.rename()` 原子落位到 `packages/by-uuid/.../<pkg_sha12>/object`（若同 `pkg_sha12` 目录已存在，仅校验 `object/` 摘要一致，直接写入新 `revisions/<safe_rev>/` 子目录，不报 `ENOTEMPTY` 也不覆盖旧 revision）；
   - SQLite 单事务 `BEGIN IMMEDIATE` 原子提交元数据（`identities` + `revisions` + `current` + `revision_cards` + `revision_stack_grades` + `dedup_index` + `size_rtree` + `assets_fts`），此时暂不写 `vector_presence`；
   - **在 SQLite `COMMIT` 成功后，再追加写入单文件固定帧长 `delta/seg-*.vdelta`**（每帧固定 `8 + 2*dim` 字节：`rev_id(u64) || vec_f16`；读方按 `file_size // frame_bytes` 向下取整安全忽略不完整尾帧，**写方重启追加前必须先 `ftruncate` 至最后完整帧边界防帧错位**，彻底消灭事务/SAVEPOINT 回滚导致的 `rev_id` 复用污染与双文件撕裂！），落盘后异步/轻量补写 `vector_presence`；若在 `COMMIT` 后、delta 落盘前崩溃，由 `doctor` / `reembed --only-stale` 自动发现 `vector_presence` 缺口并补写，绝不产生错指向量；
   - **设置 `PRAGMA wal_autocheckpoint = 0` 与 `PRAGMA journal_size_limit = 536870912`（512 MB）**，由后台维护线程在锁外定期执行 `PASSIVE/RESTART` checkpoint 并监控 `-wal` 大小，彻底消灭持锁期间的秒级 HDD checkpoint 停顿；
   - 单机即支持微批 Group Commit；多机共享存储场景启用可选 **`wb library serve-writer`**（FastAPI + Uvicorn）：写者服务重新核验 `subject` 摘要（保持“只信 verdict”原则），并在 Group Commit 中对每条使用独立 **`SAVEPOINT`**，单条拒绝绝不连坐整批（仅对已提交成功的 `rev_id` 追加 `.vdelta`）。
3. **多机 `.staging/` 安全清理**：目录名含 `hostname` + `boot_id` + `pid` + `lease.json` 心跳；仅属主主机可按 PID 判定回收，其他主机一律仅在租约超时（默认 6h）且持锁后回收。

### 6.2 只读挂载快照与向量分代发布

- **SQLite 只读快照发布与跨组件代际绑定**：写者/维护进程按需（默认每 30–60 分钟或每 5,000 次提交）在锁外用 `VACUUM INTO 'snapshots/.tmp-gen-<M>/catalog.sqlite'` 生成紧凑无 WAL 快照，并在该快照的 `meta` 表中**写入当时各路向量快照的精确代号 `pinned_vector_gens` 与 `snapshot_max_rev_id`**，fsync 后原子切换 `snapshots/CURRENT`。跨主机 NFS/RO 挂载的训练 worker、Harbor 容器**只打开 `snapshots/CURRENT/catalog.sqlite`（此时 `immutable=1` 100% 安全），并严格按 `pinned_vector_gens` 打开对应代的向量目录**（而非漂移的全局 `vectors/CURRENT`），确保跨组件代际一致；同机 RW 盘读者直连主库 `mode=ro`（永不用 `immutable=1`）。
- **向量 `compact` 增量分代发布**：
  - 独立子进程执行（`nice` + RSS 上限 + 按流串行），加载上一代 `hnsw.usearch` 后**增量 `add()`/`remove()`**（避免每次全量重建占满 32 核）；
  - 输出到 `gen-<N>/`，**强制 fsync 所有文件与目录（不受 `WB_ATOMIC_FSYNC=0` 豁免）**，原子切换 `CURRENT`；
  - 读方打开索引前校验 `manifest.json` 魔数与文件字节大小，防截断 `SIGBUS`；
  - **分离快照与向量的保留策略（防 NVMe 爆盘）**：
    - `snapshots/gen-*`（1M 约 5 GB/代）：**仅保留最近 `K = 3` 代（~15 GB）+ 被活跃读者租约钉住的代**；
    - `vectors/*/gen-*` 与已合并的旧 `delta` 段（仅限定 `rev_id <= base_max_rev_id`）：保留被任一存活 `snapshots/gen-*` 的 `pinned_vector_gens` 引用的代 + 最近 `K = 2` 代（或最长 24h 宽限期），其余由 `wb library gc` 精确回收，杜绝长驻训练 worker `ESTALE`/`SIGBUS`。

### 6.3 百万级运维生命周期工具

- **`wb library doctor`（一致性巡检）**：抽检或全量核对 `revisions` ↔ `current` ↔ `revision_cards` ↔ `packages/by-uuid` ↔ `vectors.row_ids` ↔ `blobs/sha256` 完整性，报告孤儿目录、悬挂引用、`-wal` 体积、编码器覆盖率与磁盘水位。
- **`wb library gc --grace-days 7`**：持锁回收无 catalog 引用且超宽限期的孤儿 `.staging/`、孤儿包目录与无引用 `blobs/sha256`（按 catalog 引用表反查，不依赖文件系统 link count）；同时按 §6.2 的 `K = 3` + 租约策略回收过期 `snapshots/gen-*`、按快照 `pinned_vector_gens` 引用集回收过期 `vectors/*/gen-*`。
- **`wb library revoke --where source_dataset_id=... --reason ...`**：单事务批量撤回（写 `revocations` + 删 `current`/`size_rtree`/`assets_fts` 对应行），支持合规下线。
- **备份与灾备**：每日利用 `snapshots/CURRENT/catalog.sqlite` 做增量异地归档 + 周期性 `blobs/sha256` 校验和 scrub 防静默位腐。

---

## 7. 独立转域通道（Reclassify）与 Tier 0 三层分诊

### 7.1 一等公民转域通道：`AssetLibrary.reclassify_domain()`

- **等级单调性新契约（写入 `conventions/grades.py`）**：
  - **同一 `(uuid, epoch_seq)` 纪元内严格单调不降级**；
  - **跨 `domain` 纪元切换**只允许经由 `reclassify_domain()` 触发，每次触发 `epoch_seq += 1`（包括 A→B→A 回转亦开启新纪元）；新纪元等级按目标域门禁重新推导（无新目标域高级 verdict 时由静态+锚点门推导为 `verified_static`），旧纪元历史 revision 及其 grade 保持不可变并可按 `(uuid, revision)` 精确查回；
  - 普通 `admit()` 的防误写检查改为比对该 UUID **最新一条 revision（`ORDER BY rev_id DESC LIMIT 1`，含已撤销 revision）的 `domain`**，既堵住“撤销删 `current` 后直接跨 domain 绕过转域通道”的旁路，也保证转域后可正常由 `embodiment_fidelity` 继续提交并升格至 `verified_physics` / `verified_real_physics`。
- **两种转域子路径（均严格签发独立 `verdict/v1`，100% 维护“只信 verdict”铁律）**：
  1. **纯元数据转域**（目标 `(domain, asset_role)` 锚点已满足，如 `object → environment` 或 `object → embodiment(unverified_embodiment)`）：复用原 `pkg_sha12/object/`（零拷贝），生成新 `revision = reclass-<ts>-<hash8>` 与 `epoch_seq + 1`，由 `reclassify_domain()` 对原 `object/` 重跑目标域静态门 + 锚点门并签发**全新 `verdict/v1`**（`subject` 绑定同一 `tree_sha256`、`issuer.run_id == 新 revision`、`grade` 由新 gates 实测推导、`verdict_sha256` 取该新 verdict 文件字节哈希；旧 verdict 仅通过 `reclassified_from_json` 溯源引用），写 `revisions/<safe_rev>/{card.json,verdict.json}` 并原子更新 `current`、`revisions`、`revision_cards`、`assets_fts`。
  2. **带包补丁转域**（如补齐 `camera_optical`/`flange`/`tcp` 升格为正式 `embodiment` 角色）：经 `package_patch_dir` 硬链接 `resources/*` 生成新 `pkg_sha12/object/`，跑目标域静态+锚点门生成新 `verdict/v1` 与 `epoch_seq + 1`，正常提交为新 revision。

### 7.2 Tier 0 三层分诊统一（收口 `raw_intake/triage.py` 与 `object_convert/oversized_routing.py`）

将当前分散在 `raw_intake/triage.py`（L1.5）与 `object_convert/oversized_routing.py`（L5）的双份路径规则**统一收口至 L1.5 `raw_intake/triage.py` + 配置化规则表**：
1. **L0 路径与来源先验（纯 CPU）**：匹配完整相对路径 + 来源仓库，补齐 `botrail-catalog`、`realsense`、`orbbec`、`livox`、`velodyne`、`schunk`、`zimmer`、`smc`、`piab`、`schmalz`、`bench2dex` 等高置信具身来源与 `ground_plane`/`floor_tile`/`terrain` 环境特征。
2. **L1 复合结构特征（纯 CPU，防误判）**：
   - `ArticulationRoot`/`DriveAPI`/`mimic` **必须同时命中来源先验或具身关键词（或 `movable >= 5` + 驱动）** 才判 `embodiment`，避免把 PartNet 柜子/门/剪刀误判为本体；**上线前必须用现有 3.4 万存量跑混淆矩阵回测（假阳性率 < 1%）**；
   - `movable == 1` 且命中夹爪关键词 → `embodiment(end_effector)`；
   - **修复 `triage.py:97`**：USD 含 `Camera` prim 但无多顶层物体且无环境灯光/物理场景时，判 `embodiment(sensor_camera)` 而非 `scene_raw`。
3. **L2 Tier 1 VLM 语义标注兜底**：在既有视觉标注中附带输出 `domain_suggestion` + `role_suggestion`，冲突项写入 `reclassify_queue.jsonl` 走转域通道。

---

## 8. 与 `robo-sim` 全量集成面零冲突清单

| 模块 / 文件 | 冲突点 / 现状 | v4 精确改法（零垫片、一次性改齐） |
| --- | --- | --- |
| `robo_sim.assets.*` (`index.db`, A0–A3, `asset_library_ops`, `native_asset_ops`, Harbor) | 独立命名空间与目录 | **零改动、零冲突** |
| `conventions/taxonomy.py` (新增 L0) | 缺受控 `asset_role` 与分角色锚点表 | 定义 `VALID_DOMAINS = {"object", "embodiment", "environment"}`、`ASSET_ROLES`、`REQUIRED_ANCHORS` |
| `conventions/identities_db.py` (新增 L0) | `identities` 放 L4 会导致 L0/L2 分层违规 | 下沉至 L0，提供 SQLite 身份表读写 + 轻量 JSON 共享子集导出给子进程；`assetpkg/identities_sync.py`、`admission.py`、`set_meta.py`、`attachment_flow.py` 全部切到此接口 |
| `conventions/grades.py` & `conventions/anchors.py` | 等级单调跨 domain 冲突；缺新锚点 | 重定义同 `(uuid, epoch_seq)` 纪元单调（纪元切换必须经 `reclassify_domain()` 且 `epoch_seq += 1`）；复用 `base_mount`/`flange`/`tcp` 并增补 4 个标准锚点 |
| `conventions/scene_delivery.py` | `STATIC_SCENE_LOCAL_DOMAINS` 含 `environment` 语义冲突；`REUSABLE_PARTICIPANT_DOMAINS` 缺 `embodiment` | `STATIC_SCENE_LOCAL_DOMAINS` 改为 `{"scene_background", "scene_support", "scene_backdrop"}`；`REUSABLE_PARTICIPANT_DOMAINS` 改为 `{"object", "embodiment", "environment"}`；已冻结 v3 bundle 按历史版本归档不重审 |
| `assetpkg/contract.py` & `asset_library/card.py` | `VALID_DOMAINS` 仍为旧 3 域；`ASSET.domain` 写入包树 | `contract.py` 忽略历史 `ASSET["domain"]` 键不校验其取值；删除 `set_asset_domain()`；CI/单测禁止新写 `ASSET["domain"]`；`card.py` 切至 `taxonomy.VALID_DOMAINS` + `asset_role` |
| `embodiment_fidelity/*`（原 `robot_fidelity`）& `object_convert/admit_batch.py` | `attachment_flow.py:112`、`rwr_intake.py:73` 写 `ASSET["domain"]`；`rwr_verify.py:30-38,162-166`、`admit_batch.py:126` 读 `ASSET.domain`；`robot_admit.py`/`robot_packager.py`/`_intake_steps.py`/`lookup.py` 含旧域语义 | 全部改从 task/intake manifest 或 CLI 参数读取 `(domain, asset_role)`，彻底停止读写 `model.py.ASSET["domain"]`；同步切至 `domain="embodiment"` + `asset_role` |
| `video2sim/verification/firewall_audit.py` & `video2sim/library_tools.py` & `video2sim/prompts.py` | `firewall_audit` 硬编码 `{"robot","attachment"}`；`library_tools`/`prompts` 仍用 `--domain asset` | 同步切为 `domain == "embodiment"` 与 `domain="object"`，删除 `"asset"`/`"material"` 遗留别名 |
| `embodiments/wb_package.py` & `tests/test_world_builder_e2e.py` | 误读 `card["kind"]`；e2e 伪造 `"kind": "robot"` | 改读 `card["domain"] == "embodiment"` + `asset_role`；e2e 改用真实入库 card |
| `robot_fidelity/*` → `embodiment_fidelity/*` | 更名涉及 29 文件 + `ci/legacy_debt.json` 7 处 + `raw_intake.sqlite` 持久化值 | 一次性全仓更名；`ci/legacy_debt.json` **仅做路径重映射（严禁 `--update-debt` 洗白）**；`wb.py`、`pyproject.toml`、`world_builder_ops.py` 同步更新；Phase 2 迁移 `raw_intake.sqlite` 的 `recommended_workflow` 列 |
| `operation_handlers/world_builder_ops.py` & `asset_library/cli.py` | ops 缺过滤与转域入口；CLI 含旧枚举 | `wb.library.search` 增可选 `domain`/`asset_role`/`family_id`/`license_status`；新增 `wb.library.reclassify`、`wb.library.stats`；清理 CLI 旧枚举 |
| `asset_library/*` 模块拆分 | 严守 ≤400L / ≤80L | 拆为 `catalog_db.py`、`vector_store.py`、`ann_index.py`、`search.py`、`reclassify.py`、`snapshot.py`、`gc_doctor.py`、`migrate_v4.py`、`store.py`（全部停留在 L4） |

---

## 9. 安全平滑切换路线图（零停服回退与增量追平）

### Phase 0：前置防打回补丁与基线冻结（先合入 v3 主树）
1. **前置补丁**：加固 v3 `catalog_db.py:_ensure_schema()`——遇到 `meta.catalog_version > 3` 立即抛错拒绝建表或改写版本号（杜绝旧代码把 v4 打回 v3）。
2. **存储核查**：核实 `nvme1n1`（3.7 TB）挂载方案与当前 3.4 万包的资源重复率，制定扩容至百万的存储计划。
3. **冻结旧独立仓**：停用 `code/WorldBuilder` 写入路径，将其 `sites/*.json` 迁入 `code/robo-sim`。

### Phase 1：v4 引擎开发与双基准验证（独立 worktree）
- 落地全部 v4 模块与 §8 集成面改造，通过 L1（`ci/check_standards.py`）+ L2 + L3 + L4 闭环。
- **百万级压测门禁（替代 10k 小测）**：用 **1,000,000 条合成向量 + 元数据** 实测冷/热两种缓存下的：① 路径 A（`embodiment/sensor_camera` 选择率 0.05%）、② 路径 B (`exact` 与 `ann` Top-10 重合度 ≥ 0.95)、③ 持续写入 + 后台 checkpoint 延迟与 `-wal` 稳定值、④ 并发读只读快照零 `SQLITE_CORRUPT`。

### Phase 2：严格顺序切换 + 增量追平迁移（Blue/Green）
**写死执行顺序，禁止乱序**：
1. **停写**：优雅停止所有生产写入进程（如 funnel 主循环），执行一次 `PRAGMA wal_checkpoint(TRUNCATE)`，将 v3 目录挂载/权限设为只读，防硬链接共用 inode 被原地污染；
2. **合入 v4 代码**；
3. **全量 + 增量迁移**（独立子进程，支持 `--resume`）：
   `wb library migrate --src <v3_root> --dst <v4_root> --hardlink-packages --enable-cas [--since <admitted_at>]`
   - 迁移全部 34,772 条 revision（含 **938 个已撤销 UUID** 的历史与撤销状态）、逐 revision 导出 `card_json` → `revision_cards` + `revisions/<safe_rev>/card.json`、`verdicts/<rev>.json` → `revisions/<safe_rev>/verdict.json`；
   - 迁移 `identities.json` → `identities` 表、`dedup_index`、`visual_embeddings` 与全部 `text_vec`/`image_vec` → `vectors/<enc>/<mod>/gen-00001/`（含 `builtin-hybrid-v1` 512/256 维与 `qwen3-vl` 1024 维，同步写 `vector_presence`）；
   - 域与角色映射：仅当锚点已满足正式角色要求时映射到正式 `asset_role`，**不满足的旧 `robot`/`attachment` 一律先映射为 `embodiment(unverified_embodiment)`**（保证迁移后锚点不变量违规数为 **0**）；
   - 迁移 `raw_intake.sqlite` 的 `recommended_workflow='robot_fidelity'` → `'embodiment_fidelity'`；
   - 耗时预期：3.4 万包硬链接 + CAS + 向量导出约 **20–60 分钟**（实测为准）；
4. **终态对账验收（全绿才允许切换）**：
   - v3 与 v4 的全部 UUID（含已撤销）100% 一致、revision 100% 一致、历史 `package_sha256` 100% 一致、各 shard ledger 中 `admitted` UUID 差集为 **0**；
   - `wb library doctor` 0 报错；100 条黄金 query Top-10 重合度验证通过；
5. **原子切换与恢复写**：更新 `WB_LIBRARY_ROOT` / 站点配置与 funnel 启动脚本指向 v4，发布首个 `snapshots/CURRENT`，恢复流式转写；v3 只读备份保留 ≥ 7 天（注意：切换后 v4 新写入不回灌 v3，回退仅限切回只读基线 + 重放切换后增量日志）。

### Phase 3：存量分流转域收口
- 跑 Tier 0 3.4 万混淆矩阵回测并上线新分诊规则；
- 用 `wb library reclassify --batch-json` 分批处理：`environment` 静态地面/地形、43 个外设与 195 个本体（补锚点转正并送 `embodiment_fidelity` 升级物理等级）。

### Phase 4：10 万 → 100 万规模演进
- 挂载扩容存储并启用 85% 水位熔断；安装 `robo-sim[library]` (`usearch`) 开启经验证的 `search_mode="ann"`；开启定时增量 `wb library compact`、`wb library gc` 与多机 `wb library serve-writer`。
