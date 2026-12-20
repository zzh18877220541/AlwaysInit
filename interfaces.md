# 适配器接口 v1

接口以工作区根为当前目录。入口、已验能力和设置字段见 `adapters/<名称>/README.md`。相对路径以工作区根解析。外部输入用适配器声明的定位符。输出为 JSON，错误用 `error`，失败返回非零退出码。

| 操作 | 行为 |
| --- | --- |
| `run SPEC.json [--preview]` | 保存生效配置和输入身份，重名拒绝覆盖。`--preview` 只显示规格和执行意图。 |
| `resume RUN_DIR` | 使用原 run 的规格重新尝试，恢复已确认的部分。 |
| `status RUN_DIR` | 返回已知执行状态、当前尝试或缺失能力。同步适配器可从收据回答。 |
| `cancel RUN_DIR` | 若已验收该能力，只取消该适配器可证明归属的本工作区任务。 |

规格为 JSON 对象。必填 `kind`（`train`、`collect`、`eval`）、`component`、`id`、`settings`。名称（`component`、`id`、`attempt_id`）须满足 `^[a-z0-9][a-z0-9_.-]*$` 且不得包含 `..` 或路径分隔符。可填 `inputs`，用于记录输入身份或引用；执行端补齐实际使用的代码、输入和实现身份。

- **训练**默认 `mode: new`。`weights` 从 `checkpoint` 只加载权重，重新计步；`full` 从 `checkpoint` 继续优化器和步数。两种模式都建立新 run。同 run 调 `resume`，只选可证实已完成的 checkpoint。
- **采集**登记实际数据位置、产出和完成证据。分阶段或分片时以完成单元恢复。
- **评测**填写 `training_run: "<组件>/<run-id>"`，在生效规格里固定 checkpoint、协议、任务、回合与 seed。`episodes/` 保存逐回合结果，`summary.json` 保存汇总。补跑只重做缺项或基础设施失败项。完整且无重复、场景与实际读取身份一致，才产生正式汇总。比较另核协议。小样例和诊断记录为 `no-conclusion`。

训练和采集用 `runs/<组件>/<id>/spec.json`，评测用 `runs/<training_run>/eval/<id>/spec.json`。`RUN_DIR` 解析到本工作区的实际 run，恢复与取消只作用于适配器接管的 run。

启动前登记 `attempts/<attempt-id>/receipt.json`，同一个 run 同时只允许一个活跃尝试（`status` 为 `submitted` 或 `running`）。收据必填 `attempt_id`、`spec_sha256`（生效规格文件的 SHA-256）、`status`（`submitted`、`running`、`completed`、`failed`、`cancelled`）与非空时间字段（推荐 `started_at` ISO-8601 字符串，兼容 `created_at` / `timestamp`）。终态必须附退出证据：`completed` 需提供 `exit_code: 0`（或非空 `finished_at` 且无非零 `exit_code`）；`failed` / `cancelled` 需提供非零 `exit_code` 或非空 `error` / `reason` / `failure_reason`。异步适配器可先返回现场任务 ID。产物留在 run 或由 run 引用。

训练登记 checkpoint 完整性和位置。支持保留预算时在现场说明写明字段、单位和保护范围。回收前确认授权和读取方，保留产物身份与处置收据。保护项超出预算时报告。

实际启用的优化和版本记入规格或收据。通过正确性、恢复和性能验收的等价优化，在适用范围内默认生效。改变实验语义的选项由本次规格显式声明。

接入验收可运行 `python3 verify_run.py RUN_DIR`，仅核对落盘规格与尝试收据的结构及摘要契约（**不替代真实小任务功能验收，也不授予 `resume`/`cancel` 的所有权授权**，适配器执行恢复或取消前须独立核验工作区归属与任务所有权）。实际功能以现场小任务验证。
