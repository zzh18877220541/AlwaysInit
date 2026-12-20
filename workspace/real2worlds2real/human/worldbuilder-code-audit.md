# WorldBuilder 代码审查简版（2026-12-03）

**现在资产库里的等级和交付包的 `pass` 都不能直接信。** 入库只看 verdict 的 `status` 字段，三条工作流都能自己写 verdict、自己定等级。

- **video2sim**：
  - 交付校验放过了带 5 处 `/data/...` 绝对路径的已有交付包（实测）；
  - 哈希只覆盖 7 个固定文件；
  - 扰动 trial 缺一个字段就判通过；
  - lite 拿不到 DINO 或深度模型时，会改用假指标，结果仍可通过。
- **资产转写**：
  - 同一个包会入库两次，第二次用写死的 `verified_physics` 覆盖等级；
  - 渲染失败时，上一轮的视觉指标会被当成本轮结果；
  - 入库失败后，状态文件仍是 `accepted`；
  - 模块无法 `import`；生成的包里写死了本机路径。
- **机器人保真度**：
  - `wb robot package` 默认按 `verified_real_physics` 入库；
  - `model_revision` 只对根 layer 算哈希，送审后改子层照样能入库；
  - arm_physics 的关节符号只作用于 q，tau 和 qd 不变号；
  - arm_physics 没有任何入口接入。
- **底层**：
  - 等级可以被覆盖，revision 历史会丢；
  - 尺寸匹配把 `body_height_m` 同时算到 Y 轴和 Z 轴（实测）；
  - 按 `pyproject.toml` 安装后得不到 `WorldBuilder` 包；
  - CI 当前是红的。

**先修什么**：先修入库 verdict 的校验和等级规则，再去掉各工作流自己写的 verdict，然后把所有门控改为缺输入即判失败。完成后用新的校验器重验现有交付包。

审查期间，机器人保真度目录有他人正在进行的改动，这部分要等改动提交后复查。

[完整审查（含位置和改法）](../progress/2026-12-03-WorldBuilder代码审查.md) · [门禁与测试收据](../../../runs/world-builder/code-audit-20261203/README.md)
