# 百万级统一仿真资产库架构与平滑切换方案简版（2026-12-11）

- **结论**：已完成面向 **1,000,000 活跃资产**（~1.5M revisions，5–20 TB 包体）的 `AssetLibrary` v4 架构与平滑切换方案定稿，并经 **3 轮 Claude Opus 5.5 (`effort=high`) 独立只读 Loop Review** 闭环（Round 1 三路并行 Lens A/C/D 检出 5 Blocking / 22 High / 11 Suspected → Round 2 单兵复核收口至 0 Blocking / 3 High / 3 Suspected → Round 3 终审全部闭环，修正末条文案 S1 后达成 **0 Blocking / 0 High / 0 Suspected**）。
- **核心架构决策**：
  1. **逻辑 3 域 + 受控 `asset_role`（L0 `conventions/taxonomy.py`）**：`domain` 收敛为 `object` / `embodiment` / `environment`（工作流 `robot_fidelity` 更名为 `embodiment_fidelity`），`domain`/`asset_role` 彻底移出 `object/model.py`（包字节树），以 `catalog.sqlite` + per-revision `card` 为唯一真相源；设 `unverified_embodiment` 过渡态防迁移违背锚点不变量。
  2. **百万级存储与硬件分层**：`packages/by-uuid/<u[:2]>/<u[2:4]>/<uuid>/<pkg_sha12>/{object/,revisions/<safe_rev>/}` 两级分桶 + 按 revision 隔离 + 撤销入库表（包目录 100% 不可变）；新增 `catalog_root` / `vectors_root` Core Hook 将约 15–25 GB 元数据与向量放 NVMe，大包体放 `/data` 并在 Phase 2 提前启用 CAS 硬链接去重与 85% 水位硬熔断（明确 `/data` 现余 2.5 TB 扩至百万前须扩容）。
  3. **索引与语义保真混合检索**：`identities` 下沉 L0 SQLite 表；完整卡片 `zlib` 压缩存 `revision_cards` 表（0 次冷 HDD `card.json` 读盘）；SQLite 标量 + R-Tree 超集框 + FTS5 + `revision_stack_grades` 剪枝；按候选规模路由（`C <= 50,000` 永远精确，消灭具身类 0.045% 高选择性召回塌陷），默认 `search_mode="exact"` 语义等价 v3，`search_mode="ann"`（可选 `robo-sim[library]` `usearch`）为显式开关。
  4. **高并发写入、只读快照与转域通道**：`COMMIT` 后追加单文件固定帧长 `.vdelta`（重启前 `ftruncate` 防残帧错位）+ 锁外后台 checkpoint + 多机 `.staging/` `hostname+boot_id+lease` 清理；RO/NFS 读者只读 `snapshots/CURRENT`（`meta` 钉住 `pinned_vector_gens`，保留最近 `K = 3` 代 + 租约代）；`reclassify_domain()` 递增 `epoch_seq`（同 `(uuid, epoch_seq)` 纪元内等级单调）并签发全新 `verdict/v1`。
  5. **零冲突平滑切换**：不动 `robo_sim.assets.library`；Phase 0 先合入防 `catalog_version` 被旧代码打回补丁，严格按“停写 → 合入 v4 → 幂等可追平迁移 + ledger 对账 → 切指针 → 恢复写”执行，并冻结旧独立仓 `code/WorldBuilder`。

完整技术方案见 [million-scale-asset-library-design.md](../common/million-scale-asset-library-design.md)。
