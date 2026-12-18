"""Runs inside Blender for `shot.py blender`; not run directly.

    blender -b --factory-startup --python blender_shot.py -- --scene S.py --frames DIR
            --seconds 5 --fps 24 --width 1920 --height 1080 [--render eevee|cycles]
            [--samples 64] [--seed 7]

It starts from an empty file, sets the shot's frame range (1 to seconds x fps), size and
frame rate, then runs the scene script, which builds the set, lights, camera and animation
in bpy.context.scene and may read scene.frame_start / frame_end to place its keyframes.
Then it renders the frames as PNGs into DIR, skipping frames already there, so a render
that was stopped carries on where it left off. shot.py makes the MP4 from the frames.
"""

import argparse
import os
import random
import runpy
import sys

import bpy


def args():
    p = argparse.ArgumentParser()
    p.add_argument("--scene", required=True)
    p.add_argument("--frames", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--render", choices=["eevee", "cycles"], default="eevee")
    p.add_argument("--samples", type=int)
    p.add_argument("--seed", type=int)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def engine_id(name):
    """The engine's id in this Blender (EEVEE was BLENDER_EEVEE_NEXT in 4.2-4.x)."""
    have = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    want = ["CYCLES"] if name == "cycles" else ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"]
    for e in want:
        if e in have:
            return e
    raise SystemExit(f"this Blender has no {name} engine ({', '.join(sorted(have))})")


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            for d in prefs.devices:
                d.use = True
            return kind
    return None


def frame_range(scene, a):
    scene.render.fps, scene.render.fps_base = a.fps, 1.0
    scene.frame_start, scene.frame_end = 1, max(1, round(a.seconds * a.fps))


def main():
    a = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    frame_range(scene, a)
    scene.render.resolution_x, scene.render.resolution_y = a.width, a.height
    if a.seed is not None:
        random.seed(a.seed)
    runpy.run_path(os.path.abspath(a.scene), run_name="__main__")
    scene = bpy.context.scene
    if scene.camera is None:
        cams = [o for o in scene.objects if o.type == "CAMERA"]
        if not cams:
            raise SystemExit("the scene script made no camera")
        scene.camera = cams[0]
    r = scene.render
    frame_range(scene, a)  # the shot's length wins over anything the script set
    r.resolution_x, r.resolution_y, r.resolution_percentage = a.width, a.height, 100
    r.engine = engine_id(a.render)
    if a.render == "cycles":
        scene.cycles.device = "GPU" if use_gpu() else "CPU"
        if a.samples:
            scene.cycles.samples = a.samples
        if a.seed is not None:
            scene.cycles.seed = a.seed
    elif a.samples:
        scene.eevee.taa_render_samples = a.samples
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.filepath = os.path.join(os.path.abspath(a.frames), "f_")
    r.use_file_extension = True
    r.use_overwrite = False  # frames already rendered are kept, so a rerun resumes
    r.use_placeholder = False
    print(f"EMPIRE render {r.engine} {a.width}x{a.height} frames {scene.frame_start}-{scene.frame_end}", flush=True)
    bpy.ops.render.render(animation=True)
    print("EMPIRE done", flush=True)


try:
    main()
except SystemExit as e:
    print(f"EMPIRE error: {e}", flush=True)
    sys.exit(3)
