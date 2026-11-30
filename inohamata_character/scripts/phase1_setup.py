"""
Phase 1 - Setup: reference images, metric scale (1.74 m), A-pose guide, collections
(Body, Hair, Cape, Clothing, Props, Armature), and aligned orthographic render checkpoint.
"""
import os
import sys
import math
import numpy as np
from PIL import Image, ImageDraw
import bpy
import bmesh
from mathutils import Vector, Euler

ROOT = "/home/user/orbit-social/inohamata_character"
REF_DIR = f"{ROOT}/references"
RENDER_DIR = f"{ROOT}/renders"
TEX_DIR = f"{ROOT}/textures"
EXPORT_DIR = f"{ROOT}/exports"

for d in (REF_DIR, RENDER_DIR, TEX_DIR, EXPORT_DIR):
    os.makedirs(d, exist_ok=True)


def prepare_reference_crops():
    """
    Crop Front, Side, and Back turnaround views from character_sheet.png with
    identical vertical span and centered character axes so feet (Z=0.0 m) and
    head crown/hair (Z=1.74 m / 1.795 m) align across all orthographic viewports.
    """
    sheet = Image.open(f"{REF_DIR}/character_sheet.png").convert("RGBA")
    W, H = sheet.size  # 1536 x 1024

    # Measured pixel landmarks on sheet:
    # Hair spike top: y = 96
    # Skull crown:    y = 114  -> Z = 1.74 m
    # Sole bottom:    y = 934  -> Z = 0.00 m (back standing heels; front/side perspective toes slightly lower at ~940, average standing plane = 936)
    # Scale: (936 - 114) = 822 px = 1.74 m  =>  472.4138 px / meter (1 px = 2.1168 mm)
    # Let's make uniform 500 x 920 px crops:
    # y_top = 64, y_bot = 984 (height = 920 px = 1.9474 m)
    # Z=0.00 m (y=936) is 48 px above bottom edge (fraction 48/920 = 0.052174 from bottom)
    # Center of image (y = 524) corresponds to Z = (936 - 524) / 472.4138 = 0.87212 m.
    y0, y1 = 64, 984
    crop_h = y1 - y0  # 920 px
    half_w = 240      # width = 480 px -> 480 / 472.4138 = 1.01606 m

    # Character centerlines & per-view clean crop windows [vx0, vx1] to mask adjacent figures:
    # Front: nose/chin/knot/crotch centerline x = 281, figure spans [125, 495]
    # Side:  ear/hip/ankle plumb line x = 588, figure spans [496, 712]
    # Back:  spine/head/heels centerline x = 838, figure spans [712, 982]
    centers = {
        "ref_front.png": (281, 132, 495),
        "ref_side.png":  (588, 496, 712),
        "ref_back.png":  (849, 725, 982),
    }

    parchment_rgba = (215, 189, 155, 255)
    for fname, (cx, vx0, vx1) in centers.items():
        canvas = Image.new("RGBA", (half_w * 2, crop_h), parchment_rgba)
        sx0 = max(vx0, cx - half_w)
        sx1 = min(vx1, cx + half_w)
        sub = sheet.crop((sx0, y0, sx1, y1))
        dx0 = sx0 - (cx - half_w)
        canvas.paste(sub, (dx0, 0))
        canvas.save(f"{REF_DIR}/{fname}")

    return {
        "px_per_m": 822.0 / 1.74,
        "crop_w_px": half_w * 2,
        "crop_h_px": crop_h,
        "world_w_m": (half_w * 2) / (822.0 / 1.74),
        "world_h_m": crop_h / (822.0 / 1.74),
        "center_z_m": (936.0 - (y0 + y1) * 0.5) / (822.0 / 1.74),
    }


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'METERS'
    return scene


def create_collections(scene):
    root_col = scene.collection
    names = ["Reference", "Body", "Hair", "Cape", "Clothing", "Props", "Armature"]
    cols = {}
    for name in names:
        c = bpy.data.collections.new(name)
        root_col.children.link(c)
        cols[name] = c
    return cols


def create_reference_empties(cols, meta):
    """
    Create Blender Background Reference Image Empties aligned to:
    - Front Ortho (Numpad 1, looking from -Y toward +Y): image in XZ plane
    - Right Side Ortho (Numpad 3, looking from +X toward -X): character faces -Y (left in Numpad 3!),
      WAIT: In Numpad 1 (Front), character faces -Y (towards viewer).
      In Numpad 3 (Right Ortho, camera at +X looking toward -X):
        +Y is to the RIGHT, -Y is to the LEFT, +Z is UP!
        In our Side reference drawing, the character faces LEFT!
        That matches Numpad 3 (-Y is LEFT) 100% naturally without even flipping!
    - Back Ortho (Ctrl+Numpad 1, camera at +Y looking toward -Y):
        -X is to the RIGHT, +X is to the LEFT.
    """
    ref_col = cols["Reference"]
    world_h = meta["world_h_m"]
    cz = meta["center_z_m"]

    specs = [
        # (name, filename, location, rotation_euler_deg)
        ("Ref_Front", "ref_front.png", (0.0, 0.55, cz), (90.0, 0.0, 0.0)),
        ("Ref_Side",  "ref_side.png",  (-0.55, 0.0, cz), (90.0, 0.0, 90.0)),
        ("Ref_Back",  "ref_back.png",  (0.0, -0.55, cz), (90.0, 0.0, 180.0)),
    ]

    for name, fname, loc, rot_deg in specs:
        img = bpy.data.images.load(f"{REF_DIR}/{fname}", check_existing=True)
        emp = bpy.data.objects.new(name, None)
        emp.empty_display_type = 'IMAGE'
        emp.data = img
        # empty_display_size sets the longest dimension (height = 920 px > width = 480 px)
        emp.empty_display_size = world_h
        emp.empty_image_depth = 'BACK'
        emp.empty_image_side = 'DOUBLE_SIDED'
        emp.color = (1.0, 1.0, 1.0, 0.65)
        emp.use_empty_image_alpha = True
        emp.location = loc
        emp.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        ref_col.objects.link(emp)


def make_emissive_mat(name, rgba):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_plane_card(name, img_path, world_w, world_h, loc, rot_deg, col):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    hw, hh = world_w * 0.5, world_h * 0.5
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new(( hw, -hh, 0.0))
    v2 = bm.verts.new(( hw,  hh, 0.0))
    v3 = bm.verts.new((-hw,  hh, 0.0))
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    mat = bpy.data.materials.new(name + "_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path, check_existing=True)
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def create_apose_and_scale_guide(cols):
    """
    Build a thin 3D scale & A-pose guide mesh (in Reference collection, excluded from final export)
    showing:
    - Ground line Z = 0.00 m
    - Top of head Z = 1.74 m
    - Key anatomical heights (chin 1.505m, shoulder 1.425m, waist/belt 1.055m, crotch 0.855m, knee 0.49m, ankle 0.11m)
    - Neutral A-pose arm guide (~32 degrees from vertical torso)
    """
    ref_col = cols["Reference"]
    bm = bmesh.new()

    def add_bar(p0, p1, r=0.0035):
        v0 = Vector(p0)
        v1 = Vector(p1)
        vec = v1 - v0
        length = vec.length
        if length < 1e-6:
            return
        # Create a 4-sided thin bar
        up = Vector((0, 1, 0)) if abs(vec.normalized().y) < 0.9 else Vector((1, 0, 0))
        s1 = vec.cross(up).normalized() * r
        s2 = vec.cross(s1).normalized() * r
        verts0 = [bm.verts.new(v0 + s1), bm.verts.new(v0 + s2), bm.verts.new(v0 - s1), bm.verts.new(v0 - s2)]
        verts1 = [bm.verts.new(v1 + s1), bm.verts.new(v1 + s2), bm.verts.new(v1 - s1), bm.verts.new(v1 - s2)]
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((verts0[i], verts0[ni], verts1[ni], verts1[i]))

    # Horizontal measurement bars (visible in front/back/side)
    heights = [0.0, 0.49, 0.855, 1.055, 1.425, 1.505, 1.74]
    for z in heights:
        w = 0.45 if z in (0.0, 1.74) else 0.26
        r = 0.0045 if z in (0.0, 1.74) else 0.0025
        add_bar((-w, 0, z), (w, 0, z), r=r)
        add_bar((0, -w, z), (0, w, z), r=r)

    # Center vertical axis (0 to 1.74m)
    add_bar((0, 0, 0.0), (0, 0, 1.74), r=0.003)

    # Neutral A-pose skeleton guide (32 deg arm angle from vertical)
    shoulder_z = 1.425
    shoulder_x = 0.165
    arm_len = 0.54  # shoulder to wrist/knuckles ~0.54m
    angle = math.radians(32.0)
    for sign in (-1.0, 1.0):
        sx = sign * shoulder_x
        wx = sx + sign * math.sin(angle) * arm_len
        wz = shoulder_z - math.cos(angle) * arm_len
        add_bar((sx, 0, shoulder_z), (wx, 0, wz), r=0.0045)
        # Leg guide
        hx = sign * 0.095
        ax = sign * 0.135
        add_bar((hx, 0, 0.88), (ax, 0, 0.08), r=0.004)

    mesh = bpy.data.meshes.new("APose_Scale_Guide_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    guide_obj = bpy.data.objects.new("APose_Scale_Guide", mesh)
    guide_obj.data.materials.append(make_emissive_mat("Guide_Cyan", (0.05, 0.82, 0.95, 1.0)))
    ref_col.objects.link(guide_obj)
    return guide_obj


def setup_ortho_cameras(cols):
    ref_col = cols["Reference"]
    cams = {}
    # Ortho scale = height of vertical view when sensor_fit = 'VERTICAL'
    # Let's frame Z from -0.10 to 1.88 -> height = 1.98 m, center Z = 0.89 m
    specs = [
        ("Cam_Front", (0.0, -2.5, 0.89), (90.0, 0.0, 0.0)),
        ("Cam_Side",  (2.5,  0.0, 0.89), (90.0, 0.0, 90.0)),
        ("Cam_Back",  (0.0,  2.5, 0.89), (90.0, 0.0, 180.0)),
    ]
    for name, loc, rot_deg in specs:
        cam_data = bpy.data.cameras.new(name)
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = 1.98
        cam_data.sensor_fit = 'VERTICAL'
        cam_obj = bpy.data.objects.new(name, cam_data)
        cam_obj.location = loc
        cam_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        ref_col.objects.link(cam_obj)
        cams[name] = cam_obj
    return cams


def render_phase1_checkpoint(scene, cols, cams, meta):
    """
    Render Front, Side, and Back orthographic views with background reference cards + 1.74m A-pose guide
    to verify reference alignment across all 3 views.
    """
    ref_col = cols["Reference"]
    # Temporary renderable background cards at exact same positions as the Empty reference images
    cards = [
        make_plane_card("Card_Front", f"{REF_DIR}/ref_front.png", meta["world_w_m"], meta["world_h_m"],
                        (0.0, 0.60, meta["center_z_m"]), (90.0, 0.0, 0.0), ref_col),
        make_plane_card("Card_Side",  f"{REF_DIR}/ref_side.png",  meta["world_w_m"], meta["world_h_m"],
                        (-0.60, 0.0, meta["center_z_m"]), (90.0, 0.0, 90.0), ref_col),
        make_plane_card("Card_Back",  f"{REF_DIR}/ref_back.png",  meta["world_w_m"], meta["world_h_m"],
                        (0.0, -0.60, meta["center_z_m"]), (90.0, 0.0, 180.0), ref_col),
    ]

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 8
    scene.render.resolution_x = 520
    scene.render.resolution_y = 960
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.72, 0.62, 0.50, 1.0)

    rendered_imgs = []
    view_pairs = [
        ("Front (Numpad 1)", "Cam_Front", cards[0]),
        ("Side (Numpad 3)",  "Cam_Side",  cards[1]),
        ("Back (Ctrl+1)",    "Cam_Back",  cards[2]),
    ]
    for label, cam_name, active_card in view_pairs:
        for c in cards:
            c.hide_render = (c != active_card)
        scene.camera = cams[cam_name]
        out_path = f"/tmp/p1_{cam_name}.png"
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        im = Image.open(out_path).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([(8, 8), (275, 54)], fill=(25, 25, 28))
        draw.text((16, 14), f"PHASE 1: {label}", fill=(240, 230, 210))
        draw.text((16, 32), "Z=0.00m (feet) to Z=1.74m (crown)", fill=(80, 220, 250))
        rendered_imgs.append(im)

    # Remove temporary render cards so Empties remain clean in the .blend file
    for c in cards:
        m = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(m)

    # Stitch side-by-side comparison sheet
    total_w = sum(i.width for i in rendered_imgs)
    h = rendered_imgs[0].height
    comp = Image.new("RGB", (total_w, h), (30, 30, 34))
    x = 0
    for im in rendered_imgs:
        comp.paste(im, (x, 0))
        x += im.width
    # Draw continuous horizontal verification lines across all 3 views!
    draw = ImageDraw.Draw(comp)
    # Camera centers Z=0.89m with ortho_scale=1.98m over 960px:
    # py(z) = 480 - (z - 0.89) / 1.98 * 960
    for z, name, col in [
        (1.74, "1.74m Crown", (255, 70, 70)),
        (1.505, "1.505m Chin", (255, 180, 60)),
        (1.425, "1.425m Shoulder", (255, 180, 60)),
        (1.055, "1.055m Waist/Belt", (255, 180, 60)),
        (0.855, "0.855m Crotch", (255, 180, 60)),
        (0.49, "0.49m Knee", (255, 180, 60)),
        (0.00, "0.00m Ground/Soles", (255, 70, 70)),
    ]:
        py = int(round(480.0 - ((z - 0.89) / 1.98) * 960.0))
        draw.line([(0, py), (total_w, py)], fill=col, width=2 if z in (0.0, 1.74) else 1)
        draw.rectangle([(total_w - 155, py - 14), (total_w - 4, py - 1)], fill=(25, 25, 28))
        draw.text((total_w - 150, py - 13), name, fill=col)

    out_sheet = f"{RENDER_DIR}/phase1_checkpoint_references.png"
    comp.save(out_sheet)
    print("Saved Phase 1 checkpoint:", out_sheet)


if __name__ == "__main__":
    meta = prepare_reference_crops()
    print("Reference alignment metadata:", meta)
    scene = reset_scene()
    cols = create_collections(scene)
    create_reference_empties(cols, meta)
    guide = create_apose_and_scale_guide(cols)
    cams = setup_ortho_cameras(cols)
    render_phase1_checkpoint(scene, cols, cams, meta)
    guide.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=f"{EXPORT_DIR}/inohamata_phase1.blend")
    print("Phase 1 complete!")
    sys.stdout.flush()
    os._exit(0)
