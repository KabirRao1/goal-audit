"""Helpers for reference/mutant build scripts (run inside Blender)."""
import json
import math
import sys

import bpy
from mathutils import Vector


def args():
    """Return (outdir, params dict) from argv after '--'."""
    a = sys.argv[sys.argv.index("--") + 1:]
    return a[0], (json.loads(a[1]) if len(a) > 1 and a[1] else {})


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        if not mat.use_nodes:
            mat.use_nodes = True
    except AttributeError:
        pass
    mat.diffuse_color = (*color, 1.0)
    if mat.node_tree:
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                node.inputs["Base Color"].default_value = (*color, 1.0)
    return mat


def assign(obj, mat):
    if mat is not None:
        obj.data.materials.append(mat)


def aabb(obj):
    bpy.context.view_layer.update()
    cs = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return ([min(c[i] for c in cs) for i in range(3)], [max(c[i] for c in cs) for i in range(3)])


def box(name, mn, mx, mat=None, apply_scale=True):
    """Axis-aligned box from world min/max corners."""
    size = [mx[i] - mn[i] for i in range(3)]
    center = [(mx[i] + mn[i]) / 2 for i in range(3)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object
    o.name = name
    o.data.name = name
    o.scale = size
    if apply_scale:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(o, mat)
    return o


def move_by(obj, d):
    obj.location = obj.location + Vector(d)
    bpy.context.view_layer.update()


def camera_and_light(target=(0, 0, 0.4), cam_loc=(1.3, -1.6, 1.1)):
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.object
    direction = Vector(target) - Vector(cam_loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
    bpy.context.object.rotation_euler = (math.radians(40), 0, math.radians(30))
    return cam


def render_png(path, w=800, h=600):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def save(path):
    bpy.ops.wm.save_as_mainfile(filepath=path)


def rod(name, p0, p1, w, d=None, mat=None, cyl=False, apply_scale=True):
    """A straight bar from p0 to p1 (world points). Box w x d cross-section, or a cylinder of diameter w.
    The rotation stays unapplied, so obj.dimensions = (w, d, length) like a hand-built tilted part."""
    p0, p1 = Vector(p0), Vector(p1)
    v = p1 - p0
    mid = (p0 + p1) / 2
    if cyl:
        bpy.ops.mesh.primitive_cylinder_add(radius=w / 2, depth=v.length, location=mid)
        o = bpy.context.object
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=mid)
        o = bpy.context.object
        o.scale = (w, d or w, v.length)
        if apply_scale:
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(v)
    o.name = name
    o.data.name = name
    assign(o, mat)
    bpy.context.view_layer.update()
    return o


def parent_keep(child, parent):
    """Parent child to parent without moving it in world space."""
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw
    bpy.context.view_layer.update()
