"""
Phase 2 - Base Body (Refined after Checkpoint 1 visual review):
Low-poly anime head (clean tapered anime jaw & chin, crisp nose, subtle mouth line, sculpted ears),
separate almond eye meshes + thick angled eyebrows, lean 17yo male torso with smooth pelvis & shoulder sockets,
arms in neutral A-pose (~32 deg from body) with clean shoulder/elbow/wrist loops,
5-finger blocky low-poly hands, legs aligned exactly with the turnaround shinobi stance,
and bare feet with 5 sculpted toe blocks inside the shinobi sandal footprint.
"""
import os
import sys
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu


def build_head_and_neck(mats):
    """
    Build low-poly anime head + neck with clean quad loops:
    - Crown at Z = 1.740 m
    - Chin tip at Z = 1.505 m
    - Clean anime jaw profile in side view (chin at Y=-0.068, nose tip at Y=-0.090, ear at Y=+0.008, occiput at Y=+0.112)
    - Subtle mouth indent, defined nose bridge/tip, sculpted low-poly ears on +/-X.
    - Auto-smooth enabled (48 deg) per spec ("auto-smooth only on the face and limbs").
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # 12-vertex radial profile:
    # k=0: -Y (front center: chin/mouth/nose/glabella/forehead)
    # k=1,11: +/-30 deg (front-side: mouth corner / eye inner-mid / brow)
    # k=2,10: +/-60 deg (cheekbone / outer eye / temple)
    # k=3,9:  +/-90 deg (+X / -X side: jaw corner / ear / parietal)
    # k=4,8:  +/-120 deg (back-side mastoid / occipital)
    # k=5,7:  +/-150 deg (back occipital)
    # k=6:    +Y (back center seam)
    N = 12

    # Note: cy = +0.012 shifts the skull slightly back relative to neck/ear plumb line so
    # the nose/brow/chin and back of skull align dead-on with the Side turnaround!
    levels = [
        # Neck base -> upper neck (under chin & occipital base)
        {"z": 1.415, "cy":  0.016, "rx": 0.056, "ry_f": 0.052, "ry_b": 0.056, "front_pt": 0.0,    "mouth_in": 0.0},
        {"z": 1.460, "cy":  0.015, "rx": 0.048, "ry_f": 0.046, "ry_b": 0.049, "front_pt": 0.0,    "mouth_in": 0.0},
        {"z": 1.498, "cy":  0.014, "rx": 0.046, "ry_f": 0.045, "ry_b": 0.052, "front_pt": 0.0,    "mouth_in": 0.0},
        # Chin / jawline loop (Z=1.506 at chin tip, smoothly rising along mandible to gonial corner Z=1.542)
        {"z": 1.506, "cy":  0.010, "rx": 0.046, "ry_f": 0.074, "ry_b": 0.068, "front_pt": 0.004,  "mouth_in": 0.0, "jaw": True},
        # Lower lip / mid-jaw (Z=1.528)
        {"z": 1.528, "cy":  0.010, "rx": 0.057, "ry_f": 0.079, "ry_b": 0.078, "front_pt": 0.003,  "mouth_in": 0.0, "low_lip": True},
        # Mouth crease (Z=1.540) - subtle anime mouth indent
        {"z": 1.540, "cy":  0.010, "rx": 0.063, "ry_f": 0.079, "ry_b": 0.084, "front_pt": 0.002,  "mouth_in": 0.0032},
        # Upper lip (Z=1.550)
        {"z": 1.550, "cy":  0.010, "rx": 0.067, "ry_f": 0.082, "ry_b": 0.089, "front_pt": 0.005,  "mouth_in": 0.0},
        # Nose tip & cheekbone base (Z=1.568) - crisp anime nose peak. Pushed further forward than
        # the original 0.018: at 1:1 with the sheet the profile nose barely broke the silhouette,
        # which is most of why the face read flat.
        {"z": 1.568, "cy":  0.011, "rx": 0.072, "ry_f": 0.083, "ry_b": 0.095, "front_pt": 0.027,  "mouth_in": 0.0, "cheek": True},
        # Mid nose bridge / infraorbital (Z=1.588)
        {"z": 1.588, "cy":  0.012, "rx": 0.075, "ry_f": 0.081, "ry_b": 0.100, "front_pt": 0.010,  "mouth_in": 0.0, "eye_socket": True},
        # Eye center / glabella (Z=1.605)
        {"z": 1.605, "cy":  0.013, "rx": 0.076, "ry_f": 0.080, "ry_b": 0.104, "front_pt": 0.005,  "mouth_in": 0.0, "eye_socket": True},
        # Supraorbital brow ridge (Z=1.624)
        {"z": 1.624, "cy":  0.013, "rx": 0.077, "ry_f": 0.085, "ry_b": 0.106, "front_pt": 0.004,  "mouth_in": 0.0},
        # Forehead (Z=1.658)
        {"z": 1.658, "cy":  0.014, "rx": 0.077, "ry_f": 0.084, "ry_b": 0.106, "front_pt": 0.002,  "mouth_in": 0.0},
        # Upper forehead / parietal dome (Z=1.696)
        {"z": 1.696, "cy":  0.016, "rx": 0.070, "ry_f": 0.074, "ry_b": 0.096, "front_pt": 0.0,    "mouth_in": 0.0},
        # Near crown (Z=1.726)
        {"z": 1.726, "cy":  0.018, "rx": 0.048, "ry_f": 0.050, "ry_b": 0.066, "front_pt": 0.0,    "mouth_in": 0.0},
        # Top crown ring (Z=1.740)
        {"z": 1.740, "cy":  0.020, "rx": 0.020, "ry_f": 0.020, "ry_b": 0.025, "front_pt": 0.0,    "mouth_in": 0.0},
    ]

    rings = []
    for lv in levels:
        z = lv["z"]
        cy = lv["cy"]
        rx = lv["rx"]
        ry_f = lv["ry_f"]
        ry_b = lv["ry_b"]
        pts = []
        for k in range(N):
            ang = -math.pi * 0.5 + 2.0 * math.pi * (k / N)
            ca = math.cos(ang)
            sa = math.sin(ang)
            x = ca * rx
            y = cy + (sa * ry_f if sa < 0 else sa * ry_b)
            z_adj = z

            if k == 0:
                y -= lv["front_pt"]
                y += lv["mouth_in"]
                if lv.get("jaw"):
                    z_adj = z - 0.001
            elif k in (1, 11):
                y += lv["mouth_in"] * 0.5
                if lv.get("eye_socket"):
                    y += 0.003
                if lv.get("jaw"):
                    # Taper anime chin V-shape cleanly without indenting into lower lip
                    x *= 0.88
                    y += 0.006
                    z_adj = z + 0.009
                elif lv.get("low_lip"):
                    x *= 0.94
                    y += 0.003
            elif k in (2, 10):
                if lv.get("cheek"):
                    x *= 1.02
                if lv.get("eye_socket"):
                    y += 0.002
                if lv.get("jaw"):
                    x *= 1.18
                    y += 0.004
                    z_adj = z + 0.022
            elif k in (3, 9):
                if lv.get("jaw"):
                    x *= 1.38
                    z_adj = z + 0.036  # Gonial jaw corner right below ear
            elif k in (4, 5, 6, 7, 8):
                if lv.get("jaw"):
                    z_adj = z + 0.030  # Occipital hairline base

            pts.append(Vector((x, y, z_adj)))
        rings.append(pts)

    mu.loft_rings(bm, rings, closed_ring=True, cap_start=False, cap_end=True, uv_rect=(0.02, 0.55, 0.48, 0.98))

    # Clean low-poly sculpted ears on +/-X aligned with Side reference ear (Y=+0.008..+0.026, Z=1.572..1.622)
    for sign in (-1.0, 1.0):
        ear_rings = []
        ear_specs = [
            (0.073,  0.012, 1.595, 0.011, 0.021),
            (0.083,  0.016, 1.598, 0.013, 0.024),
            (0.089,  0.020, 1.601, 0.009, 0.020),
            (0.086,  0.023, 1.602, 0.004, 0.010),
        ]
        for ex, ey, ez, ry_e, rz_e in ear_specs:
            ring = []
            for j in range(6):
                a = 2.0 * math.pi * (j / 6.0)
                aa = a if sign > 0 else -a
                py = ey + math.cos(aa) * ry_e
                pz = ez + math.sin(aa) * rz_e
                px = sign * (ex + (0.003 if math.cos(aa) > 0 else -0.001))
                ring.append(Vector((px, py, pz)))
            ear_rings.append(ring)
        mu.loft_rings(bm, ear_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.05, 0.55, 0.15, 0.65))

    obj = mu.create_mesh_object("Body_Head", bm, "Body", mat=mats["Mat_Skin"], auto_smooth_deg=48.0)
    bm.free()
    return obj


def build_eyes_and_brows(mats):
    """
    Checklist #2:
    - Large almond-shaped eyes, GREEN iris with dark outline and small highlight.
    - Eyebrows: thick, dark, slightly angled.
    Positioned flush on the refined facial curvature (cy = +0.013, ry_f = 0.080 -> front eye plane ~ -0.069).
    """
    bm_eyes = bmesh.new()
    uv_layer = bm_eyes.loops.layers.uv.new("UVMap")

    for sign in (-1.0, 1.0):
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]
        v_vals = [-1.0, 0.0, 1.0]
        grid = []
        for rv, v in enumerate(v_vals):
            row = []
            for cu, u in enumerate(u_vals):
                half_w = 0.0158
                half_h = 0.0074 * (1.0 - 0.70 * (u * u))
                lat = u * sign
                px = sign * (0.0315 + lat * half_w)
                pz = 1.601 + v * half_h + lat * 0.0020
                # Exact surface offset on head mesh (surface at x=0.0315 is y = 0.013 - sqrt(1 - (x/0.076)^2)*0.080 = -0.060; wait:
                # at x=0.016: y = 0.013 - 0.977*0.080 = -0.065; at x=0.047: y = 0.013 - 0.785*0.080 = -0.050)
                x_abs = abs(px)
                surf_y = 0.013 - math.sqrt(max(0.05, 1.0 - (x_abs / 0.0765) ** 2)) * 0.080 + 0.0025
                py = surf_y - 0.0022 + 0.0008 * (v * v)
                vert = bm_eyes.verts.new((px, py, pz))
                row.append((vert, (cu / 4.0, rv / 2.0)))
            grid.append(row)

        for r in range(2):
            for c in range(4):
                v00, uv00 = grid[r][c]
                v10, uv10 = grid[r][c + 1]
                v11, uv11 = grid[r + 1][c + 1]
                v01, uv01 = grid[r + 1][c]
                f = bm_eyes.faces.new((v00, v10, v11, v01))
                for loop, uv in zip(f.loops, (uv00, uv10, uv11, uv01)):
                    loop[uv_layer].uv = uv

    eyes_obj = mu.create_mesh_object("Body_Eyes", bm_eyes, "Body", mat=mats["Mat_Eyes"], auto_smooth_deg=45.0)
    bm_eyes.free()

    # Thick dark angled Eyebrows + Upper Eyelash Line
    bm_brows = bmesh.new()
    uv_b = bm_brows.loops.layers.uv.new("UVMap")
    for sign in (-1.0, 1.0):
        lats = [-1.0, -0.45, 0.1, 0.6, 1.05]
        pts_bot, pts_top, pts_back = [], [], []
        for lat in lats:
            thick = 0.0048 * (1.0 - 0.55 * max(0.0, lat))
            bx = sign * (0.031 + lat * 0.0195)
            bz = 1.614 + lat * 0.0048 - 0.0012 * (lat * lat)
            surf_y = 0.013 - math.sqrt(max(0.05, 1.0 - (abs(bx) / 0.0775) ** 2)) * 0.084
            by = surf_y - 0.0028
            pts_bot.append(bm_brows.verts.new((bx, by, bz)))
            pts_top.append(bm_brows.verts.new((bx, by - 0.0010, bz + thick)))
            pts_back.append(bm_brows.verts.new((bx, by + 0.0030, bz + thick * 0.5)))

        for i in range(len(lats) - 1):
            if sign > 0:
                f1 = bm_brows.faces.new((pts_bot[i], pts_bot[i+1], pts_top[i+1], pts_top[i]))
                f2 = bm_brows.faces.new((pts_top[i], pts_top[i+1], pts_back[i+1], pts_back[i]))
            else:
                f1 = bm_brows.faces.new((pts_bot[i+1], pts_bot[i], pts_top[i], pts_top[i+1]))
                f2 = bm_brows.faces.new((pts_top[i+1], pts_top[i], pts_back[i], pts_back[i+1]))
            for f in (f1, f2):
                for l in f.loops:
                    l[uv_b].uv = (0.1, 0.1)

        # Crisp upper eyelash rim
        lash_u = [-1.02, -0.5, 0.0, 0.5, 1.08]
        l_bot, l_top = [], []
        for lat in lash_u:
            lx = sign * (0.0315 + lat * 0.0162)
            lz = 1.601 + 0.0075 * (1.0 - 0.68 * (lat * lat)) + lat * 0.0021
            surf_y = 0.013 - math.sqrt(max(0.05, 1.0 - (abs(lx) / 0.0765) ** 2)) * 0.080 + 0.0025
            ly = surf_y - 0.0032
            l_bot.append(bm_brows.verts.new((lx, ly, lz - 0.0005)))
            l_top.append(bm_brows.verts.new((lx, ly - 0.0008, lz + 0.0024)))
        for i in range(len(lash_u) - 1):
            if sign > 0:
                f = bm_brows.faces.new((l_bot[i], l_bot[i+1], l_top[i+1], l_top[i]))
            else:
                f = bm_brows.faces.new((l_bot[i+1], l_bot[i], l_top[i], l_top[i+1]))
            for l in f.loops:
                l[uv_b].uv = (0.1, 0.1)

    brows_obj = mu.create_mesh_object("Body_Eyebrows", bm_brows, "Body", mat=mats["Mat_Hair"], auto_smooth_deg=None)
    bm_brows.free()

    # Nose: a small wedge on the centreline so the 3/4 and profile views read as an anime face
    # rather than a blank curve. Sits under the brow ridge and above the mouth.
    bm_nose = bmesh.new()
    uv_n = bm_nose.loops.layers.uv.new("UVMap")
    nose_rows = [
        # (z, half_w, y)
        (1.6060, 0.0090, -0.0715),   # bridge, tucked into the face
        (1.5820, 0.0115, -0.0800),   # mid bridge
        (1.5680, 0.0135, -0.0895),   # tip
        (1.5600, 0.0150, -0.0855),   # underside of the tip
    ]
    nrows = []
    for (z, hw, y) in nose_rows:
        l = bm_nose.verts.new((-hw, y + 0.0035, z))
        m_ = bm_nose.verts.new((0.0, y - 0.0018, z))
        r = bm_nose.verts.new((hw, y + 0.0035, z))
        nrows.append((l, m_, r))
    for i in range(len(nrows) - 1):
        a, b = nrows[i], nrows[i + 1]
        for j in (0, 1):
            try:
                f = bm_nose.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
            except ValueError:
                continue
            for l_ in f.loops:
                l_[uv_n].uv = (0.125, 0.57)
    # close the underside
    try:
        f = bm_nose.faces.new(nrows[-1])
        for l_ in f.loops:
            l_[uv_n].uv = (0.125, 0.545)
    except ValueError:
        pass
    nose_obj = mu.create_mesh_object("Body_Nose", bm_nose, "Body", mat=mats["Mat_Skin"], auto_smooth_deg=48.0)
    bm_nose.free()
    return eyes_obj, brows_obj, nose_obj


def build_torso(mats):
    """
    Lean upper chest/clavicle/neck-base block (Z=1.275 .. 1.448 m) neatly tucked inside the
    undershirt & tunic collar so ZERO hidden torso polygons can ever phase through the tunic or pants!
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # (z, cy, rx, ry) - strictly smaller than Undershirt (rx=0.148..0.156, ry=0.098..0.100)
    torso_specs = [
        (1.280,  0.004, 0.112, 0.078),
        (1.345,  0.006, 0.116, 0.074),
        (1.386,  0.009, 0.098, 0.064),
        (1.412,  0.012, 0.058, 0.052),  # Neck base, tucked inside the tunic collar & scarf
        (1.448,  0.015, 0.048, 0.046),  # Neck base overlap
    ]
    rings = [mu.ellipse_ring(0.0, cy, z, rx, ry, n=12, phase=-math.pi*0.5) for (z, cy, rx, ry) in torso_specs]
    mu.loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)

    obj = mu.create_mesh_object("Body_Torso", bm, "Body", mat=mats["Mat_Skin"], auto_smooth_deg=48.0)
    bm.free()
    return obj


def arm_centerline_point(side_sign, t):
    """
    Parametric neutral A-pose arm axis (~32 degrees from vertical torso, natural slight elbow bend):
    t = 0.00: Shoulder root tucked cleanly inside upper chest/deltoid (x = 0.148, y = 0.012, z = 1.382)
    t = 0.48: Elbow joint    (x = 0.296, y = 0.022, z = 1.155)
    t = 1.00: Wrist joint    (x = 0.432, y = -0.008, z = 0.930)
    """
    p_sh = Vector((side_sign * 0.148,  0.012, 1.382))
    p_el = Vector((side_sign * 0.296,  0.022, 1.155))
    p_wr = Vector((side_sign * 0.432, -0.008, 0.930))
    if t <= 0.48:
        u = t / 0.48
        return p_sh.lerp(p_el, u)
    else:
        u = (t - 0.48) / 0.52
        return p_el.lerp(p_wr, u)


def make_oriented_limb_ring(center, tangent, rx, ry, n=8, twist=0.0):
    t = tangent.normalized()
    fwd = Vector((0.0, -1.0, 0.0))
    lat = t.cross(fwd).normalized()
    ortho_fwd = lat.cross(t).normalized()
    pts = []
    for i in range(n):
        ang = twist + 2.0 * math.pi * (i / n)
        p = center + (-math.cos(ang) * rx) * lat + (math.sin(ang) * ry) * ortho_fwd
        pts.append(p)
    return pts


def build_arms_and_hands(mats):
    """
    Build clean wrists + low-poly 5-finger hands (Checklist #17).
    Because the upper arms are clothed in `Clothing_Undershirt` + `Clothing_Tunic` and the forearms
    are wrapped in `Clothing_Bandages`, ending the bare skin arm tube cleanly inside the lower
    forearm wrap (`t = 0.88 .. 1.00`) guarantees ZERO hidden skin phasing through sleeves or bandages!
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # ARM CONTINUITY: the bare arm used to exist only from t=0.88 to the wrist, leaving a hole
    # between the kimono sleeve and the forearm wrap. It now runs from t=0.48 (inside the sleeve
    # mouth, which ends at t=0.53) all the way to the wrist, and the bandage wrap (t=0.47..1.00)
    # closes over it, so the limb reads as one continuous form.
    stations = [
        (0.48, 0.0250, 0.0235),  # Deep inside the sleeve mouth
        (0.60, 0.0270, 0.0250),  # Upper forearm, inside the wrap
        (0.75, 0.0255, 0.0235),  # Mid forearm
        (0.88, 0.0230, 0.0205),  # Under the lower wrap bands
        (0.95, 0.0228, 0.0192),  # Above wrist loop
        (1.00, 0.0220, 0.0180),  # Wrist joint loop
    ]

    for sign in (-1.0, 1.0):
        rings = []
        for t, rx, ry in stations:
            c = arm_centerline_point(sign, t)
            t0 = max(0.0, t - 0.03)
            t1 = min(1.0, t + 0.03)
            tang = arm_centerline_point(sign, t1) - arm_centerline_point(sign, t0)
            rings.append(make_oriented_limb_ring(c, tang, rx, ry, n=8))
        mu.loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
        _build_hand(bm, sign)

    obj = mu.create_mesh_object("Body_Arms_Hands", bm, "Body", mat=mats["Mat_Skin"], auto_smooth_deg=45.0)
    bm.free()
    return obj


def _build_hand(bm, sign):
    wrist = arm_centerline_point(sign, 1.0)
    prev = arm_centerline_point(sign, 0.85)
    axis_distal = (wrist - prev).normalized()
    palm_in = Vector((-sign * 0.82, -0.10, -0.55)).normalized()
    spread_fwd = axis_distal.cross(palm_in).normalized()
    if spread_fwd.y > 0:
        spread_fwd = -spread_fwd
    palm_in = spread_fwd.cross(axis_distal).normalized()
    if palm_in.x * (-sign) < 0:
        palm_in = -palm_in

    def hpt(d_along, s_anterior, p_thickness):
        return wrist + axis_distal * d_along + spread_fwd * s_anterior + palm_in * p_thickness

    palm_sections = [
        (-0.006, 0.027, 0.017),
        ( 0.040, 0.041, 0.019),
        ( 0.078, 0.043, 0.016),
    ]
    palm_rings = []
    for d, half_s, half_p in palm_sections:
        pts = [
            hpt(d,  half_s,       -half_p * 0.7),
            hpt(d,  half_s * 0.4, -half_p),
            hpt(d, -half_s * 0.4, -half_p),
            hpt(d, -half_s,       -half_p * 0.7),
            hpt(d, -half_s,        half_p * 0.7),
            hpt(d, -half_s * 0.4,  half_p),
            hpt(d,  half_s * 0.4,  half_p),
            hpt(d,  half_s,        half_p * 0.7),
        ]
        palm_rings.append(pts)
    mu.loft_rings(bm, palm_rings, closed_ring=True, cap_start=True, cap_end=True)

    finger_specs = [
        ( 0.031, 0.070, 0.0089, 0.0084),
        ( 0.011, 0.077, 0.0093, 0.0087),
        (-0.011, 0.072, 0.0089, 0.0082),
        (-0.030, 0.058, 0.0079, 0.0074),
    ]
    for s_off, flen, rs, rp in finger_specs:
        f_rings = []
        for frac, scale, curl in [(0.0, 1.0, 0.0), (0.42, 0.92, 0.004), (0.75, 0.82, 0.011), (1.0, 0.65, 0.018)]:
            d = 0.074 + flen * frac
            r_s = rs * scale
            r_p = rp * scale
            c = hpt(d, s_off, curl)
            ring = [
                c + spread_fwd * r_s - palm_in * r_p,
                c - spread_fwd * r_s - palm_in * r_p,
                c - spread_fwd * r_s + palm_in * r_p,
                c + spread_fwd * r_s + palm_in * r_p,
            ]
            f_rings.append(ring)
        mu.loft_rings(bm, f_rings, closed_ring=True, cap_start=True, cap_end=True)

    thumb_rings = []
    for d, s, p_off, r in [
        (0.026, 0.036, 0.004, 0.0110),
        (0.050, 0.052, 0.010, 0.0100),
        (0.072, 0.060, 0.016, 0.0088),
        (0.088, 0.063, 0.020, 0.0070),
    ]:
        c = hpt(d, s, p_off)
        ring = [
            c + spread_fwd * r - palm_in * r,
            c - spread_fwd * r - palm_in * r,
            c - spread_fwd * r + palm_in * r,
            c + spread_fwd * r + palm_in * r,
        ]
        thumb_rings.append(ring)
    mu.loft_rings(bm, thumb_rings, closed_ring=True, cap_start=True, cap_end=True)


def leg_center_at_z(side_sign, z):
    """
    Aligned directly with the turnaround shinobi stance:
    - Hip joint at X = +/-0.096, Z = 0.885, Y = 0.010
    - Knee joint at X = +/-0.130, Z = 0.490, Y = 0.002
    - Ankle joint at X = +/-0.162, Z = 0.105, Y = 0.032
    """
    if z >= 0.490:
        t = (0.885 - z) / (0.885 - 0.490)
        t = max(0.0, min(1.0, t))
        x = side_sign * (0.096 + 0.034 * t)
        y = 0.010 - 0.008 * t
    else:
        t = (0.490 - z) / (0.490 - 0.105)
        t = max(0.0, min(1.0, t))
        x = side_sign * (0.130 + 0.032 * t)
        y = 0.002 + 0.030 * t
    return Vector((x, y, z))


def build_legs_and_feet(mats):
    """
    Build clean bare feet + lower ankles (Z = 0.00 .. 0.165 m) that tuck up inside the
    ankle-high shinobi sandal boot cuffs & calf wraps without hidden upper-leg geometry
    that could poke through the pants or calf wraps!
    Notice in `ref_front.png`, `ref_side.png`, and `ref_back.png`:
      - The white calf wraps meet the gathered dark pant cuffs directly below the knee (ZERO bare knee gap!).
      - Only the bare toes (at the front of the sandals) and the bare heel arch (at the back of the sandals)
        are exposed skin on the lower body!
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    ankle_stub_levels = [
        (0.068, 0.031, 0.035),  # Deep overlap into foot tarsal block (no seam gap!)
        (0.105, 0.032, 0.034),  # Ankle joint loop 1
        (0.132, 0.030, 0.032),  # Ankle joint loop 2 (inside the boot cuff)
        (0.150, 0.0255, 0.0275),  # Tip tucked inside the sandal boot cuff top rim
    ]

    for sign in (-1.0, 1.0):
        rings = []
        for z, rx, ry in ankle_stub_levels:
            c = leg_center_at_z(sign, z)
            rings.append(mu.ellipse_ring(c.x, c.y, c.z, rx, ry, n=8, phase=-math.pi*0.5))
        mu.loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)

        # Bare Foot + Sculpted 5-Toe Block splayed ~16 deg outward to match Front & Back views!
        foot_yaw = math.radians(-16.0 * sign)
        rot_z = Matrix.Rotation(foot_yaw, 3, 'Z')
        ankle_xy = Vector((sign * 0.162, 0.032, 0.0))

        def fpt(lx, ly, lz):
            p = rot_z @ Vector((lx, ly, 0.0))
            return Vector((ankle_xy.x + p.x, ankle_xy.y + p.y, lz))

        # The bare foot sits on the recessed footbed (Z=0.0105) INSIDE the sole tub, so no part of
        # the foot can ever push out through the sole side walls, and the heel still shows cleanly
        # through the open heel window of the shinobi sandal.
        foot_stations = [
            ( 0.050, 0.026, 0.0148, 0.062),  # Bare heel back (inside the open heel window)
            ( 0.018, 0.029, 0.0148, 0.074),  # Ankle/tarsal arch
            (-0.038, 0.033, 0.0148, 0.058),  # Midfoot instep (inside the vamp)
            (-0.098, 0.040, 0.0148, 0.040),  # Metatarsal / ball of foot
            (-0.120, 0.042, 0.0148, 0.033),  # Toe base
        ]
        foot_rings = []
        for ly, hw, zb, zt in foot_stations:
            zm = 0.5 * (zb + zt)
            ring = [
                fpt( hw * 0.82, ly, zb),
                fpt( hw,        ly, zm),
                fpt( hw * 0.78, ly, zt),
                fpt( 0.0,       ly, zt + 0.004),
                fpt(-hw * 0.78, ly, zt),
                fpt(-hw,        ly, zm),
                fpt(-hw * 0.82, ly, zb),
                fpt( 0.0,       ly, zb),
            ]
            foot_rings.append(ring)
        mu.loft_rings(bm, foot_rings, closed_ring=True, cap_start=True, cap_end=True)

        toe_defs = [
            (-0.033, 0.042, 0.0105, 0.020),  # Big toe (medial)
            (-0.014, 0.040, 0.0078, 0.018),  # 2nd toe
            ( 0.003, 0.036, 0.0074, 0.017),  # 3rd toe
            ( 0.019, 0.031, 0.0070, 0.016),  # 4th toe
            ( 0.034, 0.025, 0.0068, 0.014),  # 5th toe (lateral)
        ]
        for rel_x, tlen, thw, th in toe_defs:
            lx = rel_x * sign
            t_rings = []
            for frac, sc_w, sc_h in [(0.0, 1.0, 1.0), (0.55, 0.95, 0.92), (1.0, 0.72, 0.68)]:
                ly = -0.116 - tlen * frac
                zb = 0.0148
                zt = zb + th * sc_h
                w = thw * sc_w
                t_rings.append([
                    fpt(lx + w, ly, zb),
                    fpt(lx + w, ly, zt),
                    fpt(lx - w, ly, zt),
                    fpt(lx - w, ly, zb),
                ])
            mu.loft_rings(bm, t_rings, closed_ring=True, cap_start=True, cap_end=True)

    obj = mu.create_mesh_object("Body_Legs_Feet", bm, "Body", mat=mats["Mat_Skin"], auto_smooth_deg=45.0)
    bm.free()
    return obj


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase1.blend")
    mats = mu.ensure_materials()
    build_head_and_neck(mats)
    build_eyes_and_brows(mats)
    build_torso(mats)
    build_arms_and_hands(mats)
    build_legs_and_feet(mats)

    out_img, v_cnt, t_cnt = mu.render_ortho_checkpoint(
        "PHASE 2: Base Body (Refined A-Pose)", "phase2_checkpoint_body.png", samples=16
    )
    _, _, rep = mu.count_scene_triangles()
    for cname, items in rep.items():
        print(f"Collection [{cname}]:")
        for oname, vc, tc in items:
            print(f"  {oname}: {vc} verts, {tc} tris")

    bpy.ops.wm.save_as_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase2.blend")
    print("Phase 2 refined & saved successfully!")
    sys.stdout.flush()
    os._exit(0)
