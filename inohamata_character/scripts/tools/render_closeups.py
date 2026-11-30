"""Render the 3x3 orthographic close-up board used to verify the three reported defects.

Run with:  /tmp/run_bpy.sh inohamata_character/scripts/tools/render_closeups.py

Tiles (row-major):
  1. hair, front 3/4      2. hair, back        3. hair, top-back 3/4
  4. shoulder, front 3/4  5. shoulder, front   6. shoulder, back
  7. legs, front          8. legs, side        9. legs, back
"""
import math
import sys

import bpy
from PIL import Image

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu

ROOT = "/home/user/orbit-social/inohamata_character"
bpy.ops.wm.open_mainfile(filepath=f"{ROOT}/exports/inohamata_shinobi.blend")

scene = bpy.context.scene
mu.ensure_studio_lights(scene)
ref = bpy.data.collections.get("Reference")
for o in ref.objects:
    if o.type == "MESH":
        o.hide_render = True

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 28
scene.cycles.use_denoising = False
scene.render.film_transparent = True
scene.render.resolution_x = 520
scene.render.resolution_y = 520


def shoot(name, loc, rot, scale):
    cam_data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, cam_data)
    ref.objects.link(cam)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = scale
    cam.location = loc
    cam.rotation_euler = tuple(math.radians(a) for a in rot)
    scene.camera = cam
    scene.render.filepath = f"/tmp/work/cu_{name}.png"
    bpy.ops.render.render(write_still=True)
    return Image.open(scene.render.filepath).convert("RGBA")


SHOTS = [
    ("h_front", (1.55, -1.95, 1.66), (84, 0, 38), 0.42),
    ("h_side", (2.20, 0.10, 1.66), (86, 0, 92), 0.42),
    ("h_back", (0.0, 2.40, 1.68), (88, 0, 180), 0.42),
    ("s_34", (1.90, -1.60, 1.33), (90, 0, 50), 0.60),
    ("s_front", (0.0, -2.60, 1.30), (90, 0, 0), 0.60),
    ("s_back", (0.0, 2.60, 1.30), (90, 0, 180), 0.60),
    ("l_front", (0.0, -2.50, 0.44), (90, 0, 0), 0.62),
    ("l_side", (2.30, -0.35, 0.40), (88, 0, 100), 0.62),
    ("l_back", (0.0, 2.50, 0.44), (90, 0, 180), 0.62),
]

imgs = [shoot(*s) for s in SHOTS]
w, h = imgs[0].size
board = Image.new("RGB", (w * 3, h * 3), (40, 42, 48))
for i, im in enumerate(imgs):
    bg = Image.new("RGBA", im.size, (40, 42, 48, 255))
    board.paste(Image.alpha_composite(bg, im).convert("RGB"), ((i % 3) * w, (i // 3) * h))
board.save(f"{ROOT}/renders/phase7_closeup_board.png")
print("saved", board.size)
