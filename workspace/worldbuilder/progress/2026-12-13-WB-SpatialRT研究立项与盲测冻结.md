# 2026-12-13 WB SpatialRT 研究立项与盲测冻结

完成 WorldBuilder（WB）基于 SpatialRT 的正式渲染、加载、批量回放与仿真研究立项，立项时立即冻结开发集与 3 实验室盲测保留集，并落盘可复算评测算子与正式运行约束。立项时仅完成文档与输入身份锁定，未执行正式渲染、评测或训练。

## 立项时完成事实

- **独立工作树与零冲突落盘**。基于根仓 `main`（`3e6b491`）在 `.scratch/wb-spatial-dev/docs` 建立分支 `docs/wb-spatial-research`，仅新增 `workspace/worldbuilder/` 下 4 份无同名冲突文档，未触碰主工作树与他人文件（主题索引挂载待他人索引落盘后再衔接）。
- **防泄漏双文拆分**。面向实现者的 [研究方案与固定评测协议](../common/wb-spatial-render-protocol.md) 与一页 [立项简版](../human/2026-12-13-wb-spatial-render-research.md) 不含任何保留集场景、着色器、轨迹键名或构型细节，仅评测主持与审计查阅 [分组与身份冻结清单](../common/wb-spatial-render-splits-freeze.md)。
- **输入身份与算子锁定**。以只读方式核对开发集与多实验室盲测保留集全部 50 项核心入口文件的相对路径、修改时间、SHA-256、0 起算位置索引、序列键、夹爪观测与阶段标签实况，严格排除已检视过的合成 `l1` 场景，未查看任何保留集图像。

## 工程衔接与下步门禁

- **进行中实现**。首个正式代码单元正在 `code/robo-sim` 分支 `feat/wb-spatial-render` 实施（外置密封缓存、局部网格一次生产、固定 Z 片与移动 RGB-D 探针）。
- **下步门禁**。代码单元在开发集完成 L1 至 L3 验证与专项对照后，经本机适配器按 `kind="collect"`、`component="robo-sim"` 正式执行并落盘至 `runs/robo-sim/`，最终验收由用户决定收口。
