"""把填充轮廓 SVG 按指定的可见宽度等比拉伸成毫米 STL。在 Blender 后台运行。"""
import argparse
import math
import sys
from pathlib import Path
from xml.etree import ElementTree

import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


def solid(mesh, width, thickness):
    # 只读取曲线边界。逐环构建约束三角网，避免对齐的多个小孔在自动封口时产生叠面。
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if not bm.verts or any(len(v.link_edges) != 2 for v in bm.verts):
        raise ValueError("存在开口或分叉的轮廓")
    points = [v.co.xy for v in bm.verts]
    lo = Vector((min(v.x for v in points), min(v.y for v in points)))
    hi = Vector((max(v.x for v in points), max(v.y for v in points)))
    center = (lo + hi) / 2
    points = [(p - center) * (width / (hi.x - lo.x)) for p in points]
    loops = []
    for v in bm.verts:
        if v.tag:
            continue
        ring = []
        while v is not None:
            ring.append(v.index)
            v.tag = True
            v = next((e.other_vert(v) for e in v.link_edges if not e.other_vert(v).tag), None)
        area2 = sum(points[j].x * points[i].y - points[i].x * points[j].y
                    for j, i in zip(ring[-1:] + ring[:-1], ring))
        loops.append(ring if area2 > 0 else ring[::-1])
    bm.free()
    xy, _, faces, _, _, regions = delaunay_2d_cdt(points, [], loops, 1, 1e-5)
    if len(xy) != len(points):
        raise ValueError("存在相交或重合的轮廓点，请先整理路径")
    # 奇数层填充，偶数层留孔。每条轮廓边对应一个侧壁。
    top = [face for face, ids in zip(faces, regions) if len(ids) % 2]
    boundary = set()
    for face in top:
        for a, b in zip(face[-1:] + face[:-1], face):
            if (b, a) in boundary:
                boundary.remove((b, a))
            else:
                boundary.add((a, b))
    n = len(xy)
    vertices = [(p.x, p.y, z) for z in (0, thickness) for p in xy]
    faces = [face[::-1] for face in top] + [[i + n for i in face] for face in top]
    faces.extend((a, b, b + n, a + n) for a, b in boundary)
    mesh.clear_geometry()
    mesh.from_pydata(vertices, [], faces)
    mesh.update()


def extrude(args):
    source = args.svg.resolve()
    out = args.stl.resolve()
    if out.suffix.lower() != ".stl" or source.suffix.lower() != ".svg":
        raise ValueError("请输入 .svg 和输出 .stl 路径")
    if not all(math.isfinite(v) and v > 0 for v in (args.width, args.thickness)):
        raise ValueError("宽度和厚度应大于 0")
    root = ElementTree.parse(source).getroot()
    tags = [node.tag.split("}")[-1] for node in root.iter()]
    unsupported = set(tags) - {"svg", "g", "path", "title", "desc"}
    if unsupported or "path" not in tags:
        raise ValueError(f"请先简化为闭合 path，文字及描边转轮廓，去掉样式与引用。额外元素 {sorted(unsupported)}")
    for node in root.iter():
        if (node.get("fill", "").lower() == "none" or node.get("stroke", "none").lower() != "none"
                or "style" in node.attrib or "class" in node.attrib):
            raise ValueError("请使用纯填充轮廓，将描边转路径并展开样式")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_curve.svg(filepath=str(source))
    curves = list(bpy.context.scene.objects)
    if not curves or any(o.type != "CURVE" or not o.data.splines for o in curves):
        raise ValueError("没有可用的曲线")
    for obj in curves:
        if not all(s.use_cyclic_u for s in obj.data.splines):
            raise ValueError("轮廓未闭合，请检查各子路径的 Z 命令")
        obj.data.dimensions = "3D"
        obj.data.bevel_depth = obj.data.extrude = 0
        obj.data.resolution_u = 32
        obj.select_set(True)
    bpy.context.view_layer.objects.active = curves[0]
    if len(curves) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    solid(obj.data, args.width, args.thickness)
    bpy.context.view_layer.update()
    if abs(obj.dimensions.x - args.width) > 0.01 or abs(obj.dimensions.z - args.thickness) > 0.01:
        raise ValueError("实际宽度或厚度不符，请检查曲线变换")
    print("size_mm", tuple(round(v, 5) for v in obj.dimensions))
    bpy.ops.wm.stl_export(filepath=str(out), export_selected_objects=True, use_scene_unit=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    parser.add_argument("stl", type=Path)
    parser.add_argument("--width", type=float, required=True, help="成品轮廓实际宽度，单位 mm，不含画布边距")
    parser.add_argument("--thickness", type=float, required=True, help="拉伸厚度，单位 mm")
    extrude(parser.parse_args(sys.argv[sys.argv.index("--") + 1:]))
