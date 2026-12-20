# 资产编写规范 v0.1

这份代码规范适用于固定程序转写、agent 修复和后续改参。所有生成者共用下列包布局、文件内声明和构建入口。流程与判定见[重建与验收 v1](../human/asset-rebuild.md)。给一个作者资产目录和一项修改，他应能从固定入口找到部件、拼装、材质，改完后用同一入口重建。以 Blender 和 RWR 为首个目标。上游约定及补充理由见 [RWR 资产编写规范审视](rwr-authoring-audit.md)。

从[重建提示词](../../../code/real2worlds2real/real2sim/skills/rebuild-library-asset/references/authoring-prompt.md)和[入口模板](../../../code/real2worlds2real/real2sim/skills/rebuild-library-asset/assets/model.py.txt)开始。先固定源修订和依赖。默认参数保留源件的网格、UV、法线、位姿、材质与贴图、碰撞和关节。需要转换的项目在默认版收据里写明，并按目标运行环境核对。

## 1. 代码放在哪里

| 要改什么 | 去哪里 |
| --- | --- |
| 资产身份、原始输入、常用尺寸、各部件怎么组成整机 | `model.py` |
| 两条构建路径共用的部件尺寸、位姿和连接 | `assembly.py`。小资产可并在 `model.py`。 |
| 某个部件怎么生成、网格从哪里取、表面怎么划分、安装位置在哪 | 小资产写在 `model.py`。可独立复用的部件或子总成放 `parts/<名称>.py`，由 `model.py` 导入。 |
| 材质怎样反光、各贴图接到哪里 | `materials.py`。小资产可在 `model.py` 单设一节。 |
| 哪个部件的哪片表面用哪个材质 | `bindings.py`，由 `model.py` 导入。小资产可在 `model.py` 单设绑定表。 |
| 哪些部件组成同一个物理体、用什么碰撞形状和参数 | 需要仿真时放 `physics.py`，由 `model.py` 按部件 ID 应用。 |
| 网格、贴图、原生材质图等输入 | `resources/` 下的文件，或 `SOURCES` 中指向资产库固定修订的引用。 |
| 对象和材质的 UUID、名称与别名 | 工作区登记表 `asset-identities.json`。包内用 `identities.json` 保存本次使用的条目。 |

单文件资产只需 `model.py`。拆成小代码库后入口仍是 `model.py`。从入口应能顺着普通 Python 函数调用找到任意部件的定义。

入口按以下顺序写。`ASSET`、`SOURCES` 和 `PARAMS` 用字面量字典放在文件顶部，方便读取索引和参数。

1. **`ASSET`** 记录登记取得的 `id`（UUID）、`name`、`aliases`，以及分类 `kind`（`rigid`/`articulated`/`deformable`）、视觉正面 `front_axis`（`+X`/`-X`/`+Y`/`-Y`）与语义状态 `semantic_status`（程序初转为 `raw_transcribed`，agent 审校标注后置为 `agent_annotated` 并补齐 `category`、`tags`）。名称、别名与 `description` 跟随登记表，修订从构建输入记录取得。包随附由登记表导出的 `identities.json` 身份快照。
2. **`SOURCES`** 为每份输入起名。目录内使用相对资产根的路径，库内引用固定到来源、修订和路径。构建时一次解析到实际文件。移动代码库时保留相对路径和已声明的依赖。
3. **`PARAMS`** 沿用 RWR 的数字参数格式 `{"init": 默认值, "lo": 下界, "hi": 上界}`。长度用 `_m`，角度用 `_rad`。自带常量的资产可用空表。调参入口拒绝未知参数名和越界值，作者可以直接修改代码、增加参数、修改范围或改建模方法。
4. **`build_shape(params)`** 接收已合并默认值和覆盖值的参数字典。构造并装配白模，返回 `parts`、`connections`，以及初始为空的 `materials`、`bindings`。
5. **`build_scene()`** 是 RWR 的无参入口。取 `PARAMS` 默认值，调用 `build_shape(params)`，再绑定默认外观和已有物理定义。白模检查直接调用 `build_shape(params)`。接入 RWR 的度量拟合路径时，在适配入口提供上游要求的 `build(params)` 签名。基础 `run_blender` 会复制脚本，带部件模块或资源的资产走文件树快照与启动脚本。

资产内部统一米制、右手坐标和 Z 向上，由 `front_axis` 声明语义正面。原生导入的单位和轴转换在导入处做一次。相机、灯光、地板和演示动作在预览或测试里设置。

作者提供资产实际需要的物理定义，例如关节、碰撞形状、布料控制网格或流体的初始体积。这些定义可以由入口委托给子模块，也可以引用原生数据。目标求解器的转换、运行和验收另有步骤。

## 2. 一个部件怎么写

可复用部件用 `make_<名称>(part_id, params, *, sources)` 构造。调用方传入稳定的部件 ID、部件自己的参数名和已解析的输入文件。构造函数可以生成新网格或引用现成网格，只操作本次构建属于该部件的对象。重复使用同一个构造函数时，传入不同的部件 ID。可复用的子总成按同样的装配规则返回多件部件及连接，调用方给它们分配不同的 ID。

```python
# model.py 中的装配片段
from parts.door import make_door

door = make_door(
    "door",
    {"width_m": params["door_width_m"]},
    sources={"mesh": resolved_sources["door_mesh"]},
)
```

| 部件输出 | 内容 |
| --- | --- |
| `root` | 代表部件局部坐标的 Blender 对象。网格、碰撞形状和安装位置都随它放置。 |
| `meshes` | 有名字的可见网格，键是网格 ID，值是 Blender 网格对象。 |
| `anchors` | 所有对外使用的安装位置。每项用部件局部位置 `xyz_m` 和单位四元数 `quat_wxyz` 描述方向。单个独立部件可用空表。 |
| `surfaces` | 有名字的表面区域。每项列出 `(mesh_id, faces)`，`faces=None` 表示整张网格。细分区域由几何代码或原始网格的面组生成。同一部件的每个可见面归一个区域，全件同材质时可用 `default`。 |
| `colliders` | 有碰撞需求时登记部件局部的碰撞形状及构造来源。存在原生碰撞数据时可以直接引用。 |

部件 ID、安装位置和表面名用小写英文标识符，例如 `door_handle`、`hinge`、`outer_panel`。上层通过这些名字组装。改网格拓扑时，从新几何重建相关面组和安装位置。把形状计算集中在部件里，调用方通过参数和安装位置复用它。

有独立运动、明确的替换需求或复用价值时，给它独立部件。碗篮值得拆出来复用，篮子的每根钢条可以留在构造循环里。部件和文件可以按总成分组，例如 `parts/basket.py` 可提供上下两层共用的构造。整机尺寸和运动行程放在参数表，内部做法的固定尺寸在部件里用有含义的名字。

先选有实际用途且能测的局部形状接口，例如以原中心线改指尖宽度、有安装基准的零件替换、按间距生成孔。写清部件、预期用途和验收读数，再写入 `PARAMS` 或部件代码。形状变体和默认版走同一个入口，装配位置和关节限位分别验收。没有合适形状改法时，保留原网格即可。

## 3. 部件怎么拼装

`model.py` 的 `build_shape(params)` 负责整机的部件列表和连接。每条连接写出 **父部件及其安装位置、子部件及其安装位置、连接类型**。例如门板的 `hinge` 对上机身的 `door_hinge`，把手的 `mount` 对上门板的 `handle_mount`。一处位置改动应能顺着这条关系传给子部件。位置层级无环，每个子部件至多有一个父部件。示例里的 `describe_connection()` 写连接表，`assemble_parts()` 读表并实际放置部件。

```python
connections = {
    "door_hinge": {
        "parent": "cabinet",
        "parent_anchor": "door_hinge",
        "child": "door",
        "child_anchor": "hinge",
        "kind": "revolute",
        "limits": (0.0, 1.5707963267948966),
        "initial_position": 0.0,
    },
    "door_handle_mount": {
        "parent": "door",
        "parent_anchor": "handle_mount",
        "child": "door_handle",
        "child_anchor": "mount",
        "kind": "mount",
    },
}
```

上例的数值和连接用于演示结构。`mount` 是几何装配，同体子件由父部件带动。`fixed` 表示两个物理体之间有固定关节。`revolute` 和 `prismatic` 保留有限转角或行程，`continuous` 保留连续旋转语义。需要独立运动的部件应有自己的物理归属。同一资产内互不相连的部件，可以在装配里分别给初始位姿。

拼装时对齐两端局部安装框。对转动和滑动连接，安装框的局部 +X 指向正转轴或正位移方向。转动用弧度，滑动用米。初始位置和限位分别声明，允许记录门原本就处于半开的状态。若 `P` 是父部件在资产里的位姿，`A`、`B` 是父子安装框各自的局部变换，子部件位姿为 `P @ A @ motion(q) @ inverse(B)`。零位和固定安装时 `motion(q)` 为单位变换。

Blender 的父子层级和关节对象由这份关系生成。接 RWR 预览时，弧度换成它要求的度数，安装和固定连接走 Blender 层级，连续旋转提供用于采样的角度。固定关节和连续旋转的实际物理语义保存在原生定义中。接度量路径时，从同一份装配中取物理体的网格归属和可表达的关节帧，生成对应的 `LINKS` 和 `JOINTS`。当前目标无法表达的连接保留原生路线，并在构建报告里指出。闭环、软体和其他专门物理用各自的原生约束，沿用部件 ID 和局部位置作为归属。

## 4. 外观怎么写

**部件定义「哪片面」，材质定义「遇到光会怎样」，绑定写「这片面用哪个材质」。** `materials.py` 的 `build_materials(params, *, sources)` 返回 `材质 UUID → Blender 材质`。`bindings.py` 的 `BINDINGS` 声明 `(部件 ID, 表面名) → 材质 UUID`。两者由总入口 `model.py` 组合应用，部件模块独立产出白模。构建结果的 `bindings` 返回这次实际采用的绑定。

```python
BINDINGS = {
    ("cabinet", "default"): matte_white_id,
    ("door", "outer_panel"): painted_enamel_id,
    ("door", "inside"): matte_white_id,
    ("door_handle", "default"): brushed_steel_id,
}
```

例如给门板换色，先看 `door/outer_panel` 绑定了什么。要给外壳和门板共用同一外观，就绑定同一个材质 ID。要表现门板真实的开口、倒角和接缝，去部件几何里改。

每种材质按 UUID 声明在 `MATERIAL_RECIPES`。固定填两项，`source` 和 `shaders`。新包声明 `semantic-slots/v1`。已收录的着色器每条路线写 `shader_type`、`route` 和统一的 93 个语义槽 `inputs`。着色器类型限定可用槽及槽内的值、贴图和通道；启用不支持的效果会报错。材质配方可保留源图，也可以由代码生成。部件通过绑定复用同一材质 UUID。

构建收据逐项记录原图连接、显式值、定义默认值、运行时默认值及未解析项。贴图保留色彩空间、通道、UV 和连接运算。不同后端分别验收各自采用的路线。[材质 v1 代码规范](../../../code/real2worlds2real/real2sim/skills/rebuild-library-asset/references/material-authoring.md)

## 5. 物理怎么写

连接表 `CONNECTIONS` 保留机构实际怎样运动，包括轴、限位和初始位置。`physics.py` 使用统一的 `physics-schema/v1`（国际单位：`kg`、`m`、`rad`、`N`、`N·m/rad`）按 5 张标准表组织所有物理声明：

1. `CONTACT_MATERIALS`（`PHYSICS["contact_materials"]`）：以 `kind="physics_material"` 登记的 UUID 为键，存放静/动/扭转/滚动摩擦、恢复系数与密度；跨资产共享相同参数指纹，避免重复定义。
2. `PHYSICS["bodies"]`：以 `part_id` 为键，声明 `mode`（`dynamic`/`kinematic`/`static`）、质量、质心（部件局部米制）、主惯量矩 `principal_inertia_kg_m2`（自动满足特征值正定和三角不等式）及主轴四元数 `principal_axes_quat_wxyz`（URDF 6 分量或 MJCF `fullinertia` 在转写期自动对角化，导出时按 `$R\,\text{diag}(I)\,R^T$` 还原）。
3. `PHYSICS["colliders"]`：按碰撞体声明 `part_id`、`shape`、`approximation`、局部姿态、`mass_kg`/`density_kg_m3` 与 `contact_material` UUID 引用。
4. `PHYSICS["joint_dynamics"]` 与 `PHYSICS["actuators"]`：以 `connection_id` 为键存放被动阻尼/刚度/静摩擦/电枢与驱动器限幅及目标状态（USD 角度驱动按度与弧度自动双向换算）。
5. `PHYSICS["constraints"]` 与 `PHYSICS["continuum"]`：保留自碰撞排除对（USD `FilteredPairsAPI` / MJCF `<exclude>`）、运动耦合（URDF `<mimic>` / MJCF `<equality>`）以及 `TetMesh`/线缆/软体参数与求解器透传节。

按独立运动组织刚体。洗碗机的门和把手通常属于同一个刚体，上下碗篮各自随滑轨运动。静态契约门会在运行前拒绝负质量、惯量违反三角不等式、以及引用不存在 `part_id`、`connection_id` 或未登记 `physics_material` UUID 的包。重力和演示动作由场景配置，实际接触和运动由目标仿真验收。

## 6. 怎么判断规范够用

1. **重建默认版。** 从声明的代码树和依赖构建。按精确部件 ID、安装位置和表面名核对引用，检查尺寸、两端安装位置和关节初始状态。要支持 RWR 的资产实际走一次目标构建入口。
2. **分改动类型验收。** 每种声明支持的改动挑一个代表，从交付入口重建，在目标仿真里测受影响的结果。改安装位要看网格、碰撞和连接或接触。改滑轨行程要实测停在哪。各类改动各记自己的证据。
3. **再单改一次外观。** 例如只给 `door/outer_panel` 换材质。查实际面绑定和贴图依赖。以同机位的柔光、侧光对照看轮廓、反光和细节。需要保真转换的资产再对比原生源与目标渲染。

示例已用 Blender 小件验证两种铰链位置下安装点对齐、把手随门运动，以及门板具名区域可单独换材质。洗碗机适合做完整检验，因为它同时有局部装配、旋转与滑动关节、共享贴图。用一个多文件样板验证跨资产复用后，再定公共构造函数的范围。

## UUID 登记

对象、材质和接触物理材质（`object`、`material`、`physics_material`）从 RWR 的 `real2sim/scripts/asset_identity_registry.py` 领号。提供稳定的登记键、名称和常用别名。同一键重登沿用 UUID，改名保留原名为别名。用 `find` 按名称、别名、键或 UUID 查询。在独立的 RWR 检出目录里用 `--catalog` 指定登记表。[登记表](asset-identities.json)

```sh
python3 code/real2worlds2real/real2sim/scripts/asset_identity_registry.py register material shared/brushed_steel 'Brushed stainless steel' --alias 拉丝不锈钢
python3 code/real2worlds2real/real2sim/scripts/asset_identity_registry.py find 洗碗机
```

材质 UUID 对应一份表面遇光的配方。配方引用的贴图是输入，同一配方可以由多个部件或对象引用。实际打包时，用 `snapshot` 将所用对象和材质的身份导出到包内 `identities.json`，供离线查读。
