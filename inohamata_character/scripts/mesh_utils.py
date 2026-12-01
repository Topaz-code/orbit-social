"""
Shared geometry, UV, material, normal/shading, and orthographic checkpoint render utilities
for the Inohamata Chronicles low-poly 3D character build.
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

ROOT = "/home/user/orbit-social/inohamata_character"
REF_DIR = f"{ROOT}/references"
RENDER_DIR = f"{ROOT}/renders"
TEX_DIR = f"{ROOT}/textures"
EXPORT_DIR = f"{ROOT}/exports"

# Exact Reference Alignment Metadata (must match Phase 1)
PX_PER_M = 822.0 / 1.74
REF_WORLD_W = 480.0 / PX_PER_M
REF_WORLD_H = 920.0 / PX_PER_M
REF_CENTER_Z = (936.0 - 524.0) / PX_PER_M


def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_str, alpha=1.0):
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


PALETTE_HEX = {
    "Mat_Skin":       "#E2A982",
    "Mat_Hair":       "#171B18",
    "Mat_Eyes":       "#8FAF6B",
    "Mat_Tunic":      "#4C5A36",
    "Mat_DarkCloth":  "#26262B",
    "Mat_CapeScarf":  "#3A3A40",
    "Mat_Leather":    "#7A4A2A",
    "Mat_Bandages":   "#D9D0BA",
}


def ensure_materials():
    """
    Create or return the 8 shared character materials (maximum 8 materials per spec).
    Metal buckles share Mat_Leather / atlas UV region so total materials never exceed 8.
    """
    mats = {}
    for name, hx in PALETTE_HEX.items():
        mat = bpy.data.materials.get(name)
        if mat is None:
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            nt = mat.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = hex_to_rgba(hx)
                bsdf.inputs["Roughness"].default_value = 0.78
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.25
        mats[name] = mat
    return mats


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def remove_object_if_exists(name):
    obj = bpy.data.objects.get(name)
    if obj is not None:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and data.users == 0:
            bpy.data.meshes.remove(data)


def create_mesh_object(name, bm, col_name, mat=None, auto_smooth_deg=None):
    """
    Finalize a bmesh into a clean Blender Mesh Object:
    - Recalculate normals outward
    - Assign UVMap if not present
    - Set flat shading OR auto-smooth angle (for face & limbs only, per spec)
    """
    remove_object_if_exists(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if not bm.loops.layers.uv:
        bm.loops.layers.uv.new("UVMap")

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    mesh.update()

    if auto_smooth_deg is None:
        # Flat shading with hard silhouettes
        for poly in mesh.polygons:
            poly.use_smooth = False
    else:
        # Smooth with sharp edges above auto_smooth_deg (Blender 4.2 native sharp_edge attribute)
        for poly in mesh.polygons:
            poly.use_smooth = True
        thresh = math.radians(auto_smooth_deg)
        bm_sharp = bmesh.new()
        bm_sharp.from_mesh(mesh)
        for edge in bm_sharp.edges:
            if len(edge.link_faces) == 2:
                ang = edge.calc_face_angle(0.0)
                edge.smooth = (ang <= thresh)
            else:
                edge.smooth = False
        bm_sharp.to_mesh(mesh)
        bm_sharp.free()
        mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    col = get_or_create_collection(col_name)
    col.objects.link(obj)
    return obj


def loft_rings(bm, rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.0, 0.0, 1.0, 1.0)):
    """
    Connect a list of equal-count vertex-coordinate rings into clean quad loops.
    Returns (verts_grid, created_faces).
    """
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_rect
    n_rings = len(rings)
    n_pts = len(rings[0])
    v_grid = []
    for r in rings:
        assert len(r) == n_pts, f"Ring vertex mismatch: {len(r)} != {n_pts}"
        v_grid.append([bm.verts.new( Vector(p) ) for p in r])

    faces = []
    seg_count = n_pts if closed_ring else (n_pts - 1)
    for ri in range(n_rings - 1):
        tv0 = v0 + (v1 - v0) * (ri / max(1, n_rings - 1))
        tv1 = v0 + (v1 - v0) * ((ri + 1) / max(1, n_rings - 1))
        for pi in range(seg_count):
            npi = (pi + 1) % n_pts
            tu0 = u0 + (u1 - u0) * (pi / max(1, seg_count))
            tu1 = u0 + (u1 - u0) * ((pi + 1) / max(1, seg_count))
            try:
                f = bm.faces.new((v_grid[ri][pi], v_grid[ri][npi], v_grid[ri+1][npi], v_grid[ri+1][pi]))
                uvs = [(tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1)]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
                faces.append(f)
            except ValueError:
                pass

    if cap_start and closed_ring:
        faces.extend(_cap_ring_quads(bm, v_grid[0][::-1], uv_layer, (0.5*(u0+u1), v0)))
    if cap_end and closed_ring:
        faces.extend(_cap_ring_quads(bm, v_grid[-1], uv_layer, (0.5*(u0+u1), v1)))

    return v_grid, faces


def _cap_ring_quads(bm, ring_verts, uv_layer, center_uv):
    """Cap an even-numbered ring using clean quads/tris without n-gons."""
    n = len(ring_verts)
    faces = []
    if n == 4:
        f = bm.faces.new(ring_verts)
        for l in f.loops:
            l[uv_layer].uv = center_uv
        return [f]
    center = sum((v.co for v in ring_verts), Vector((0, 0, 0))) / n
    cv = bm.verts.new(center)
    i = 0
    while i < n:
        if i + 2 <= n - 1:
            v0 = ring_verts[i]
            v1 = ring_verts[i + 1]
            v2 = ring_verts[(i + 2) % n]
            f = bm.faces.new((cv, v0, v1, v2))
            for l in f.loops:
                l[uv_layer].uv = center_uv
            faces.append(f)
            i += 2
        else:
            v0 = ring_verts[i]
            v1 = ring_verts[(i + 1) % n]
            f = bm.faces.new((cv, v0, v1))
            for l in f.loops:
                l[uv_layer].uv = center_uv
            faces.append(f)
            i += 1
    return faces


def ellipse_ring(cx, cy, cz, rx, ry, n=8, phase=0.0, rot_euler=(0.0, 0.0, 0.0), front_scale=1.0, back_scale=1.0):
    """
    Generate an n-point ring centered at (cx, cy, cz), optionally tilted by rot_euler (radians).
    Angles start at +X and wind counter-clockwise when viewed from +Z so lofting upwards points normals outward.
    """
    rot = Euler(rot_euler, 'XYZ').to_matrix()
    pts = []
    for i in range(n):
        ang = phase + 2.0 * math.pi * (i / n)
        x = math.cos(ang) * rx
        y = math.sin(ang) * ry
        if y < 0:
            y *= front_scale
        else:
            y *= back_scale
        p = rot @ Vector((x, y, 0.0)) + Vector((cx, cy, cz))
        pts.append(p)
    return pts


def ensure_studio_lights(scene):
    light_col = get_or_create_collection("Reference")
    specs = [
        ("Key_Sun",  'SUN', 2.6, (35.0, -20.0, 25.0), (1.0, 0.98, 0.94)),
        ("Fill_Sun", 'SUN', 1.1, (55.0, 30.0, -140.0), (0.85, 0.90, 1.0)),
        ("Back_Sun", 'SUN', 1.3, (45.0, 0.0, 165.0), (0.95, 0.95, 1.0)),
    ]
    for name, ltype, energy, rot_deg, col in specs:
        if bpy.data.objects.get(name) is None:
            ld = bpy.data.lights.new(name, type=ltype)
            ld.energy = energy
            ld.color = col
            ld.angle = math.radians(18.0)
            lo = bpy.data.objects.new(name, ld)
            lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
            light_col.objects.link(lo)

    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.35, 0.34, 0.33, 1.0)
        bg.inputs[1].default_value = 0.85


def count_scene_triangles(exclude_collections=("Reference", "Armature")):
    excluded_objs = set()
    for cname in exclude_collections:
        c = bpy.data.collections.get(cname)
        if c:
            for o in c.all_objects:
                excluded_objs.add(o.name)

    report = {}
    total_tris = 0
    total_verts = 0
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.name in excluded_objs:
            continue
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        verts = len(obj.data.vertices)
        cols = [c.name for c in obj.users_collection]
        cname = cols[0] if cols else "Root"
        report.setdefault(cname, []).append((obj.name, verts, tris))
        total_tris += tris
        total_verts += verts
    return total_verts, total_tris, report


def render_ortho_checkpoint(phase_title, out_filename, samples=16, overlay_alpha=0.58):
    """
    Render transparent Front, Side, and Back orthographic views of the 3D model,
    composite both:
      - Top row: Clean 3D renders on neutral dark studio backdrop
      - Bottom row: Exact orthographic overlay on top of the aligned character sheet turnarounds
    so silhouette, joint heights, and details can be visually verified pixel-for-pixel.
    """
    scene = bpy.context.scene
    ensure_studio_lights(scene)

    # Hide any guide meshes in Reference collection
    ref_col = bpy.data.collections.get("Reference")
    if ref_col:
        for o in ref_col.objects:
            if o.type == 'MESH':
                o.hide_render = True

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 480
    scene.render.resolution_y = 920
    scene.render.film_transparent = True

    # Ensure cameras match exact reference crop framing (world_h = REF_WORLD_H, center_z = REF_CENTER_Z)
    cam_specs = [
        ("Front", "Cam_Front", f"{REF_DIR}/ref_front.png", (0.0, -2.5, REF_CENTER_Z), (90.0, 0.0, 0.0)),
        ("Side",  "Cam_Side",  f"{REF_DIR}/ref_side.png",  (2.5,  0.0, REF_CENTER_Z), (90.0, 0.0, 90.0)),
        ("Back",  "Cam_Back",  f"{REF_DIR}/ref_back.png",  (0.0,  2.5, REF_CENTER_Z), (90.0, 0.0, 180.0)),
    ]

    clean_panels = []
    overlay_panels = []

    for label, cam_name, ref_path, loc, rot_deg in cam_specs:
        cam_obj = bpy.data.objects.get(cam_name)
        if cam_obj is None:
            cd = bpy.data.cameras.new(cam_name)
            cam_obj = bpy.data.objects.new(cam_name, cd)
            get_or_create_collection("Reference").objects.link(cam_obj)
        cam_obj.data.type = 'ORTHO'
        cam_obj.data.ortho_scale = REF_WORLD_H
        cam_obj.data.sensor_fit = 'VERTICAL'
        cam_obj.location = loc
        cam_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)

        scene.camera = cam_obj
        tmp_png = f"/tmp/render_{cam_name}.png"
        scene.render.filepath = tmp_png
        bpy.ops.render.render(write_still=True)

        fg = Image.open(tmp_png).convert("RGBA")
        ref_im = Image.open(ref_path).convert("RGBA")

        # 1. Clean studio panel
        studio_bg = Image.new("RGBA", fg.size, (44, 46, 52, 255))
        clean = Image.alpha_composite(studio_bg, fg).convert("RGB")
        d1 = ImageDraw.Draw(clean)
        d1.rectangle([(8, 8), (235, 34)], fill=(22, 22, 26))
        d1.text((14, 14), f"{phase_title} - {label} (3D)", fill=(235, 235, 240))
        clean_panels.append(clean)

        # 2. Semi-transparent overlay over aligned reference
        fg_semi = fg.copy()
        r, g, b, a = fg_semi.split()
        a_scaled = a.point(lambda p: int(p * overlay_alpha))
        fg_semi = Image.merge("RGBA", (r, g, b, a_scaled))
        over = Image.alpha_composite(ref_im, fg_semi).convert("RGB")
        # Also draw bright cyan silhouette contour of the 3D render so silhouette accuracy is unmistakable!
        alpha_np = np.array(a) > 96
        edge = alpha_np ^ (
            np.roll(alpha_np, 1, 0) & np.roll(alpha_np, -1, 0) &
            np.roll(alpha_np, 1, 1) & np.roll(alpha_np, -1, 1)
        )
        over_np = np.array(over)
        over_np[edge] = [0, 235, 255]
        over = Image.fromarray(over_np)
        d2 = ImageDraw.Draw(over)
        d2.rectangle([(8, 8), (285, 34)], fill=(22, 22, 26))
        d2.text((14, 14), f"{label} Overlay + Cyan 3D Silhouette", fill=(90, 235, 255))
        overlay_panels.append(over)

    pw, ph = clean_panels[0].size
    total_verts, total_tris, _ = count_scene_triangles()

    # Combine side-by-side: [Front 3D | Front Overlay | Side 3D | Side Overlay | Back 3D | Back Overlay]
    # Wait: 6 x 480 = 2880 wide, or 2 rows of 3 (1440 x 1840) — let's check aspect ratio:
    # 3 columns x 2 rows is 1440 x 1880, super crisp and easy to inspect! Or 6 columns if scaled slightly.
    # Actually 3 columns x 2 rows (1440 x 1880) keeps full 1:1 pixel clarity! Let's make 3 cols x 2 rows:
    header_h = 44
    sheet = Image.new("RGB", (pw * 3, ph * 2 + header_h), (24, 24, 28))
    dh = ImageDraw.Draw(sheet)
    dh.text(
        (16, 14),
        f"{phase_title}  |  Scene Mesh Stats: {total_verts:,} verts, {total_tris:,} triangles (target final budget: 6,000-9,000 tris)",
        fill=(245, 230, 180)
    )
    for i in range(3):
        sheet.paste(clean_panels[i], (i * pw, header_h))
        sheet.paste(overlay_panels[i], (i * pw, header_h + ph))

    out_path = f"{RENDER_DIR}/{out_filename}"
    sheet.save(out_path)
    print(f"Saved checkpoint sheet: {out_path} ({total_tris} tris)")
    return out_path, total_verts, total_tris
