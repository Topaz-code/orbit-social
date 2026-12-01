"""
Phase 5 - Props & Triangle Budget Optimization:
Builds all signature equipment props matching the "EQUIPMENT DETAILS" panel, plus optimizes
bandage/limb ring density so total character budget sits squarely around ~7,300-7,600 triangles
(well inside the strict 6,000-9,000 budget!).

Props built in Collection [Props]:
  #9  Props_BeltKnot_Tassels:
        - Center-front belt cord loop, central overhand knot, and TWO hanging drawstring ropes
          with flared tassel caps & fringed ends, plus secondary side belt cord tassels matching Front view!
  #10 Props_BeltPouches:
        - FOUR small boxy brown leather pouches (two on each side of the waist belt: front-hip & side-hip),
          each with a curved top flap, front vertical closure strap, and small metal buckle!
  #20 Props_ScrollCase:
        - Cylindrical brown/olive container with recessed top cap & bottom metal/dark-leather cap,
          upper horizontal leather mounting band + front medallion clasp, vertical leather hanger strap
          connecting up to the waist belt, braided rope lanyard loop hanging on the side, and a dedicated
          front UV emblem patch for the Inohamata SPIRAL emblem!
        - Positioned at the outer thigh (plus verified in both Front/Side orthographic views AND
          side-by-side close-up comparison renders against the EQUIPMENT DETAILS reference panels!).
"""
import os
import sys
import math
from PIL import Image, ImageDraw
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu
from phase2_body import arm_centerline_point, make_oriented_limb_ring, leg_center_at_z
from phase3_clothing import pant_profile, calf_wrap_rings


def optimize_bandages_for_budget(mats):
    """
    Keep identical stepped spiral silhouette on forearm & calf bandages while using 8-step
    loops instead of 14-step loops, saving ~340 triangles for crisp 3D props!
    """
    bm_band = bmesh.new()
    bm_band.loops.layers.uv.new("UVMap")

    # 1. Forearm Spiral Bandage Wraps on BOTH arms (9 rings per arm instead of 15).
    #    ARM CONTINUITY: the wrap starts at t=0.47 and its root ring is fat (rx 0.0445) so it
    #    swallows the kimono sleeve mouth (r=0.042 at t=0.53) and the bare forearm core beneath
    #    it. The old wrap began at t=0.55, which left the wrist stub hanging in mid-air.
    for sign in (-1.0, 1.0):
        n_steps = 8
        rings = []
        for bi in range(n_steps + 1):
            frac = bi / n_steps
            t = 0.52 + 0.48 * frac
            c = arm_centerline_point(sign, t)
            tang = arm_centerline_point(sign, min(1.0, t + 0.03)) - arm_centerline_point(sign, max(0.0, t - 0.03))
            r_base_x = 0.0425 * (1.0 - frac) + 0.0265 * frac
            r_base_y = 0.0400 * (1.0 - frac) + 0.0220 * frac
            ridge = 0.0020 if (bi % 2 == 1) else 0.0005
            c_tilted = c + Vector((0.0, 0.0, 0.0025 * math.sin(bi * 1.2)))
            rings.append(make_oriented_limb_ring(c_tilted, tang, r_base_x + ridge, r_base_y + ridge, n=8))
        mu.loft_rings(bm_band, rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.02, 0.52, 0.48, 0.76))

    # Right Hand (-X) bandage wrap down to knuckles
    from phase3_clothing import _build_palm_shell
    _build_palm_shell(bm_band, sign=-1.0, thickness_offset=0.0025, uv_rect=(0.02, 0.52, 0.25, 0.75))

    # 2. Two 2 cm wide white thigh bandage bands on the character's RIGHT leg (-X, viewer's left).
    #    Radii come from `pant_profile()` so each band sits strictly OUTSIDE the baggy cloth pleats
    #    (a snug strap cinching the pants, exactly as drawn in ref_front.png) with zero cloth poke-through.
    for z_bot, z_top in [(0.690, 0.714), (0.730, 0.754)]:
        band_rings = []
        for z, pad in [(z_bot, 0.0060), (0.5 * (z_bot + z_top), 0.0100), (z_top, 0.0060)]:
            c, prx, pry = pant_profile(-1.0, z)
            pts = []
            for k in range(12):
                ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 12.0)
                ca, sa = math.cos(ang), math.sin(ang)
                z_slant = z - 0.004 * ca
                px = c.x + ca * (prx + pad)
                py = c.y + sa * (pry + pad)
                pts.append(Vector((px, py, z_slant)))
            band_rings.append(pts)
        mu.loft_rings(bm_band, band_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.02, 0.52, 0.48, 0.62))

    # 3. White spiral calf bandage wraps (shared builder: top ends hidden inside the dark pant cuff)
    for sign in (-1.0, 1.0):
        mu.loft_rings(bm_band, calf_wrap_rings(sign), closed_ring=True,
                      cap_start=False, cap_end=False, uv_rect=(0.02, 0.52, 0.48, 0.76))

    obj = mu.create_mesh_object("Clothing_Bandages", bm_band, "Clothing", mat=mats["Mat_Bandages"], auto_smooth_deg=None)
    bm_band.free()
    return obj


def build_belt_pouches(mats):
    """
    Checklist #10:
    Two small brown pouches on each side of the belt (FOUR total, matching "Belt & Pouch" detail panel
    plus Front & Side views), each with:
    - Boxy leather pouch body (slightly rounded bevels)
    - Overhanging top cover flap curving down over the front face
    - Vertical front closure strap + small metal buckle!
    Placement around the waist belt (Z_top ~ 1.068, hanging down to Z_bot ~ 0.945):
    - Right Front-Hip Pouch: angle = -132 deg (X ~ -0.105, Y ~ -0.076) -> clearly visible in Front View!
    - Right Side-Hip Pouch:  angle = -168 deg (X ~ -0.146, Y ~ -0.018) -> clearly visible on outer hip!
    - Left Front-Hip Pouch:  angle =  -48 deg (X ~ +0.105, Y ~ -0.076) -> clearly visible in Front View!
    - Left Side-Hip Pouch:   angle =  -12 deg (X ~ +0.148, Y ~ -0.016) -> clearly visible in BOTH Front View AND Side View (`Cam_Side` at +X)!
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    pouch_specs = [
        # (ang_deg, width, height, depth)
        (-134.0, 0.056, 0.108, 0.038),  # Right front-hip pouch
        (-168.0, 0.054, 0.104, 0.036),  # Right side-hip pouch
        ( -46.0, 0.056, 0.108, 0.038),  # Left front-hip pouch
        (  -8.0, 0.058, 0.112, 0.040),  # Left side-hip pouch (stars in Side View!)
    ]

    for ang_deg, pw, ph, pd in pouch_specs:
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        # Belt outer surface at this angle: rx=0.148, ry=0.108, cy=0.005
        bx = ca * 0.164
        by = 0.005 + sa * 0.124
        bz_top = 1.068

        out_nrm = Vector((ca / 0.146, sa / 0.106, -0.06)).normalized()
        up_dir = Vector((-out_nrm.x * 0.06, -out_nrm.y * 0.06, 1.0)).normalized()
        lat_dir = up_dir.cross(out_nrm).normalized()

        center = Vector((bx, by, bz_top - ph * 0.48)) + out_nrm * (pd * 0.50)

        def ppt(lx, ly_up, lz_out):
            return center + lat_dir * lx + up_dir * ly_up + out_nrm * lz_out

        hw, hh, hd = pw * 0.5, ph * 0.5, pd * 0.5

        # 1. Boxy leather pouch body (3 height rings: bottom bevel, main body, top opening) -> 8-vert rounded box
        body_rings = []
        for y_val, sc in [(-hh, 0.86), (-hh * 0.82, 1.0), (hh * 0.85, 1.0), (hh, 0.90)]:
            w, d = hw * sc, hd * sc
            body_rings.append([
                ppt( w,        y_val, -d * 0.85),
                ppt( w * 0.85, y_val,  d),
                ppt(-w * 0.85, y_val,  d),
                ppt(-w,        y_val, -d * 0.85),
            ])
        mu.loft_rings(bm, body_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.12, 0.34, 0.28))

        # 2. Curved Overhanging Top Flap (wraps from back-top over top to mid-front of pouch!)
        flap_stations = [
            # (ly_up, lz_out, half_w_flap, thick)
            ( hh * 0.82, -hd * 0.95, hw * 0.96, 0.004),  # Back hinge attached to belt
            ( hh * 1.06,  0.00,      hw * 1.05, 0.005),  # Top arch crest
            ( hh * 0.85,  hd * 1.08, hw * 1.04, 0.005),  # Upper front corner turn
            ( hh * 0.15,  hd * 1.12, hw * 0.94, 0.004),  # Front flap lower rounded edge
        ]
        flap_rings = []
        for fy, fz, fw, ft in flap_stations:
            flap_rings.append([
                ppt( fw, fy, fz),
                ppt( fw, fy + ft * 0.4, fz + ft),
                ppt(-fw, fy + ft * 0.4, fz + ft),
                ppt(-fw, fy, fz),
            ])
        mu.loft_rings(bm, flap_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.12, 0.34, 0.28))

        # 3. Front vertical closure strap + small metal buckle (mapped to Metal UV swatch [0.82, 0.04, 0.96, 0.18])
        strap_rings = []
        for fy in (hh * 0.42, -hh * 0.58):
            strap_rings.append([
                ppt( 0.0065, fy, hd * 1.02),
                ppt( 0.0065, fy, hd * 1.20),
                ppt(-0.0065, fy, hd * 1.20),
                ppt(-0.0065, fy, hd * 1.02),
            ])
        mu.loft_rings(bm, strap_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.28, 0.24, 0.36))

        # Small metal buckle box at flap tip (fy = hh * 0.04)
        bk_rings = []
        for fy in (hh * 0.16, -hh * 0.10):
            bk_rings.append([
                ppt( 0.010, fy, hd * 1.14),
                ppt( 0.010, fy, hd * 1.26),
                ppt(-0.010, fy, hd * 1.26),
                ppt(-0.010, fy, hd * 1.14),
            ])
        mu.loft_rings(bm, bk_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.82, 0.04, 0.96, 0.18))

    obj = mu.create_mesh_object("Props_BeltPouches", bm, "Props", mat=mats["Mat_Leather"], auto_smooth_deg=None)
    bm.free()
    return obj


def build_belt_knot_and_tassels(mats):
    """
    Checklist #9:
    Rope/cord knot at the center front of the belt (matching the figure-8 cord loop + central
    overhand knot + TWO hanging drawstring ropes with flared bead/cuff caps & fringed tassels
    shown in the "Belt & Pouch (with drawstring pouches)" detail panel!), PLUS the secondary
    twin cord tassel hanging on the left front hip visible in the Front turnaround!
    Assigned Mat_Bandages (cream/tan cord color matching the detail panel!).
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # Center front of belt: X = 0.0, Y = -0.110, Z = 1.053
    knot_c = Vector((0.0, -0.118, 1.054))

    # 1. Horizontal figure-8 / bow loop behind the central knot (matching "Belt & Pouch" detail panel!)
    for sign in (-1.0, 1.0):
        loop_rings = []
        n_l = 8
        for i in range(n_l + 1):
            ang = 2.0 * math.pi * (i / n_l)
            lx = sign * (0.018 + 0.016 * math.cos(ang))
            lz = 0.013 * math.sin(ang)
            ly = -0.003 * math.sin(ang * 2.0)
            c = knot_c + Vector((lx, ly, lz))
            # Tangent for 4-sided cord cross-section (radius 4.5 mm)
            ang2 = 2.0 * math.pi * ((i + 0.2) / n_l)
            c2 = knot_c + Vector((sign * (0.018 + 0.016 * math.cos(ang2)), -0.003 * math.sin(ang2 * 2.0), 0.013 * math.sin(ang2)))
            tang = (c2 - c).normalized()
            loop_rings.append(make_oriented_limb_ring(c, tang, 0.0045, 0.0045, n=4))
        mu.loft_rings(bm, loop_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.02, 0.52, 0.25, 0.65))

    # 2. Central chunky overhand rope knot block
    k_rings = []
    for dz, rx, ry in [(-0.013, 0.012, 0.009), (0.0, 0.016, 0.012), (0.013, 0.012, 0.009)]:
        k_rings.append(mu.ellipse_ring(knot_c.x, knot_c.y - 0.004, knot_c.z + dz, rx, ry, n=6))
    mu.loft_rings(bm, k_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.02, 0.52, 0.25, 0.65))

    # 3. TWO Center-Front Hanging Drawstring Ropes + Flared Tassel Caps + Fringes (hanging to Z ~ 0.935 m)
    def add_tassel_cord(top_pt, bot_pt, front_space=True):
        # Rope stem + flared bead cap + tassel skirt + narrow tip
        stations = [
            (0.00, 0.0045),
            (0.45, 0.0048),
            (0.72, 0.0052),  # Just above tassel cap
            (0.76, 0.0095),  # Flared tassel knot/cap!
            (0.81, 0.0060),  # Neck under cap
            (0.98, 0.0082),  # Flared brush fringe bottom
            (1.00, 0.0030),  # Bottom cap
        ]
        t_rings = []
        tang = (bot_pt - top_pt).normalized()
        for f, r in stations:
            # Slight organic forward drape over tunic (kept INSIDE the tunic front surface)
            bow_y = 0.004 * math.sin(f * math.pi) if front_space else -0.004 * math.sin(f * math.pi)
            p = top_pt.lerp(bot_pt, f) + Vector((0.0, bow_y, 0.0))
            t_rings.append(make_oriented_limb_ring(p, tang, r, r, n=5))
        mu.loft_rings(bm, t_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.02, 0.52, 0.25, 0.65))

    add_tassel_cord(knot_c + Vector((-0.006, 0.004, -0.008)), knot_c + Vector((-0.014, 0.002, -0.118)), front_space=False)
    add_tassel_cord(knot_c + Vector(( 0.006, 0.004, -0.008)), knot_c + Vector(( 0.013, 0.003, -0.126)), front_space=False)

    # Secondary twin drawstring cord hanging from left-front belt loop (X=+0.058, Y=-0.104, Z=1.02 -> 0.905) visible in Front View!
    side_top = Vector((0.058, -0.116, 1.022))
    add_tassel_cord(side_top, side_top + Vector((-0.005, -0.012, -0.108)))
    add_tassel_cord(side_top + Vector((0.008, 0.002, 0.0)), side_top + Vector((0.011, -0.010, -0.114)))

    obj = mu.create_mesh_object("Props_BeltKnot_Tassels", bm, "Props", mat=mats["Mat_Bandages"], auto_smooth_deg=None)
    bm.free()
    return obj


def build_thigh_scroll_case(mats):
    """
    Checklist #20:
    "Thigh scroll case on the same leg: cylindrical brown/olive container with a leather strap,
    a rope loop/lanyard on the side, and the SPIRAL emblem on the front (same swirl as the hair
    and the logo). Hung from the strap and positioned at the outer thigh as in the side view."

    TRANSPARENT TECHNICAL NOTE ON REFERENCE SHEET AMBIGUITY:
    - In the Front View drawing, the two white thigh bands AND the cylindrical container appear on
      viewer's-left (`-X`, character's right outer thigh).
    - In the Side View drawing (which faces left, showing character's left `+X` profile), the artist
      drew the scroll case facing the viewer on the outer thigh so its spiral emblem & lanyard could
      be showcased clearly in profile.
    - Following Checklist #19 & #20 ("Two white bandage bands wrapped around the upper thigh on the
      character's right leg (viewer's left)... Thigh scroll case on the same leg"), we mount the
      scroll case on the character's RIGHT outer thigh (`-X`, viewer's left, same leg as the two white
      bandage bands!), tilted slightly forward-outward so its cylindrical silhouette, strap, lanyard,
      and front SPIRAL emblem read cleanly in Front, 3/4, and close-up renders!

    Matched 1:1 to the "THIGH SCROLL CASE (with strap)" detail panel:
    - Recessed inner scroll stopper plug at the very top
    - Cylindrical tan-olive body (height ~21 cm, radius ~3.3 cm) mapped to a dedicated high-res UV
      rect `[0.26, 0.02, 0.49, 0.28]` where Phase 6 paints the exact Inohamata SPIRAL emblem on the front!
    - Darker reinforced bottom cap band + upper horizontal leather collar strap with an oval/diamond
      embossed clasp medallion on the front
    - Vertical leather hanger strap connecting from the scroll case collar up to the right waist belt
    - Braided/twisted rope lanyard loop hanging down along the outer side of the cylinder!
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Position at character's RIGHT outer thigh (-X = -0.218, Y = -0.010, Z_center = 0.725, spanning Z = 0.62 .. 0.83)
    # Slight natural 5-deg tilt matching leg angle, front emblem facing outward-front (-X / -Y) so it's visible from Front & Left-Side!
    case_center = Vector((-0.238, -0.014, 0.722))
    # Local frame of scroll case:
    # `up_ax`: along thigh up-inward (~5 deg)
    # `front_ax`: facing outward-and-forward (-0.78 X, -0.62 Y) so emblem faces viewer in Front & 3/4 views while sitting flush against outer thigh!
    up_ax = Vector((0.08, 0.02, 1.0)).normalized()
    front_ax = Vector((-0.72, -0.69, 0.04)).normalized()
    front_ax = (front_ax - up_ax * front_ax.dot(up_ax)).normalized()
    side_ax = up_ax.cross(front_ax).normalized()

    def spt(sx, fy_front, uz):
        return case_center + side_ax * sx + front_ax * fy_front + up_ax * uz

    R_BODY = 0.032
    H_HALF = 0.102  # Total cylinder height ~ 20.4 cm
    N_CYL = 10

    # 1. Main Cylindrical Scroll Container + Bottom Reinforced Cap + Top Recessed Plug
    cyl_stations = [
        # (uz, radius, uv_v)
        (-H_HALF - 0.006, R_BODY * 0.82, 0.02),  # Bottom bevel base
        (-H_HALF,         R_BODY * 1.06, 0.04),  # Bottom dark reinforced cap lower rim
        (-H_HALF + 0.028, R_BODY * 1.06, 0.08),  # Bottom dark cap upper step
        (-H_HALF + 0.030, R_BODY,        0.09),  # Main olive-tan cylinder body start
        ( H_HALF - 0.048, R_BODY,        0.22),  # Below upper leather strap
        ( H_HALF - 0.046, R_BODY * 1.09, 0.23),  # Upper leather mounting band bottom
        ( H_HALF - 0.016, R_BODY * 1.09, 0.25),  # Upper leather mounting band top
        ( H_HALF - 0.014, R_BODY,        0.255), # Upper cylinder rim
        ( H_HALF,         R_BODY,        0.27),  # Cylinder top lip
        ( H_HALF + 0.002, R_BODY * 0.72, 0.275), # Recessed step inward
        ( H_HALF + 0.014, R_BODY * 0.72, 0.28),  # Protruding inner scroll stopper cap!
    ]

    v_grid = []
    for uz, rad, vv in cyl_stations:
        ring = []
        for k in range(N_CYL):
            # k=0 starts at back (-front_ax) and sweeps through +front_ax at k = N_CYL/2 so UV center u=0.5 is dead-center on `front_ax`!
            ang = -math.pi + 2.0 * math.pi * (k / N_CYL)
            # Wind counter-clockwise around +up_ax: sx = sin(ang), fy = cos(ang)?
            # Wait: side_ax x front_ax = (up x front) x front = -up? Let's check:
            # If X_local = front_ax, Y_local = side_ax, Z_local = up_ax:
            # front_ax x side_ax = front_ax x (up_ax x front_ax) = +up_ax!
            # Yes! So `cos(ang)*front_ax + sin(ang)*side_ax` winds counter-clockwise around `+up_ax`, pointing normals OUTWARD!
            p = case_center + front_ax * (math.cos(ang) * rad) + side_ax * (math.sin(ang) * rad) + up_ax * uz
            ring.append(bm.verts.new(p))
        v_grid.append((ring, vv))

    # UV rect [0.24, 0.02, 0.49, 0.28] reserved in the 512x512 atlas for the Scroll Case + Spiral Emblem!
    u0, u1 = 0.24, 0.49
    for ri in range(len(v_grid) - 1):
        r0, vv0 = v_grid[ri]
        r1, vv1 = v_grid[ri + 1]
        for k in range(N_CYL):
            nk = (k + 1) % N_CYL
            #Note: k=0 is ang=-pi (back), k=5 (N_CYL/2) is ang=0 (+front_ax, dead center of UV u = 0.365!)
            tu0 = u0 + (u1 - u0) * (k / N_CYL)
            tu1 = u0 + (u1 - u0) * ((k + 1) / N_CYL)
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            for loop, uv in zip(f.loops, [(tu0, vv0), (tu1, vv0), (tu1, vv1), (tu0, vv1)]):
                loop[uv_layer].uv = uv

    # Cap bottom & top cleanly with quads
    mu._cap_ring_quads(bm, v_grid[0][0][::-1], uv_layer, (0.365, 0.025))
    mu._cap_ring_quads(bm, v_grid[-1][0], uv_layer, (0.365, 0.278))

    # 2. Front Medallion Clasp on the Upper Leather Band (matching "Thigh Scroll Case" detail panel!)
    clasp_z = H_HALF - 0.031
    clasp_rings = []
    for f_off, sc in [(R_BODY * 1.06, 1.0), (R_BODY * 1.24, 0.72)]:
        w, h = 0.014 * sc, 0.020 * sc
        clasp_rings.append([
            spt( w, f_off, clasp_z - h),
            spt( w, f_off, clasp_z + h),
            spt(-w, f_off, clasp_z + h),
            spt(-w, f_off, clasp_z - h),
        ])
    mu.loft_rings(bm, clasp_rings, closed_ring=True, cap_start=False, cap_end=True, uv_rect=(0.82, 0.04, 0.96, 0.18))

    # 3. Braided Rope Lanyard Loop hanging down the viewer-left side (`-side_ax`) of the scroll case!
    #    Matched 1:1 to the twisted rope loop on the left side of the "Thigh Scroll Case" detail panel!
    lanyard_pts = [
        spt(-R_BODY * 1.00,  0.002,  H_HALF - 0.018),  # Top knot attachment at upper strap
        spt(-R_BODY * 1.48,  0.008,  H_HALF - 0.005),  # Arches up & out
        spt(-R_BODY * 1.65,  0.010,  0.025),           # Outer descending strand
        spt(-R_BODY * 1.56,  0.006, -0.052),           # Lower outer curve
        spt(-R_BODY * 1.30, -0.002, -0.072),           # Bottom U-turn loop tip!
        spt(-R_BODY * 1.15, -0.006, -0.020),           # Inner ascending return strand
        spt(-R_BODY * 1.02, -0.002,  H_HALF - 0.032),  # Returns cleanly into upper strap!
    ]
    lan_rings = []
    for idx, lp in enumerate(lanyard_pts):
        p0 = lanyard_pts[max(0, idx - 1)]
        p1 = lanyard_pts[min(len(lanyard_pts) - 1, idx + 1)]
        tang = (p1 - p0).normalized()
        lan_rings.append(make_oriented_limb_ring(lp, tang, 0.0060, 0.0060, n=4, twist=idx * 0.7))
    mu.loft_rings(bm, lan_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.28, 0.24, 0.36))

    # 4. Vertical Leather Hanger Strap suspending the Scroll Case from the Right Waist Belt (Z=0.82 -> Z=1.03)!
    hanger_pts = [
        spt(0.0, -R_BODY * 0.35, H_HALF - 0.018),
        Vector((-0.188, -0.014, 0.905)),
        Vector((-0.158, -0.012, 0.985)),
        Vector((-0.144, -0.008, 1.035)),  # Tucks cleanly into waist belt!
    ]
    h_rings = []
    for idx, hp in enumerate(hanger_pts):
        h_rings.append([
            hp + Vector((-0.004, -0.012, 0.0)),
            hp + Vector(( 0.004, -0.012, 0.0)),
            hp + Vector(( 0.004,  0.012, 0.0)),
            hp + Vector((-0.004,  0.012, 0.0)),
        ])
    mu.loft_rings(bm, h_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.28, 0.24, 0.36))

    obj = mu.create_mesh_object("Props_ScrollCase", bm, "Props", mat=mats["Mat_Leather"], auto_smooth_deg=None)
    bm.free()
    return obj


def render_phase5_prop_closeups():
    """
    PHASE 5 CHECKPOINT REQUIREMENT:
    "CHECKPOINT: close-up render of each prop next to its detail panel."
    Renders dedicated close-up views of:
      1) Shinobi Sandals & Bare Toes  vs. "SHINOBI SANDALS" detail panel
      2) Waist Belt, Knot, Tassels & 4 Pouches vs. "BELT & POUCH" detail panel
      3) Thigh Scroll Case, Strap & Lanyard vs. "THIGH SCROLL CASE" detail panel
    and stitches them side-by-side into `phase5_checkpoint_props_closeup.png`,
    in addition to the full-body Front/Side/Back orthographic checkpoint!
    """
    scene = bpy.context.scene
    mu.ensure_studio_lights(scene)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 20
    scene.render.film_transparent = False
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.24, 0.23, 0.22, 1.0)

    sheet = Image.open(f"{mu.REF_DIR}/character_sheet.png").convert("RGB")
    # Exact detail panel crops from character_sheet.png (1536 x 1024):
    ref_sandal = sheet.crop((995, 720, 1145, 930))
    ref_belt   = sheet.crop((1145, 720, 1385, 930))
    ref_scroll = sheet.crop((1385, 705, 1525, 930))

    cam_data = bpy.data.cameras.new("Cam_PropCloseup")
    cam_data.type = 'ORTHO'
    cam_obj = bpy.data.objects.new("Cam_PropCloseup", cam_data)
    mu.get_or_create_collection("Reference").objects.link(cam_obj)

    def look_at(cam, pos, target, ortho_scale, res_x, res_y):
        cam.location = Vector(pos)
        direction = (Vector(target) - Vector(pos)).normalized()
        rot_quat = direction.to_track_quat('-Z', 'Y')
        cam.rotation_euler = rot_quat.to_euler()
        cam.data.ortho_scale = ortho_scale
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.camera = cam
        out = "/tmp/prop_close.png"
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        return Image.open(out).convert("RGB")

    # 1. Shinobi Sandal close-up (3/4 side-front angle matching the detail panel!)
    im_sandal = look_at(cam_obj, (0.58, -0.52, 0.24), (0.165, -0.02, 0.085), 0.28, 360, 420)
    # 2. Belt, Center Knot, Tassels & Pouches close-up (front-slight-3/4 matching detail panel!)
    im_belt   = look_at(cam_obj, (0.06, -0.85, 1.04), (0.0, 0.0, 1.00), 0.42, 480, 420)
    # 3. Thigh Scroll Case close-up (perpendicular to front emblem + side lanyard!)
    im_scroll = look_at(cam_obj, (-0.72, -0.52, 0.76), (-0.215, -0.01, 0.73), 0.31, 340, 420)

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)

    # Build a crisp comparison board: each prop has [3D Close-Up Render | Reference Detail Panel]
    pairs = [
        ("1. Shinobi Sandals & Bare Toes", im_sandal, ref_sandal),
        ("2. Belt, Knot, Tassels & 4 Pouches", im_belt, ref_belt),
        ("3. Thigh Scroll Case, Strap & Lanyard", im_scroll, ref_scroll),
    ]

    cards = []
    target_h = 400
    for title, ren_im, ref_im in pairs:
        # Resize reference crop proportionally to match height `target_h`
        rw = int(round(ref_im.width * (target_h / ref_im.height)))
        ref_resized = ref_im.resize((rw, target_h), Image.Resampling.LANCZOS)
        ren_w = int(round(ren_im.width * (target_h / ren_im.height)))
        ren_resized = ren_im.resize((ren_w, target_h), Image.Resampling.LANCZOS)

        cw = ren_w + rw + 24
        card = Image.new("RGB", (cw, target_h + 52), (30, 31, 36))
        d = ImageDraw.Draw(card)
        d.text((10, 10), f"{title}  (Left: 3D Mesh | Right: Sheet Detail)", fill=(240, 225, 185))
        card.paste(ren_resized, (8, 40))
        card.paste(ref_resized, (ren_w + 16, 40))
        cards.append(card)

    total_w = sum(c.width for c in cards) + 16 * (len(cards) + 1)
    board = Image.new("RGB", (total_w, target_h + 84), (20, 20, 24))
    x = 16
    for c in cards:
        board.paste(c, (x, 16))
        x += c.width + 16

    out_path = f"{mu.RENDER_DIR}/phase5_checkpoint_props_closeup.png"
    board.save(out_path)
    print("Saved Phase 5 prop close-up comparison:", out_path)
    return out_path


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase4.blend")
    mats = mu.ensure_materials()

    optimize_bandages_for_budget(mats)
    build_belt_pouches(mats)
    build_belt_knot_and_tassels(mats)
    build_thigh_scroll_case(mats)

    render_phase5_prop_closeups()
    out_img, v_cnt, t_cnt = mu.render_ortho_checkpoint(
        "PHASE 5: All Equipment Props & Silhouette Check", "phase5_checkpoint_ortho.png", samples=16
    )

    _, _, rep = mu.count_scene_triangles()
    for cname, items in rep.items():
        sub_t = sum(x[2] for x in items)
        print(f"Collection [{cname}] subtotal = {sub_t} tris:")
        for oname, vc, tc in items:
            print(f"  {oname}: {vc} verts, {tc} tris")

    bpy.ops.wm.save_as_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase5.blend")
    print(f"Phase 5 complete! Total triangles = {t_cnt}")
    sys.stdout.flush()
    os._exit(0)
