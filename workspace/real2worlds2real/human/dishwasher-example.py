# -*- coding: utf-8 -*-
"""复杂资产编写示例｜双层洗碗机

第一次看可以直奔第 3 节「装配」和第 5 节「外观绑定」。
白模由部件和连接组成。想换一套外观，可以拿着同一套白模重新绑定。
单文件便于阅读。做成项目时，第 2、4、5 节分别放在 parts/、materials.py、bindings.py。

在 Blender 中运行脚本即可看见带默认材质的模型。加 --white 可单独看白模。
从命令行保存打开门和拉出碗篮的版本：
    blender -b --python dishwasher-example.py -- --open --output demo.blend
加 --label-texture logo.png 可以让面板铭牌使用一张自己的图片。
示例中的关节是作者定义的运动关系和限位，供 Blender 和 RWR 预览。
"""

import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion


# 1. 整机配置｜想改机身大小、篮子高度或滑轨行程，从这里开始。
ASSET = {
    "id": "8535377d-03b0-49bf-8784-819bce43f6d3",
    "name": "双层洗碗机编写示例",
    "aliases": ("双层洗碗机", "dishwasher"),
    "kind": "articulated",
    "front_axis": "+X",
}
SOURCES = {}  # 默认几何全部由代码生成。可选铭牌图片由调用者传入。
PARAMS = {
    "width_m": {"init": 0.60, "lo": 0.50, "hi": 0.70},
    "depth_m": {"init": 0.56, "lo": 0.50, "hi": 0.66},
    "height_m": {"init": 0.82, "lo": 0.75, "hi": 0.90},
    "lower_basket_z_m": {"init": 0.22, "lo": 0.18, "hi": 0.27},
    "upper_basket_z_m": {"init": 0.49, "lo": 0.42, "hi": 0.52},
    "rack_travel_m": {"init": 0.32, "lo": 0.16, "hi": 0.37},
    "door_open_rad": {"init": 1.5707963267948966, "lo": 1.2, "hi": 1.5707963267948966},
}


# 2. 白模部件｜每件只交代形状、安装位和表面名字。
def new_part(part_id):
    root = bpy.data.objects.new(part_id, None)
    bpy.context.collection.objects.link(root)
    return {"root": root, "meshes": {}, "anchors": {}, "surfaces": {}}


def anchor(part, name, xyz_m=(0, 0, 0), axis=None):
    # 安装框的局部 X 是旋转或滑动方向。
    basis = {"Y": (0, 0, 1), "Z": (0, -1, 0)}
    rotation = Quaternion(basis[axis], math.pi / 2) if axis else Quaternion()
    part["anchors"][name] = {"xyz_m": xyz_m, "quat_wxyz": tuple(rotation)}


def add_box(part, mesh_id, center, size, surface):
    # 一块有尺寸的板、条或支架。surface 是白模上的位置名字。
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = f"{part['root'].name}_{mesh_id}"
    obj.parent = part["root"]
    obj.location = center
    for vertex in obj.data.vertices:
        for axis, length in enumerate(size):
            vertex.co[axis] *= length
    part["meshes"][mesh_id] = obj
    part["surfaces"].setdefault(surface, []).append((mesh_id, None))
    return obj


def make_cabinet(part_id, params, *, sources):
    """机身箱体。侧板、内壁和固定导轨都留在这个部件里。"""
    part = new_part(part_id)
    w, d, h = (params[key] for key in ("width_m", "depth_m", "height_m"))
    wall = 0.025  # 箱体板厚，单位为米。
    for side, sign in (("left", -1), ("right", 1)):
        add_box(part, side, (0, sign * (w - wall) / 2, h / 2), (d, wall, h), "shell")
        for level in ("lower", "upper"):
            z = params[f"{level}_basket_z_m"]
            add_box(part, f"{level}_{side}_runner", (0, sign * (w / 2 - 0.034), z - 0.0445),
                    (d - 0.07, 0.018, 0.025), "runners")
    add_box(part, "back", (-d / 2 + wall / 2, 0, h / 2), (wall, w - 2 * wall, h), "liner")
    add_box(part, "top", (0, 0, h - wall / 2), (d, w - 2 * wall, wall), "shell")
    add_box(part, "sump", (0, 0, 0.095), (d - wall, w - 2 * wall, wall), "liner")
    add_box(part, "kickplate", (d / 2 - wall / 2, 0, 0.052), (wall, w - 2 * wall, 0.076), "shell")
    anchor(part, "door_hinge", (d / 2 + 0.012, 0, 0.12), axis="Y")
    for level in ("lower", "upper"):
        anchor(part, f"{level}_runner", (0, 0, params[f"{level}_basket_z_m"]))
    anchor(part, "spray_bearing", (-0.025, 0, 0.15), axis="Z")
    anchor(part, "filter_seat", (-0.14, 0, 0.111))
    return part


def make_door(part_id, params, *, sources):
    part = new_part(part_id)
    width = params["width_m"] - 0.008
    height = params["height_m"] - 0.126
    add_box(part, "skin", (0.014, 0, height / 2), (0.026, width, height), "outer_panel")
    add_box(part, "liner", (-0.007, 0, height / 2), (0.015, width - 0.022, height - 0.02), "inside")
    anchor(part, "hinge", axis="Y")
    anchor(part, "handle_mount", (0.027, 0, height * 0.82))
    anchor(part, "control_mount", (0.027, 0, height * 0.94))
    return part


def make_handle(part_id, params, *, sources):
    part = new_part(part_id)
    span = params["width_m"] * 0.62
    for side, sign in (("left", -1), ("right", 1)):
        add_box(part, side, (0.020, sign * span / 2, 0),
                (0.040, 0.028, 0.025), "finish")
    add_box(part, "grip", (0.049, 0, 0), (0.024, span + 0.028, 0.023), "finish")
    anchor(part, "mount")
    return part


def make_control_panel(part_id, params, *, sources):
    part = new_part(part_id)
    w = params["width_m"]
    add_box(part, "bezel", (0.006, 0, 0), (0.012, w * 0.89, 0.045), "bezel")
    add_box(part, "screen", (0.013, 0, 0), (0.002, w * 0.23, 0.023), "screen")
    for index, ratio in enumerate((0.22, 0.29, 0.36)):
        add_box(part, f"button_{index}", (0.014, ratio * w, 0), (0.004, 0.024, 0.020), "bezel")
    # 铭牌的 UV 只定义图像怎么铺。贴哪张图由外观决定。
    mesh = bpy.data.meshes.new(f"{part_id}_label")
    left, right = -0.38 * w, -0.22 * w
    mesh.from_pydata([(0.013, left, -0.009), (0.013, right, -0.009),
                     (0.013, right, 0.009), (0.013, left, 0.009)], [], [(0, 1, 2, 3)])
    mesh.update()
    uv = mesh.uv_layers.new(name="badge_uv")
    for corner, point in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        corner.uv = point
    label = bpy.data.objects.new(f"{part_id}_label", mesh)
    bpy.context.collection.objects.link(label)
    label.parent = part["root"]
    part["meshes"]["label"] = label
    part["surfaces"]["badge"] = [("label", None)]
    anchor(part, "mount")
    return part


def make_basket(part_id, params, *, sources):
    """碗篮。钢条和立齿在这里生成，两层用同一个构造函数。"""
    part = new_part(part_id)
    w = params["width_m"]
    d = params["depth_m"]
    rim = params["rim_height_m"]
    # 底网上的纵横钢条、四周围栏、两排立齿和滚轮。
    for index in range(9):
        x = d * (index / 8 - 0.5)
        add_box(part, f"cross_{index}", (x, 0, 0), (0.006, w, 0.006), "wire")
    for index in range(11):
        y = w * (index / 10 - 0.5)
        add_box(part, f"long_{index}", (0, y, 0), (d, 0.006, 0.006), "wire")
    for side, sign in (("left", -1), ("right", 1)):
        y = sign * w / 2
        add_box(part, f"{side}_rim", (0, y, rim), (d, 0.008, 0.008), "wire")
        for i, fraction in enumerate((-0.5, -0.25, 0, 0.25, 0.5)):
            add_box(part, f"{side}_post_{i}", (fraction * d, y, rim / 2),
                    (0.006, 0.006, rim), "wire")
        for end, x in (("front", d * 0.32), ("rear", -d * 0.32)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.016, depth=0.015)
            wheel = bpy.context.object
            mesh_id = f"{side}_{end}_wheel"
            wheel.name = f"{part_id}_{mesh_id}"
            wheel.parent = part["root"]
            wheel.location = (x, y + sign * 0.013, -0.016)
            wheel.rotation_euler.x = math.pi / 2
            part["meshes"][mesh_id] = wheel
            part["surfaces"].setdefault("rollers", []).append((mesh_id, None))
        for i, fraction in enumerate((-0.38, -0.25, -0.12, 0.01, 0.14, 0.27, 0.40)):
            add_box(part, f"{side}_tine_{i}", (fraction * d, sign * w * 0.23, rim * 0.34),
                    (0.005, 0.005, rim * 0.68), "wire")
    for end, sign in (("front", 1), ("rear", -1)):
        add_box(part, f"{end}_rim", (sign * d / 2, 0, rim), (0.008, w, 0.008), "wire")
        for i, fraction in enumerate((-0.25, 0, 0.25)):
            add_box(part, f"{end}_post_{i}", (sign * d / 2, fraction * w, rim / 2),
                    (0.006, 0.006, rim), "wire")
    anchor(part, "runner")
    return part


def make_spray_arm(part_id, params, *, sources):
    part = new_part(part_id)
    length = params["width_m"] * 0.63
    add_box(part, "arm", (0, 0, 0), (0.035, length, 0.019), "plastic")
    for index in range(5):
        y = length * (index / 6 - 1 / 3)
        add_box(part, f"nozzle_{index}", (0, y, 0.013), (0.012, 0.011, 0.009), "nozzles")
    anchor(part, "bearing", axis="Z")
    return part


def make_filter(part_id, params, *, sources):
    part = new_part(part_id)
    add_box(part, "frame", (0, 0, 0.005), (0.10, 0.08, 0.009), "screen")
    for i in range(7):
        add_box(part, f"rib_{i}", (0.01 * (i - 3), 0, 0.012),
                (0.003, 0.064, 0.005), "screen")
    anchor(part, "seat")
    return part


# 3. 装配｜每行读作「父件的安装位 → 子件的安装位」。两层碗篮复用同一个构造函数。
def describe_connection(parent, parent_anchor, child, child_anchor, kind, limits=None):
    """记一条连接关系。返回一行数据，供下面的装配函数读取。"""
    connection = {
        "parent": parent, "parent_anchor": parent_anchor,
        "child": child, "child_anchor": child_anchor, "kind": kind,
    }
    if kind != "mount":
        connection.update(limits=limits, initial_position=0.0)
    return connection


def anchor_matrix(part, name):
    frame = part["anchors"][name]
    return Matrix.Translation(frame["xyz_m"]) @ Quaternion(frame["quat_wxyz"]).to_matrix().to_4x4()


def assemble_parts(parts, connections):
    """按连接表放置 Blender 部件，创建供预览移动的关节对象。"""
    joints = {}
    for name, relation in connections.items():
        parent = parts[relation["parent"]]
        child = parts[relation["child"]]
        parent_mount = anchor_matrix(parent, relation["parent_anchor"])
        child_mount = anchor_matrix(child, relation["child_anchor"])
        if relation["kind"] == "mount":
            child["root"].parent = parent["root"]
            child["root"].matrix_basis = parent_mount @ child_mount.inverted()
            continue

        # 安装方向放在固定父框，运动对象只沿自己的 X 转动或平移。
        frame = bpy.data.objects.new(f"{name}_frame", None)
        bpy.context.collection.objects.link(frame)
        frame.parent = parent["root"]
        frame.matrix_basis = parent_mount
        joint = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(joint)
        joint.parent = frame
        child["root"].parent = joint
        child["root"].matrix_basis = child_mount.inverted()
        if relation["kind"] in {"revolute", "continuous"}:
            joint.rotation_euler.x = relation["initial_position"]
        else:
            joint.location.x = relation["initial_position"]
        joints[name] = joint
    return joints


def build_shape(params):
    """构建白模。部件表和连接表是阅读整机的入口。"""
    # 整机尺寸留出侧面和前后间距，再把碗篮实际尺寸传给通用构造函数。
    basket_dimensions = {"width_m": params["width_m"] - 0.10, "depth_m": params["depth_m"] - 0.12}
    parts = {
        "cabinet": make_cabinet("cabinet", params, sources=SOURCES),
        "door": make_door("door", params, sources=SOURCES),
        "door_handle": make_handle("door_handle", params, sources=SOURCES),
        "control_panel": make_control_panel("control_panel", params, sources=SOURCES),
        "lower_basket": make_basket("lower_basket", {**basket_dimensions, "rim_height_m": 0.115}, sources=SOURCES),
        "upper_basket": make_basket("upper_basket", {**basket_dimensions, "rim_height_m": 0.095}, sources=SOURCES),
        "spray_arm": make_spray_arm("spray_arm", params, sources=SOURCES),
        "filter": make_filter("filter", params, sources=SOURCES),
    }
    travel = (0.0, params["rack_travel_m"])
    connections = {
        "door_hinge": describe_connection("cabinet", "door_hinge", "door", "hinge",
                                         "revolute", (0.0, params["door_open_rad"])),
        "handle_mount": describe_connection("door", "handle_mount", "door_handle", "mount", "mount"),
        "control_mount": describe_connection("door", "control_mount", "control_panel", "mount", "mount"),
        "lower_slide": describe_connection("cabinet", "lower_runner", "lower_basket", "runner", "prismatic", travel),
        "upper_slide": describe_connection("cabinet", "upper_runner", "upper_basket", "runner", "prismatic", travel),
        "spray_rotation": describe_connection("cabinet", "spray_bearing", "spray_arm", "bearing", "continuous"),
        "filter_mount": describe_connection("cabinet", "filter_seat", "filter", "seat", "mount"),
    }
    joints = assemble_parts(parts, connections)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return {"parts": parts, "connections": connections, "joints": joints,
            "materials": {}, "bindings": {}}


# 4. 材质库｜灯光照到表面时会发生什么。可选贴图只是材质的一项输入。
def build_materials(params, *, sources):
    finishes = {
        # 名称                 线性 RGB              粗糙度  金属度
        "shell_enamel":       ((0.32, 0.35, 0.38),    0.32,  0.0),
        "blue_enamel":        ((0.025, 0.12, 0.22),   0.26,  0.10),
        "steel":              ((0.55, 0.57, 0.60),    0.24,  0.92),
        "rack_coating":       ((0.42, 0.46, 0.49),    0.42,  0.0),
        "black_polymer":      ((0.025, 0.027, 0.03),  0.42,  0.0),
        "dark_screen":        ((0.01, 0.025, 0.023), 0.15,  0.0),
        "badge_print":        ((0.72, 0.70, 0.65),    0.48,  0.0),
    }
    materials = {}
    for name, (color, roughness, metallic) in finishes.items():
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*color, 1)
        material.use_nodes = True
        shader = material.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metallic
        materials[name] = material

    if "label_texture" in sources:
        graph = materials["badge_print"].node_tree
        uv = graph.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "badge_uv"
        texture = graph.nodes.new("ShaderNodeTexImage")
        texture.image = bpy.data.images.load(str(sources["label_texture"]), check_existing=True)
        texture.image.pack()
        graph.links.new(uv.outputs["UV"], texture.inputs["Vector"])
        graph.links.new(texture.outputs["Color"], graph.nodes.get("Principled BSDF").inputs["Base Color"])
    return materials


# 5. 外观绑定｜只写「哪个部件的哪片面，用哪个材质」。换门板颜色先看这一节。
BINDINGS = {
    ("cabinet", "shell"): "shell_enamel",
    ("cabinet", "liner"): "steel",
    ("cabinet", "runners"): "steel",
    ("door", "outer_panel"): "blue_enamel",
    ("door", "inside"): "steel",
    ("door_handle", "finish"): "steel",
    ("control_panel", "bezel"): "black_polymer",
    ("control_panel", "screen"): "dark_screen",
    ("control_panel", "badge"): "badge_print",
    ("lower_basket", "wire"): "rack_coating",
    ("lower_basket", "rollers"): "black_polymer",
    ("upper_basket", "wire"): "rack_coating",
    ("upper_basket", "rollers"): "black_polymer",
    ("spray_arm", "plastic"): "black_polymer",
    ("spray_arm", "nozzles"): "steel",
    ("filter", "screen"): "steel",
}


def apply_appearance(model, materials, bindings):
    for (part_id, surface_id), material_id in bindings.items():
        part = model["parts"][part_id]
        material = materials[material_id]
        for mesh_id, face_ids in part["surfaces"][surface_id]:
            mesh = part["meshes"][mesh_id].data
            slot = mesh.materials.find(material.name)
            if slot == -1:
                slot = len(mesh.materials)
                mesh.materials.append(material)
            faces = mesh.polygons if face_ids is None else (mesh.polygons[i] for i in face_ids)
            for face in faces:
                face.material_index = slot
    model["materials"].update(materials)
    model["bindings"].update(bindings)


# 6. 总入口｜默认生成带材质和已定义关节的模型，白模供单独检查。
def write_rwr_metadata(model):
    """把连接表里的关节和限位翻成 RWR 预览所需字段。"""
    scene = bpy.context.scene
    scene["real2sim_asset_kind"] = ASSET["kind"]
    scene["real2sim_front_axis"] = ASSET["front_axis"]
    scene["real2sim_up_axis"] = "+Z"
    scene["real2sim_units"] = "m"
    for name, joint in model["joints"].items():
        connection = model["connections"][name]
        rotational = connection["kind"] in {"revolute", "continuous"}
        lo, hi = connection["limits"] or (-math.pi, math.pi)
        joint["joint_type"] = "revolute" if rotational else "prismatic"
        joint["joint_axis"] = "+X"
        if rotational:
            joint["lower_limit_degrees"] = math.degrees(lo)
            joint["upper_limit_degrees"] = math.degrees(hi)
        else:
            joint["lower_limit_m"] = lo
            joint["upper_limit_m"] = hi


def build_finished(params, *, sources):
    model = build_shape(params)
    apply_appearance(model, build_materials(params, sources=sources), BINDINGS)
    write_rwr_metadata(model)
    return model


def build_scene():
    """RWR 的无参入口。用默认参数组装部件、连接并绑定材质。"""
    params = {name: limits["init"] for name, limits in PARAMS.items()}
    return build_finished(params, sources=SOURCES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    look = parser.add_mutually_exclusive_group()
    look.add_argument("--white", action="store_true", help="build only the white model")
    look.add_argument("--finish", dest="white", action="store_false", help="apply the default finish")
    parser.set_defaults(white=False)
    parser.add_argument("--label-texture", type=Path)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if args.label_texture and args.white:
        parser.error("--label-texture requires a finished model")
    if args.output and args.output.exists():
        parser.error("choose a new output path")

    # 独立预览建立自己的场景，保留当前 Blender 文件里的其他场景。
    bpy.context.window.scene = bpy.data.scenes.new("Dishwasher Example")
    params = {name: limits["init"] for name, limits in PARAMS.items()}
    sources = dict(SOURCES)
    if args.label_texture:
        sources["label_texture"] = args.label_texture.resolve(strict=True)
    model = build_shape(params) if args.white else build_finished(params, sources=sources)
    if args.open:
        model["joints"]["door_hinge"].rotation_euler.x = params["door_open_rad"]
        model["joints"]["upper_slide"].location.x = params["rack_travel_m"]
        model["joints"]["lower_slide"].location.x = params["rack_travel_m"] * 0.6
    if args.output:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
