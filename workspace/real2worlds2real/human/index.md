# 资产编写规范简版

**从 `model.py` 读整机，再顺着调用改部件。** 沿用 RWR 的构建入口、米制和多文件模型。小件写一个文件，大件按可复用部件拆。

- **形状**。`build_shape()` 按连接表装配白模。值得单独运动、替换或复用的才拆成部件，例如一只碗篮可以整体复用。
- **外观**。部件只做白模并给表面起名。整机用 `bindings.py` 把材质配到表面，换门板颜色就改「门板外侧」的绑定。
- **身份**。对象和材质配方都从[登记表](../common/asset-identities.json)领 UUID。改名保留旧 UUID 和别名，部件按材质 UUID 绑定。

- **物理**。按一起运动的部件分刚体，例如门板和把手算一个。碰撞、质量和摩擦由 `physics.py` 按部件名字挂上去。

**默认构建**。`build_scene()` 组装整机、上材质并写入已有的物理定义。物理行为由目标仿真验证。

[双层洗碗机示例（带中文导读）](dishwasher-example.py) 从第 3 节看整机怎么拼，第 5 节看外观怎么贴。

**真实样板**。[洗碗机 object 包](../../../runs/real2worlds2real/dishwasher-object-v2/object/README.md) 含对象和材质的登记身份，通过 PhysX 关节、碰撞及滑轨改参验证。

[详细规范](../common/asset-authoring-spec.md) · [RWR 审视](../common/rwr-authoring-audit.md)
