"""在 Blender 后台回读毫米 STL，检查实际三角网格，按需打包通用 3MF 和生成预览。"""
import argparse
import json
import math
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile, ZIP_DEFLATED

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def write_model(path, mesh):
    """单个模型，仅含几何和单位。逐行写入，避免为大网格再建 XML 树。"""
    if path.suffix.lower() != ".3mf":
        raise ValueError("模型输出请使用 .3mf")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
            '</Types>'))
        package.writestr("_rels/.rels", (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="r1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" '
            'Target="/3D/3dmodel.model"/></Relationships>'))
        with package.open("3D/3dmodel.model", "w") as part:
            def put(line):
                part.write((line + "\n").encode("utf-8"))

            put('<model unit="millimeter" xml:lang="zh-CN" '
                'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">')
            put(f'<resources><object id="1" type="model" name={quoteattr(path.stem)}><mesh><vertices>')
            for v in mesh.vertices:
                put('<vertex x="%.9g" y="%.9g" z="%.9g"/>' % tuple(v.co))
            put('</vertices><triangles>')
            for f in mesh.polygons:
                put('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f.vertices))
            put('</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')


def preview(path, obj, low, high):
    if path.suffix.lower() != ".png":
        raise ValueError("预览输出请使用 .png")
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "SINGLE"
    shading.single_color = (0.22, 0.57, 0.65)
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_shadows = True
    camera = bpy.data.cameras.new("Preview")
    camera.type = "ORTHO"
    cam = bpy.data.objects.new("Preview", camera)
    scene.collection.objects.link(cam)
    scene.camera = cam
    center = (low + high) / 2
    distance = (high - low).length
    direction = Vector((0.42, -1, 1.25)).normalized()
    cam.location = center + direction * distance * 2
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera.clip_end = distance * 4
    inv = cam.rotation_euler.to_matrix().transposed()
    corners = [inv @ (Vector(corner) - center) for corner in obj.bound_box]
    camera.ortho_scale = 2.22 * max(max(abs(p.x), abs(p.y) * 4 / 3) for p in corners)
    scene.render.filepath = str(path.resolve())
    bpy.ops.render.render(write_still=True)


def count_shells(bm):
    count = 0
    for first in bm.verts:
        if first.tag:
            continue
        count += 1
        first.tag = True
        stack = [first]
        while stack:
            v = stack.pop()
            for e in v.link_edges:
                u = e.other_vert(v)
                if not u.tag:
                    u.tag = True
                    stack.append(u)
    return count


def triangle_count(path):
    # STL 导入器可能静默丢弃重复面和退化面，先从原文件独立计数。
    with path.open("rb") as stream:
        header = stream.read(84)
        n = int.from_bytes(header[80:84], "little")
        if len(header) == 84 and 84 + 50 * n == path.stat().st_size:
            return n
        stream.seek(0)
        return sum(line.lstrip().lower().startswith(b"facet ") for line in stream)


def check(args):
    path = args.stl.resolve()
    raw = triangle_count(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.stl_import(filepath=str(path), use_scene_unit=False, use_mesh_validate=False)
    obj = bpy.context.view_layer.objects.active
    if not obj or not obj.data.polygons:
        raise ValueError("STL 中没有可读的三角面")
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    if not all(math.isfinite(x) for v in bm.verts for x in v.co):
        raise ValueError("STL 含非有限坐标")
    low = Vector(min(v.co[i] for v in bm.verts) for i in range(3))
    high = Vector(max(v.co[i] for v in bm.verts) for i in range(3))
    size = high - low
    volume = bm.calc_volume(signed=True)
    shells = count_shells(bm)
    bad = {
        "changed_triangle_count": abs(len(bm.faces) - raw),
        "nonmanifold_edges": sum(not e.is_manifold for e in bm.edges),
        "nonmanifold_vertices": sum(not v.is_manifold for v in bm.verts),
        "inconsistent_edges": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
        "degenerate_faces": sum(f.calc_area() <= 1e-10 for f in bm.faces),
    }
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    bad["intersection_candidates"] = sum(
        1 for i, j in tree.overlap(tree) if i < j and
        not any(v in bm.faces[j].verts for v in bm.faces[i].verts))
    contact = risk = 0.0
    for face in bm.faces:
        if face.normal.z < -math.sqrt(0.5) - 1e-5:
            if all(abs(v.co.z - low.z) <= 0.001 for v in face.verts):
                contact += face.calc_area()
            else:
                risk += face.calc_area()
    bm.free()
    errors = [name for name, value in bad.items() if value]
    if volume <= 0:
        errors.append("nonpositive_signed_volume")
    if args.shells is not None and args.shells != shells:
        errors.append("unexpected_shell_count")
    if args.size and any(abs(a - b) > args.tolerance for a, b in zip(args.size, size)):
        errors.append("size_mismatch")
    if args.on_bed and (abs(low.z) > 0.001 or contact <= 0):
        errors.append("no_flat_contact_at_z0")
    print(json.dumps(dict(file=path.name, size_mm=[round(x, 5) for x in size],
                          z_min_mm=round(low.z, 5), shells=shells, triangles=len(mesh.polygons),
                          signed_mm3=round(volume, 4), base_mm2=round(contact, 4),
                          steep_underside_mm2=round(risk, 4), **bad, errors=errors), ensure_ascii=True))
    if errors:
        raise ValueError(", ".join(errors))
    if args.model:
        write_model(args.model, mesh)
    if args.preview:
        preview(args.preview, obj, low, high)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stl", type=Path)
    parser.add_argument("--size", nargs=3, type=float, metavar=("X", "Y", "Z"))
    parser.add_argument("--tolerance", type=float, default=0.05, help="包围盒对设计值的容差，默认 0.05 mm")
    parser.add_argument("--shells", type=int, help="预期连通壳数，封闭内腔也单独计数")
    parser.add_argument("--on-bed", action="store_true", help="要求 Z=0 有平面接触")
    parser.add_argument("--model", type=Path, help="通过检查后导出毫米制几何 3MF")
    parser.add_argument("--preview", type=Path, help="Blender Workbench 预览 PNG，需可用图形后端")
    check(parser.parse_args(sys.argv[sys.argv.index("--") + 1:]))
