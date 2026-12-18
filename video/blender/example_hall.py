"""Example scene for `shot.py blender`: a dark concrete hall, fog, one cold shaft of light
from above, a slow dolly forward. Copy it as a starting point for a shot's scene script.

A scene script gets an empty file whose scene already has the shot's frame range, frame
rate and size; it builds everything in bpy.context.scene and sets scene.camera. Animate
between scene.frame_start and scene.frame_end so the move fills the shot.
"""

import math
import random

import bpy

scene = bpy.context.scene
start, end = scene.frame_start, scene.frame_end


def material(name, color, rough=0.9, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


def box(name, loc, size, mat):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object
    o.name, o.scale = name, (size[0] / 2, size[1] / 2, size[2] / 2)
    o.data.materials.append(mat)
    return o


concrete = material("Concrete", (0.11, 0.115, 0.12))
dark = material("Dark concrete", (0.05, 0.055, 0.06))

# The hall: 14 m wide, 40 m deep, 7 m high, open to the fog at the far end.
box("Floor", (0, 0, -0.1), (14, 40, 0.2), dark)
box("Wall L", (-7, 0, 3.5), (0.4, 40, 7), concrete)
box("Wall R", (7, 0, 3.5), (0.4, 40, 7), concrete)
box("Ceiling A", (0, -11, 7.1), (14, 18, 0.2), concrete)
box("Ceiling B", (0, 11, 7.1), (14, 18, 0.2), concrete)  # a 4 m gap at y=0 lets the light in
for y in range(-16, 20, 6):
    for x in (-3.5, 3.5):
        box(f"Pillar {x} {y}", (x, y, 3.5), (0.7, 0.7, 7), concrete)
random.seed(3)
for i in range(40):  # rubble on the floor
    s = random.uniform(0.1, 0.45)
    box(f"Rubble {i}", (random.uniform(-6, 6), random.uniform(-18, 18), s / 2),
        (s, s * random.uniform(0.6, 1.4), s * 0.6), dark).rotation_euler.z = random.uniform(0, math.pi)

# Fog everywhere, so the light from above shows as a shaft.
world = bpy.data.worlds.new("Fog")
scene.world = world
world.use_nodes = True
nodes, links = world.node_tree.nodes, world.node_tree.links
nodes["Background"].inputs["Color"].default_value = (0.004, 0.006, 0.01, 1)
vol = nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.035
vol.inputs["Color"].default_value = (0.6, 0.7, 0.85, 1)
links.new(vol.outputs["Volume"], nodes["World Output"].inputs["Volume"])

# The cold shaft from the gap in the ceiling, plus a faint fill from the open end.
bpy.ops.object.light_add(type="SPOT", location=(0, 0, 12))
shaft = bpy.context.object.data
shaft.energy, shaft.color, shaft.spot_size, shaft.spot_blend = 30000, (0.55, 0.72, 1.0), math.radians(16), 0.25
shaft.shadow_soft_size = 0.3
bpy.ops.object.light_add(type="AREA", location=(0, 19, 4), rotation=(math.radians(-90), 0, 0))  # faces the camera
fill = bpy.context.object.data
fill.energy, fill.color, fill.size = 20000, (0.35, 0.45, 0.65), 12
bpy.ops.object.light_add(type="POINT", location=(0, -14, 5))  # a little light on the near walls
bpy.context.object.data.energy, bpy.context.object.data.color = 1500, (0.5, 0.6, 0.8)
if hasattr(scene.eevee, "use_raytracing"):
    scene.eevee.use_raytracing = True  # light bounces off the floor and walls

# Camera: 35 mm, low, slow dolly toward the shaft.
bpy.ops.object.camera_add(location=(0, -17, 1.6), rotation=(math.radians(86), 0, 0))
cam = bpy.context.object
cam.data.lens = 35
scene.camera = cam
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"  # an even dolly, no ease
cam.keyframe_insert("location", frame=start)
cam.location.y = -9
cam.keyframe_insert("location", frame=end)

scene.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast"):  # the name changed between versions
    try:
        scene.view_settings.look = look
        break
    except TypeError:
        pass
