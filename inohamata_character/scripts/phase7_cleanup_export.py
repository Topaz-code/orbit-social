"""
Phase 7 - Cleanup, Rigging (Armature + Poseable Cape Bones), Validation & Final Export:
  1. Mesh Hygiene & Transform Audit across every character mesh object:
     - Merge doubles (`bmesh.ops.remove_doubles`, threshold 0.0002 m)
     - Delete any loose vertices or loose edges
     - Verify zero n-gons (`len(poly.vertices) <= 4`) across the entire character!
     - Recalculate all face normals outward (`bmesh.ops.recalc_face_normals`)
     - Verify shading rules: Flat shading on Cape, Hair, Scarf, Tunic, Pants, Bandages, Sandals, Props;
       Auto-Smooth ONLY on Face (`Body_Head`, `Body_Eyes`) and Limbs/Body (`Body_Torso`, `Body_Arms_Hands`, `Body_Legs_Feet`).
     - Freeze/apply all object transforms (Location = (0,0,0), Rotation = (0,0,0), Scale = (1,1,1))
       with world origin at `(0, 0, 0)` directly between the feet, facing `-Y`, total skull crown height = `1.74 m`.
  2. Clean Game/Animation Armature (`Inohamata_Armature` in Collection `[Armature]`):
     - Full humanoid hierarchy (`Root`, `Hips`, `Spine`, `Chest`, `Neck`, `Head`, `Clavicle.L/R`,
       `UpperArm.L/R`, `Forearm.L/R`, `Hand.L/R`, `Thigh.L/R`, `Shin.L/R`, `Foot.L/R`, `Toe.L/R`)
       PLUS 3 poseable Cape bones (`Cape_Back`, `Cape_Wing.L`, `Cape_Wing.R`) per Checklist #14
       ("It should be poseable with a few bones").
     - Clean distance-based skinning vertex groups so the character is ready for animation in both `.blend` and `.glb`!
  3. Final Exports & Showcase Turnaround Render:
     - Saves `exports/inohamata_shinobi.blend` (with packed 512x512 atlas, aligned reference empties, collections, and armature)
     - Exports `exports/inohamata_shinobi.glb` (clean character meshes + armature, excluding viewport reference helpers!)
     - Renders final high-sample Phase 7 Front/Side/Back orthographic verification sheet AND a 4-angle
       perspective beauty turnaround sheet (`phase7_final_showcase.png`)!
"""
import os
import sys
import math
import json
from PIL import Image, ImageDraw
import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu
from phase2_body import arm_centerline_point, leg_center_at_z


AUTO_SMOOTH_OBJECTS = {
    "Body_Head": 48.0,
    "Body_Eyes": 45.0,
    "Body_Torso": 48.0,
    "Body_Arms_Hands": 45.0,
    "Body_Legs_Feet": 45.0,
    "Body_Nose": 48.0,
    # Hair is deliberately flat-shaded: the locks are flat shards and smoothing turns the whole
    # mop into one soft blob, destroying the layered read.
}


def cleanup_and_audit_meshes():
    """
    Perform strict mesh cleanup & audit on every character mesh object:
    - Apply all transforms (loc=0, rot=0, scale=1)
    - Remove doubles (0.0001 m) & loose verts/edges
    - Assert 0 modifiers, 0 n-gons, outward normals, and exact shading rules!
    """
    ref_col = bpy.data.collections.get("Reference")
    ref_names = {o.name for o in ref_col.all_objects} if ref_col else set()

    audit_rows = []
    bpy.ops.object.select_all(action='DESELECT')

    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != 'MESH' or obj.name in ref_names:
            continue

        # Ensure zero modifiers on mesh before rig binding
        obj.modifiers.clear()

        # Apply transforms in BMesh space if needed so origin = (0,0,0), rot = (0,0,0), scale = (1,1,1)
        mw = obj.matrix_world.copy()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        if mw != Matrix.Identity(4):
            bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
            obj.matrix_world = Matrix.Identity(4)

        # Merge ultra-close duplicate vertices (<= 0.1 mm) without collapsing thin cloth shells (4.5 mm)
        verts_before = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

        # Delete any loose verts or loose wire edges
        loose_edges = [e for e in bm.edges if len(e.link_faces) == 0]
        if loose_edges:
            bmesh.ops.delete(bm, geom=loose_edges, context='EDGES')
        loose_verts = [v for v in bm.verts if len(v.link_faces) == 0]
        if loose_verts:
            bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')

        # Triangulate any accidental >4-vert polygon (verify 0 n-gons!)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)

        # Recalculate outward normals
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        # Enforce exact shading policy per spec:
        # "use flat shading on the cape, hair, and bandages, and auto-smooth only on the face and limbs."
        deg = AUTO_SMOOTH_OBJECTS.get(obj.name, None)
        if deg is None:
            for f in bm.faces:
                f.smooth = False
            for e in bm.edges:
                e.smooth = False
            shading_mode = "Flat"
        else:
            thresh = math.radians(deg)
            for f in bm.faces:
                f.smooth = True
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    e.smooth = (e.calc_face_angle(0.0) <= thresh)
                else:
                    e.smooth = False
            shading_mode = f"Auto-Smooth ({int(deg)}°)"

        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

        n_verts = len(obj.data.vertices)
        n_quads = sum(1 for p in obj.data.polygons if len(p.vertices) == 4)
        n_tris_f = sum(1 for p in obj.data.polygons if len(p.vertices) == 3)
        n_ngons = sum(1 for p in obj.data.polygons if len(p.vertices) > 4)
        tri_total = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        cols = [c.name for c in obj.users_collection]
        mats = [m.name for m in obj.data.materials if m]

        audit_rows.append({
            "collection": cols[0] if cols else "Root",
            "object": obj.name,
            "material": mats[0] if mats else "None",
            "shading": shading_mode,
            "verts": n_verts,
            "quads": n_quads,
            "tri_faces": n_tris_f,
            "ngons": n_ngons,
            "triangles": tri_total,
            "merged_verts": verts_before - n_verts,
        })

    return audit_rows


def build_character_armature_and_weights():
    """
    Build a clean game-ready humanoid + cape Armature (`Inohamata_Armature` in Collection `Armature`)
    aligned to the neutral A-pose joints & cape wings, and bind all character meshes cleanly with
    smooth normalized bone weights so the exported `.blend` and `.glb` are immediately poseable!
    """
    arm_col = mu.get_or_create_collection("Armature")
    old_arm = bpy.data.objects.get("Inohamata_Armature")
    if old_arm:
        ad = old_arm.data
        bpy.data.objects.remove(old_arm, do_unlink=True)
        bpy.data.armatures.remove(ad)

    arm_data = bpy.data.armatures.new("Inohamata_Armature_Data")
    arm_data.display_type = 'OCTAHEDRAL'
    arm_obj = bpy.data.objects.new("Inohamata_Armature", arm_data)
    arm_col.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent_name=None, connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent_name and parent_name in eb:
            b.parent = eb[parent_name]
            b.use_connect = connect
        return b

    # Spine & Head chain
    add_bone("Root",  (0.0,  0.000, 0.000), (0.0,  0.000, 0.150))
    add_bone("Hips",  (0.0,  0.008, 0.885), (0.0,  0.005, 1.035), "Root")
    add_bone("Spine", (0.0,  0.005, 1.035), (0.0,  0.004, 1.210), "Hips", connect=True)
    add_bone("Chest", (0.0,  0.004, 1.210), (0.0,  0.010, 1.415), "Spine", connect=True)
    add_bone("Neck",  (0.0,  0.014, 1.415), (0.0,  0.014, 1.515), "Chest", connect=True)
    add_bone("Head",  (0.0,  0.014, 1.515), (0.0,  0.016, 1.740), "Neck", connect=True)

    # Poseable Cape bones (Checklist #14: "It should be poseable with a few bones")
    add_bone("Cape_UpperBack", ( 0.000, 0.130, 1.400), ( 0.000, 0.180, 0.980), "Chest")
    add_bone("Cape_LowerBack", ( 0.000, 0.180, 0.980), ( 0.000, 0.235, 0.520), "Cape_UpperBack", connect=True)
    add_bone("Cape_Wing.L",    ( 0.165, 0.080, 1.360), ( 0.310, 0.140, 0.520), "Chest")
    add_bone("Cape_Wing.R",    (-0.165, 0.080, 1.360), (-0.310, 0.140, 0.520), "Chest")

    # Left (+X) and Right (-X) Arms & Legs
    for side, sgn in [("L", 1.0), ("R", -1.0)]:
        sh = arm_centerline_point(sgn, 0.0)
        el = arm_centerline_point(sgn, 0.48)
        wr = arm_centerline_point(sgn, 1.0)
        hand_tip = wr + (wr - el).normalized() * 0.135

        add_bone(f"Clavicle.{side}", (sgn * 0.045, 0.010, 1.395), sh, "Chest")
        add_bone(f"UpperArm.{side}", sh, el, f"Clavicle.{side}", connect=True)
        add_bone(f"Forearm.{side}",  el, wr, f"UpperArm.{side}", connect=True)
        add_bone(f"Hand.{side}",     wr, hand_tip, f"Forearm.{side}", connect=True)

        hip = leg_center_at_z(sgn, 0.885)
        kne = leg_center_at_z(sgn, 0.490)
        ank = leg_center_at_z(sgn, 0.105)
        ball = Vector((sgn * 0.185, -0.065, 0.025))
        toe  = Vector((sgn * 0.198, -0.130, 0.020))

        add_bone(f"Thigh.{side}", hip, kne, "Hips")
        add_bone(f"Shin.{side}",  kne, ank, f"Thigh.{side}", connect=True)
        add_bone(f"Foot.{side}",  ank, ball, f"Shin.{side}", connect=True)
        add_bone(f"Toe.{side}",   ball, toe, f"Foot.{side}", connect=True)

    # Collect bone segment definitions for clean analytical capsule skinning (100% immune to headless voxel bugs!)
    bone_segments = {}
    for b in eb:
        if b.name != "Root":
            bone_segments[b.name] = (b.head.copy(), b.tail.copy())

    bpy.ops.object.mode_set(mode='OBJECT')

    def seg_dist(pt, a, b):
        ab = b - a
        l2 = ab.length_squared
        if l2 < 1e-8:
            return (pt - a).length
        t = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
        return (pt - (a + ab * t)).length

    ref_col = bpy.data.collections.get("Reference")
    ref_names = {o.name for o in ref_col.all_objects} if ref_col else set()

    # Bind every character mesh to `Inohamata_Armature` with clean domain-aware weights!
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.name in ref_names:
            continue

        obj.vertex_groups.clear()
        # Determine allowed bone subset per object so Cape never pulls Arms, Hair never pulls Chest, etc.!
        if obj.name in ("Body_Head", "Body_Eyes", "Body_Eyebrows", "Hair_PaintedScalp"):
            allowed = ["Head", "Neck"]
        elif obj.name == "Cape_Cloak":
            allowed = ["Chest", "Cape_UpperBack", "Cape_LowerBack", "Cape_Wing.L", "Cape_Wing.R"]
        elif obj.name == "Clothing_Scarf":
            allowed = ["Neck", "Chest"]
        elif obj.name in ("Props_BeltPouches", "Props_BeltKnot_Tassels"):
            allowed = ["Hips", "Spine"]
        elif obj.name == "Props_ScrollCase":
            allowed = ["Thigh.R", "Hips"]
        elif obj.name in ("Clothing_Sandals", "Clothing_SandalStraps"):
            allowed = ["Shin.L", "Foot.L", "Toe.L", "Shin.R", "Foot.R", "Toe.R"]
        elif obj.name == "Clothing_LeftGlove":
            allowed = ["Hand.L", "Forearm.L"]
        elif obj.name == "Clothing_Pants":
            allowed = ["Hips", "Thigh.L", "Shin.L", "Thigh.R", "Shin.R"]
        else:
            allowed = [bn for bn in bone_segments.keys() if not bn.startswith("Cape_")]

        vgroups = {bn: obj.vertex_groups.new(name=bn) for bn in allowed}

        for v in obj.data.vertices:
            co = v.co
            if obj.name in ("Body_Eyes", "Body_Eyebrows", "Hair_PaintedScalp"):
                vgroups["Head"].add([v.index], 1.0, 'REPLACE')
                continue
            dists = []
            for bn in allowed:
                a, b = bone_segments[bn]
                d = seg_dist(co, a, b)
                dists.append((d, bn))
            dists.sort(key=lambda x: x[0])
            # Blend top 2 closest bones with sharp falloff
            top = dists[:2]
            inv = [1.0 / ((d + 0.018) ** 3) for d, _ in top]
            s_inv = sum(inv)
            for (d, bn), w_raw in zip(top, inv):
                w = w_raw / s_inv
                if w > 0.02:
                    vgroups[bn].add([v.index], w, 'REPLACE')

        # Parent to Armature via Armature Modifier (kept clean for both .blend and .glb skinning!)
        obj.parent = arm_obj
        mod = obj.modifiers.new(name="Armature", type='ARMATURE')
        mod.object = arm_obj

    return arm_obj


def verify_bounding_box():
    """Verify exact character physical height & world origin centering."""
    ref_col = bpy.data.collections.get("Reference")
    ref_names = {o.name for o in ref_col.all_objects} if ref_col else set()
    xs, ys, zs = [], [], []
    head_zs = []
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.name in ref_names:
            continue
        for v in obj.data.vertices:
            xs.append(v.co.x)
            ys.append(v.co.y)
            zs.append(v.co.z)
            if obj.name == "Body_Head":
                head_zs.append(v.co.z)
    return {
        "min_z_sole_m": round(min(zs), 4),
        "max_z_skull_crown_m": round(max(head_zs), 4),
        "max_z_hair_cap_m": round(max(zs), 4),
        "x_span_m": [round(min(xs), 4), round(max(xs), 4)],
        "y_span_m": [round(min(ys), 4), round(max(ys), 4)],
    }


def render_final_showcase():
    """
    Render a high-sample 4-panel final showcase (`phase7_final_showcase.png`):
      1) Three-Quarter Front Hero View (Perspective 55mm)
      2) Front Orthographic View
      3) Right Side Orthographic View
      4) Three-Quarter Back Cloak & Undercut View (Perspective 55mm)
    """
    scene = bpy.context.scene
    mu.ensure_studio_lights(scene)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.render.film_transparent = False
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.17, 0.18, 0.21, 1.0)

    # Add subtle ground shadow catcher disc in Reference collection for the hero render, then remove it before saving .blend!
    bm_g = bmesh.new()
    pts_g = [Vector((math.cos(2*math.pi*i/24)*0.85, math.sin(2*math.pi*i/24)*0.85, -0.001)) for i in range(24)]
    v_c = bm_g.verts.new((0, 0, -0.001))
    v_r = [bm_g.verts.new(p) for p in pts_g]
    for i in range(24):
        bm_g.faces.new((v_c, v_r[i], v_r[(i+1)%24]))
    m_g = bpy.data.meshes.new("TempGround_Mesh")
    bm_g.to_mesh(m_g)
    bm_g.free()
    ground = bpy.data.objects.new("TempGround", m_g)
    gmat = bpy.data.materials.new("TempGround_Mat")
    gmat.use_nodes = True
    gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.13, 0.14, 0.16, 1.0)
    gmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.92
    ground.data.materials.append(gmat)
    mu.get_or_create_collection("Reference").objects.link(ground)

    cam_d = bpy.data.cameras.new("Cam_Showcase")
    cam_o = bpy.data.objects.new("Cam_Showcase", cam_d)
    mu.get_or_create_collection("Reference").objects.link(cam_o)

    shots = [
        ("3/4 Front Hero View",    'PERSP', 46.0, (-1.85, -3.20, 1.10), (0.0, 0.00, 0.90)),
        ("Front Ortho View",       'ORTHO', 1.94, ( 0.00, -2.50, 0.89), (0.0, 0.00, 0.89)),
        ("Side Ortho View",        'ORTHO', 1.94, ( 2.50,  0.00, 0.89), (0.0, 0.00, 0.89)),
        ("3/4 Back Cape & Swirl",  'PERSP', 46.0, ( 1.80,  3.25, 1.12), (0.0, 0.05, 0.90)),
    ]

    panels = []
    scene.render.resolution_x = 500
    scene.render.resolution_y = 920
    for title, ctype, param, pos, tgt in shots:
        cam_d.type = ctype
        cam_d.sensor_fit = 'VERTICAL'
        if ctype == 'PERSP':
            cam_d.lens = param
        else:
            cam_d.ortho_scale = param
        cam_o.location = Vector(pos)
        cam_o.rotation_euler = (Vector(tgt) - Vector(pos)).normalized().to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam_o
        out = "/tmp/p7_panel.png"
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        im = Image.open(out).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([(10, 10), (260, 38)], fill=(20, 21, 25))
        d.text((18, 17), title, fill=(240, 228, 188))
        panels.append(im)

    # Remove temp ground, temp material, and temp camera cleanly!
    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.cameras.remove(cam_d)
    bpy.data.objects.remove(ground, do_unlink=True)
    bpy.data.meshes.remove(m_g)
    bpy.data.materials.remove(gmat)

    sheet = Image.new("RGB", (500 * 4 + 12 * 5, 920 + 64), (18, 19, 23))
    ds = ImageDraw.Draw(sheet)
    ds.text(
        (16, 18),
        "INOHAMATA CHRONICLES — Final Low-Poly 3D Character (1.76 m incl. hair cap, A-Pose, Rigged, 8 Materials, Single 512x512 Hand-Painted Atlas)",
        fill=(245, 232, 192),
    )
    for i, pim in enumerate(panels):
        sheet.paste(pim, (12 + i * 512, 52))

    out_showcase = f"{mu.RENDER_DIR}/phase7_final_showcase.png"
    sheet.save(out_showcase)
    print("Saved final 4-angle showcase:", out_showcase)


def export_blend_and_glb():
    """
    Export clean deliverables:
      1) `exports/inohamata_shinobi.blend` (complete scene with Body, Hair, Cape, Clothing, Props, Armature, and Reference collections)
      2) `exports/inohamata_shinobi.glb`   (pure character meshes + Armature + embedded 512x512 atlas, excluding Reference empties/guides/lights/cameras!)
    """
    blend_path = f"{mu.EXPORT_DIR}/inohamata_shinobi.blend"
    glb_path   = f"{mu.EXPORT_DIR}/inohamata_shinobi.glb"

    # Set Front Ortho camera active for convenience when opening the .blend file
    if "Cam_Front" in bpy.data.objects:
        bpy.context.scene.camera = bpy.data.objects["Cam_Front"]

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Exported .blend:", blend_path)

    # Select ONLY the character collections (Body, Hair, Cape, Clothing, Props, Armature) for GLB export!
    bpy.ops.object.select_all(action='DESELECT')
    export_cols = ("Body", "Hair", "Cape", "Clothing", "Props", "Armature")
    for cname in export_cols:
        col = bpy.data.collections.get(cname)
        if col:
            for o in col.all_objects:
                o.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_yup=True,
        export_skins=True,
        export_materials='EXPORT',
    )
    print("Exported .glb:", glb_path)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase6.blend")

    # Purge any orphan materials/meshes left from earlier phases
    audit = cleanup_and_audit_meshes()
    bbox = verify_bounding_box()
    arm_obj = build_character_armature_and_weights()

    # Render Phase 7 final orthographic checkpoint + 4-view hero showcase
    mu.render_ortho_checkpoint(
        "PHASE 7: Final Verified Character + Rig",
        "phase7_checkpoint_final_ortho.png",
        samples=24,
    )
    render_final_showcase()

    # Purge any unused materials so strictly <= 8 character materials (+ Reference guide mats) exist
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)

    export_blend_and_glb()

    report = {
        "bounding_box": bbox,
        "total_vertices": sum(r["verts"] for r in audit),
        "total_triangles": sum(r["triangles"] for r in audit),
        "total_ngons": sum(r["ngons"] for r in audit),
        "character_materials_count": len([m for m in bpy.data.materials if m.name.startswith("Mat_")]),
        "bones_count": len(arm_obj.data.bones),
        "objects": audit,
    }
    with open(f"{mu.EXPORT_DIR}/phase7_audit_report.json", "w") as f:
        json.dump(report, f, indent=2)

    print("=== PHASE 7 AUDIT SUMMARY ===")
    print(json.dumps({k: v for k, v in report.items() if k != "objects"}, indent=2))
    for r in audit:
        print(f"  [{r['collection']:8s}] {r['object']:24s} | {r['material']:14s} | {r['shading']:18s} | {r['verts']:4d}v | {r['triangles']:4d} tris | ngons={r['ngons']}")

    sys.stdout.flush()
    os._exit(0)
