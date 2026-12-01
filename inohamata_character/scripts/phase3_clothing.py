"""
Phase 3 - Clothing:
Builds all clothing layers over the refined A-pose Base Body:
  #5  Neck scarf (thick dark charcoal rolled cowl wrapping neck up to jaw, 4 sculpted folds)
  #6  Olive/dark-green short-sleeved kimono-style wrap tunic (overlapped diagonal V-collar, wide cuff above elbow, split front skirt hem)
  #7  Black long-sleeve undershirt visible at V-collar & extending past tunic sleeves to below elbow
  #8  Brown leather diagonal shoulder strap (left shoulder +X to right hip -X, continues across back, stitched raised border; square chest buckle added here/Phase 5)
  #9  Wide brown leather waist belt (double-layered obi + outer leather strap)
  #15 White/cream layered spiral forearm bandage wraps on BOTH forearms (+ knuckles wrap on right hand -X)
  #16 Black fingerless glove on character's LEFT hand (+X, viewer's right) covering back of palm & thumb base, fingers open
  #18 Black/dark-grey baggy shinobi pants, billowy at thigh & tapering into gathered folds above calf wraps
  #19 Two 2 cm wide white thigh bandage bands on character's RIGHT leg (-X, viewer's left) with thin gap between them
  #21 Calf wraps: white/cream spiral bandage wrapping from ankle to just below knee on both legs
  #22 Black shinobi sandals: open toes, thick lugged flat sole, open bare heel arch, ankle-high boot cuff with outer leather strap & buckle
"""
import os
import sys
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu
from phase2_body import arm_centerline_point, make_oriented_limb_ring, leg_center_at_z


def build_undershirt(mats):
    """
    Checklist #7: Black long-sleeve undershirt visible inside the tunic V-collar and
    extending from under the wide tunic sleeve down past the elbow (t = 0.24 .. 0.56).
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # 1. Upper chest / V-neck undershirt bib (sits over Body_Torso at Z=1.26..1.442, strictly INSIDE Tunic!)
    bib_specs = [
        (1.260, 0.004, 0.142, 0.098),
        (1.335, 0.006, 0.150, 0.094),
        (1.395, 0.010, 0.128, 0.080),
        (1.440, 0.014, 0.060, 0.058),
    ]
    bib_rings = [mu.ellipse_ring(0.0, cy, z, rx, ry, n=10, phase=-math.pi*0.5) for (z, cy, rx, ry) in bib_specs]
    mu.loft_rings(bm, bib_rings, closed_ring=True, cap_start=False, cap_end=False)

    # 2. Snug black long-sleeve cuffs emerging from under the wide olive tunic sleeves.
    #    ARM LAYERING (matches the sheet): olive kimono sleeve -> short black undershirt band ->
    #    white forearm wrap. The black band is deliberately SHORT (ends t=0.465) so the wrap, which
    #    starts at t=0.395, dominates the forearm exactly as drawn on ref_front.png / r_armR.
    sleeve_stations = [
        (0.24, 0.042, 0.041),
        (0.33, 0.040, 0.039),
        (0.40, 0.038, 0.038),
        (0.445, 0.036, 0.036),
        (0.465, 0.033, 0.033),   # Tapered tip, hidden well inside the forearm bandage wrap
    ]
    for sign in (-1.0, 1.0):
        rings = []
        for t, rx, ry in sleeve_stations:
            c = arm_centerline_point(sign, t)
            tang = arm_centerline_point(sign, min(1.0, t + 0.03)) - arm_centerline_point(sign, max(0.0, t - 0.03))
            rings.append(make_oriented_limb_ring(c, tang, rx, ry, n=8))
        mu.loft_rings(bm, rings, closed_ring=True, cap_start=False, cap_end=False)

    obj = mu.create_mesh_object("Clothing_Undershirt", bm, "Clothing", mat=mats["Mat_DarkCloth"], auto_smooth_deg=None)
    bm.free()
    return obj


def build_wrap_tunic(mats):
    """
    Checklist #6: Olive/dark-green short-sleeved kimono-style wrap tunic:
    - Overlapped diagonal V-collar crossing chest (traditional left-over-right kimono overlap,
      clearly exposing the black undershirt triangle at upper chest Z=1.28..1.42)
    - Cinched at waist under the wide belt (Z=1.02..1.10), flaring into a split wrap hem/peplum
      down to Z=0.845 m (matching Front, Side, and Back views!)
    - Loose short sleeves ending above the elbow (t=0.02..0.35) with wide cuff openings and a dark hem band.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Tunic body: 16-segment open wrap loop so the front overlap & diagonal V-collar and lower front split
    # are genuine 3D layered geometry!
    # Parameter s in [0..16] wraps around the body starting from the INNER right lapel edge,
    # going around Right side (-X) -> Back (+Y) -> Left side (+X) -> OUTER left lapel crossing diagonally!
    z_levels = [
        # (z, cy, rx, ry, waist_pinch, flare)
        (0.845, 0.008, 0.182, 0.128),  # Tunic lower hem (flared over hips, Z=0.845m)
        (0.935, 0.007, 0.162, 0.114),  # Mid peplum / hip flare
        (1.035, 0.005, 0.132, 0.095),  # Waist cinch (under belt)
        (1.095, 0.005, 0.136, 0.098),  # Upper belt edge blousing
        (1.185, 0.005, 0.156, 0.112),  # Lower chest blouse
        (1.285, 0.004, 0.168, 0.118),  # Mid chest (base of V-collar opening)
        (1.312, 0.005, 0.174, 0.115),  # Ribcage / armpit height
        (1.334, 0.006, 0.182, 0.110),  # Draped over the deltoid (kimono shoulder width)
        (1.348, 0.008, 0.176, 0.106),  # Deltoid crest, already turning over
        (1.362, 0.009, 0.152, 0.098),  # Shoulder dome
        (1.378, 0.011, 0.122, 0.086),  # Upper shoulder roll
        (1.396, 0.013, 0.086, 0.068),  # Trapezius slope
        (1.416, 0.014, 0.062, 0.056),  # Narrow collar ring, fully hidden inside the scarf cowl
    ]

    N_SEG = 16
    grid = []
    for li, (z, cy, rx, ry) in enumerate(z_levels):
        # Determine angular span [ang_start .. ang_end] so:
        # At chest/collar (Z > 1.24), lapels open into a crisp diagonal V-neck!
        # At waist/hem (Z <= 1.24), outer left panel overlaps past front centerline (-pi/2) to x = -0.055!
        if z > 1.24:
            open_frac = (z - 1.24) / (1.428 - 1.24)  # 0 at Z=1.24 -> 1 at Z=1.428
        else:
            open_frac = 0.0

        # Front center is angle = -pi/2 (which equals +3*pi/2).
        # Let angle sweep counter-clockwise from inner right front edge (~ -pi/2 - 0.25)
        # around +X? Wait:
        # cos(-pi/2) = 0, sin(-pi/2) = -1 (Front -Y).
        # Increasing angle goes: 0 (+X, char Left) -> +pi/2 (+Y, Back) -> pi (-X, char Right) -> 3*pi/2 (-Y, Front).
        # So if we sweep from ang_start (on Front-Left, under-lapel) -> +X -> Back (+Y) -> -X -> ang_end (on Front, outer lapel):
        # Wait: in kimono wrap, char's LEFT side (+X, viewer's right) crosses OVER char's RIGHT side (-X, viewer's left),
        # OR char's RIGHT side crosses over? Let's check ref_front.png!
        # Looking at ref_front.png:
        # Viewer's left (-X, char's right) collar band goes CONTINUOUSLY from viewer's-left neck diagonally DOWN-RIGHT to viewer's-right waist!
        # Viewer's right (+X, char's left) collar tucks UNDER it at the center V!
        # And below the belt, the split opening is slightly right-of-center / centered!
        # Let's match ref_front.png 100%:
        # Char's RIGHT lapel (-X, viewer's left) is ON TOP, crossing diagonally from (-X neck) to (+X lower chest),
        # and at the lower skirt hem (Z < 1.02) splitting slightly open at center-front!

        # Sweep `ang` from under-lapel (Front, near x = -0.04 at waist, opening toward +X neck at Z=1.428)
        # counter-clockwise: Front -> +X (char Left) -> +Y (Back) -> -X (char Right) -> Front outer lapel!
        if z >= 1.24:
            ang_start = -math.pi * 0.5 + 0.10 + 0.52 * open_frac   # moves toward +X neck as Z rises
            ang_end   =  math.pi * 1.5 + 0.28 - 0.82 * open_frac   # outer lapel sweeps from +X chest back to -X neck!
        elif z < 1.02:
            # Lower tunic split below belt (small V-slit at front center matching ref_front!)
            slit = (1.02 - z) / (1.02 - 0.845)
            ang_start = -math.pi * 0.5 + 0.05 + 0.14 * slit
            ang_end   =  math.pi * 1.5 + 0.22 - 0.30 * slit
        else:
            ang_start = -math.pi * 0.5 + 0.05
            ang_end   =  math.pi * 1.5 + 0.22

        row = []
        for si in range(N_SEG + 1):
            u = si / N_SEG
            ang = ang_start + (ang_end - ang_start) * u
            # Outer overlap layer pushes radially outward by up to +7 mm over the under-layer so there is zero self-intersection!
            overlap_push = 0.007 * max(0.0, (u - 0.78) / 0.22)
            # Subtle vertical fold pleats around tunic hem & chest
            pleat = 0.004 * math.sin(u * math.pi * 6.0) * (1.0 if z < 1.0 else 0.4)
            r_x = rx + overlap_push + pleat
            r_y = ry + overlap_push + pleat
            px = math.cos(ang) * r_x
            py = cy + math.sin(ang) * r_y
            row.append(Vector((px, py, z)))
        grid.append(row)

    # Give the wrap tunic crisp cloth thickness at the collar & hem by solidifying / rim-extruding or building outer+rim!
    v_outer, f_outer = mu.loft_rings(bm, grid, closed_ring=False, uv_rect=(0.02, 0.02, 0.48, 0.48))

    # Add raised kimono collar band trim along both inner & outer lapel edges (si=0 and si=N_SEG for li>=3)
    for edge_idx, dir_sign in [(0, -1.0), (N_SEG, 1.0)]:
        band_outer = []
        band_inner = []
        for li in range(2, len(z_levels)):
            p = grid[li][edge_idx]
            nrm = Vector((p.x, p.y - 0.006, 0.0)).normalized()
            band_outer.append(p + nrm * 0.004)
            # Offset along the lapel tangent for a ~1.7 cm wide kimono collar band, then push slightly
            # outward so the band lies cleanly ON the tunic instead of sinking into it (no z-fighting).
            tang = Vector((-nrm.y, nrm.x, 0.0)) * (-dir_sign)
            band_inner.append(p + nrm * 0.0068 + tang * 0.017)
        mu.loft_rings(bm, [band_outer, band_inner], closed_ring=False, uv_rect=(0.05, 0.42, 0.45, 0.48))

    # Wide kimono-style short sleeves on both arms.
    # The root rings are HORIZONTAL and pulled inboard so they stay buried under the tunic
    # shoulder dome; the rings progressively tilt to become perpendicular to the arm axis further
    # down. Without this flattening the tilted root ring poked up past the dome as a hard
    # "shoulder wing" point in every 3/4 and side view.
    sleeve_specs = [
        # (t, rx, ry, dz, flat, in_x)
        (-0.05, 0.028, 0.026, -0.050, 0.16, 0.72),  # Root cap, deep inside the torso
        (-0.02, 0.036, 0.033, -0.042, 0.28, 0.84),  # Buried under the tunic dome
        ( 0.02, 0.042, 0.038, -0.032, 0.46, 0.96),  # Just emerging at the deltoid
        ( 0.06, 0.049, 0.045, -0.024, 0.66, 1.00),
        ( 0.12, 0.056, 0.051, -0.016, 0.86, 1.00),
        ( 0.20, 0.060, 0.054, -0.010, 1.00, 1.00),
        ( 0.30, 0.058, 0.052, -0.012, 1.00, 1.00),
        ( 0.38, 0.052, 0.047, -0.014, 1.00, 1.00),
        ( 0.44, 0.049, 0.045, -0.016, 1.00, 1.00),  # Kimono sleeve mouth, hangs over the black band
        ( 0.452, 0.0425, 0.0395, -0.016, 1.00, 1.00),  # Cuff lip turn-under
        ( 0.487, 0.0330, 0.0315, -0.016, 1.00, 1.00),  # Return lip slid INSIDE the forearm wrap
    ]
    for sign in (-1.0, 1.0):
        s_rings = []
        for t, rx, ry, dz, flat, in_x in sleeve_specs:
            d_sh = (arm_centerline_point(sign, 0.10) - arm_centerline_point(sign, 0.0)) / 0.10
            c = arm_centerline_point(sign, max(0.0, t)) + d_sh * min(0.0, t) + Vector((0.0, 0.0, dz))
            c.x *= in_x
            ring = make_oriented_limb_ring(c, d_sh, rx, ry, n=12)
            for v in ring:
                v.z = c.z + (v.z - c.z) * flat
            s_rings.append(ring)
        mu.loft_rings(bm, s_rings, closed_ring=True, uv_rect=(0.02, 0.02, 0.48, 0.48))

    obj = mu.create_mesh_object("Clothing_Tunic", bm, "Clothing", mat=mats["Mat_Tunic"], auto_smooth_deg=None)
    bm.free()
    return obj


def build_neck_scarf(mats):
    """
    Checklist #5: Thick, dark charcoal, rolled cowl wrapping the neck, rising to just under
    the jaw (Z=1.40 .. 1.525 m), with 4 big sculpted folds! Flat-shaded per spec.
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # 4 distinct overlapping cloth cowl folds with subtle crease valleys so it reads as soft thick draped cloth, not hard fins!
    # Base ring sits cleanly OVER the tunic shoulder & leather baldric strap (rx=0.172, ry=0.136) so ZERO tunic/strap polygons poke through!
    N = 14
    fold_profiles = [
        # (z_front, z_back, rx, ry_f, ry_b, cy)
        # A neck cowl measured off ref_front.png. Two things matter for the "long neck" read:
        #   1) the cloth must be SHORT and WIDE at the base, and
        #   2) the top opening must CLOSE IN around the neck (r=0.068) instead of staying nearly as
        #      wide as the base. The old stack ended with a 0.094 opening around a 0.048 neck, so
        #      you looked down into a wide well and the bare neck above it read as far too long.
        # The back edge rides ~30 mm higher so the cowl closes over the nape to the hairline,
        # exactly as drawn in ref_back.png, without rising into the jaw in front.
        (1.392, 1.398, 0.100, 0.084, 0.086, 0.010),  # Inward-rolled bottom lip
        (1.396, 1.414, 0.124, 0.104, 0.114, 0.011),  # Widest fold, resting on the shoulders
        (1.400, 1.428, 0.121, 0.102, 0.113, 0.012),  # Fold 1 crest
        (1.412, 1.440, 0.113, 0.096, 0.108, 0.012),  # Crease 1
        (1.424, 1.456, 0.106, 0.091, 0.103, 0.013),  # Fold 2 crest
        (1.436, 1.472, 0.096, 0.084, 0.096, 0.013),  # Crease 2
        (1.456, 1.492, 0.082, 0.074, 0.086, 0.014),  # Fold 3 crest
        (1.470, 1.506, 0.074, 0.068, 0.078, 0.014),  # Crease 3
        (1.492, 1.524, 0.069, 0.064, 0.070, 0.014),  # Top rim: under the jaw in front, at the hairline behind
        (1.488, 1.518, 0.058, 0.054, 0.062, 0.014),  # Inner rolled lip against the neck
        (1.470, 1.506, 0.050, 0.047, 0.054, 0.013),  # Deep inner shadow collar
    ]

    rings = []
    for fi, (zf, zb, rx, ryf, ryb, cy) in enumerate(fold_profiles):
        pts = []
        for k in range(N):
            ang = -math.pi * 0.5 + 2.0 * math.pi * (k / N)
            ca, sa = math.cos(ang), math.sin(ang)
            # Blend z from front (sa=-1 -> zf) to back (sa=+1 -> zb)
            w_back = 0.5 * (sa + 1.0)
            z = zf + (zb - zf) * w_back
            # Asymmetric organic cloth wave so folds look hand-draped, not lathe-turned
            asym = 0.005 * math.sin(ang * 2.0 + fi * 0.8)
            x = ca * (rx + asym)
            y = cy + (sa * (ryf + asym) if sa < 0 else sa * (ryb + asym))
            pts.append(Vector((x, y, z)))
        rings.append(pts)

    mu.loft_rings(bm, rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.52, 0.78, 0.96, 0.98))
    obj = mu.create_mesh_object("Clothing_Scarf", bm, "Clothing", mat=mats["Mat_CapeScarf"], auto_smooth_deg=None)
    bm.free()
    return obj


# ---------------------------------------------------------------------------------------------
# Baggy pants cross-section tables (shared with the bandage / strap builders below so every
# overlay can be placed strictly OUTSIDE the pant surface -> zero cloth phasing!)
# ---------------------------------------------------------------------------------------------
N_LEG = 12
PANT_R_CUFF = 0.0555       # Snug dark gathered cuff band radius (Z = 0.394 .. 0.440)
PANT_R_CUFF_Y = 0.0575
PANT_R_LIP = 0.0320        # Inner return lip that tucks INSIDE the white calf wrap top

# (z, rx, ry, fold_amp) - scanned bottom (cuff) to top (hip), see build_baggy_pants docstring
PANT_LEG_STATIONS = [
    (0.386, PANT_R_LIP * 0.97, PANT_R_LIP * 1.03, 0.0000),  # Inner return lip (hidden inside calf wrap)
    (0.394, PANT_R_CUFF, PANT_R_CUFF_Y, 0.0000),            # Level lower rim of the dark gathered cuff
    (0.440, PANT_R_CUFF * 1.02, PANT_R_CUFF_Y * 1.02, 0.0000),  # Top of the crisp cylindrical cuff band
    (0.470, 0.1030, 0.1010, 0.0025),                        # Cloth gathers outward into the lantern billow
    (0.512, 0.1150, 0.1110, 0.0060),                        # Maximum lower-thigh billow
    (0.575, 0.1120, 0.1090, 0.0055),                        # Mid thigh baggy volume
    (0.655, 0.1045, 0.1030, 0.0040),                        # Upper-mid thigh
    (0.722, 0.0985, 0.0985, 0.0025),                        # Thigh strap zone (cinched on Right leg -X)
    (0.768, 0.1000, 0.0995, 0.0025),                        # Upper thigh strap zone
    (0.828, 0.0930, 0.0910, 0.0015),                        # Hip socket merge
    (0.872, 0.0720, 0.0740, 0.0000),                        # Narrowed hip root tucked inside tunic hem
]


def pant_out_shift(sign, z):
    """Gentle outward flare of the baggy pant silhouette, zero at the cuff and at the hip root."""
    if z <= 0.440 or z >= 0.830:
        return 0.0
    if z <= 0.470:
        return sign * 0.014 * ((z - 0.440) / 0.030)
    if z <= 0.620:
        return sign * 0.014
    return sign * 0.014 * (0.830 - z) / 0.210


def pant_cinch(sign, z):
    """Slight cinch under the two white thigh bandage bands on the character's RIGHT leg (-X)."""
    return 0.90 if (sign < 0 and 0.700 <= z <= 0.780) else 1.0


def pant_profile(sign, z):
    """
    Exact outer pant surface at height `z` on leg `sign` (+1 = character's left, -1 = right).
    Returns (center Vector, rx_max, ry_max) where the radii already include the pleat crest,
    so any strap/bandage placed at radius + margin is guaranteed to sit outside the cloth.
    """
    st = PANT_LEG_STATIONS
    z = max(st[0][0], min(st[-1][0], z))
    for i in range(len(st) - 1):
        z0, rx0, ry0, f0 = st[i]
        z1, rx1, ry1, f1 = st[i + 1]
        if z0 <= z <= z1:
            t = 0.0 if z1 == z0 else (z - z0) / (z1 - z0)
            rx = rx0 + (rx1 - rx0) * t
            ry = ry0 + (ry1 - ry0) * t
            f = f0 + (f1 - f0) * t
            cinch = pant_cinch(sign, z)
            return (
                leg_center_at_z(sign, z) + Vector((pant_out_shift(sign, z), 0.0, 0.0)),
                rx * cinch + f,
                ry * cinch + f,
            )
    return leg_center_at_z(sign, z), st[-1][1], st[-1][2]


CALF_WRAP_Z_BOT = 0.138     # Tucked down inside the ankle-high sandal boot cuff
CALF_WRAP_Z_TOP = 0.412     # Hidden up INSIDE the snug dark pant cuff (whose rim is at Z=0.394)


def calf_wrap_rings(sign, n_steps=9):
    """
    White spiral calf bandage wrap for one leg, from the ankle up to just under the knee.
    Every ring stays strictly INSIDE the dark baggy-pant cuff at the top (pant cuff radius is
    0.0555 there, the wrap peaks at 0.0450) so the cuff rim at Z=0.394 covers the wrap with a
    clean continuous silhouette and absolutely zero sawtooth clipping.
    """
    rings = []
    for si in range(n_steps + 1):
        frac = si / n_steps
        z = CALF_WRAP_Z_BOT + (CALF_WRAP_Z_TOP - CALF_WRAP_Z_BOT) * frac
        c = leg_center_at_z(sign, z)
        # Anatomical calf swell + stepped spiral overlap ridges
        swell = 0.0165 * math.sin(frac * math.pi * 0.85)
        ridge = 0.0020 if si % 2 == 1 else 0.0005
        # Slightly slimmer at the very bottom so it slides inside the sandal boot cuff (r=0.045)
        rx = 0.0355 + swell + ridge - 0.0030 * (1.0 - frac)
        ry = 0.0385 + swell + ridge - 0.0015 * (1.0 - frac)
        pts = []
        # The spiral tilt fades out at BOTH ends so the ankle and cuff rims are perfectly level;
        # a tilted top ring is what produced the wavy / ragged-looking cuff junction.
        tilt = 0.0028 * min(1.0, frac * 4.0) * min(1.0, (1.0 - frac) * 5.0)
        for k in range(8):
            ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 8.0)
            z_sp = z + tilt * math.cos(ang) * sign
            pts.append(Vector((c.x + math.cos(ang) * rx, c.y + math.sin(ang) * ry, z_sp)))
        rings.append(pts)
    return rings


def build_baggy_pants(mats):
    """
    Checklist #18: Black/very dark-grey baggy shinobi pants, billowy at the thigh and narrowing
    into a crisp gathered cuff just below the knee (Z=0.394..0.440 m) that sits level and directly
    on top of the white calf bandage wrap - exactly as drawn in ref_front.png / ref_back.png.
    """
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")

    # 1. Unified Pelvis/Crotch Block (Z = 0.760 .. 0.908 m), tucked strictly INSIDE the flared tunic hem
    pelvis_specs = [
        (0.760, 0.006, 0.168, 0.106),  # Wide baggy low-drop shinobi crotch base
        (0.835, 0.006, 0.152, 0.100),  # Hip volume just below the tunic hem
        (0.908, 0.006, 0.130, 0.086),  # Upper pelvis, fully hidden inside the tunic
    ]
    p_rings = []
    for z, cy, rx, ry in pelvis_specs:
        pts = []
        for k in range(12):
            ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 12.0)
            ca, sa = math.cos(ang), math.sin(ang)
            saddle = 0.018 if (z < 0.78 and abs(ca) < 0.25) else 0.0
            pts.append(Vector((ca * rx, cy + sa * (ry - saddle), z + saddle * 1.4)))
        p_rings.append(pts)
    mu.loft_rings(bm, p_rings, closed_ring=True, cap_start=True, cap_end=True)

    # 2. Left & Right billowy pant legs
    for sign in (-1.0, 1.0):
        l_rings = []
        for si, (z, rx, ry, f_amp) in enumerate(PANT_LEG_STATIONS):
            c = leg_center_at_z(sign, z) + Vector((pant_out_shift(sign, z), 0.0, 0.0))
            cinch = pant_cinch(sign, z)
            pts = []
            for k in range(N_LEG):
                ang = -math.pi * 0.5 + 2.0 * math.pi * (k / N_LEG)
                ca, sa = math.cos(ang), math.sin(ang)
                # Three soft vertical/diagonal shinobi pleat ridges around the thigh volume only.
                # The cuff rings (f_amp = 0) stay perfectly circular, which is what makes the cuff
                # rim read as a clean cylinder sitting on the wrap instead of a faceted polygon.
                pleat = f_amp * math.cos(3.0 * ang + sign * 0.6 + si * 0.25)
                px = c.x + ca * (rx * cinch + pleat)
                if sign > 0:
                    px = max(0.013, px)
                else:
                    px = min(-0.013, px)
                py = c.y + sa * (ry * cinch + pleat)
                # Cuff rings (Z <= 0.44) stay perfectly level: no droop, no jagged teeth.
                pts.append(Vector((px, py, z)))
            l_rings.append(pts)
        mu.loft_rings(bm, l_rings, closed_ring=True, cap_start=True, cap_end=True)

    obj = mu.create_mesh_object("Clothing_Pants", bm, "Clothing", mat=mats["Mat_DarkCloth"], auto_smooth_deg=None)
    bm.free()
    return obj


def build_bandages_and_glove(mats):
    """
    Checklist #15, #16, #19, #21 (Flat shading per spec!):
    - #15: White/cream bandage wraps on BOTH forearms from wrist to just below elbow, built with
      stepped spiral band ridges + UV mapping for hand-painted wrap lines; on character's RIGHT hand (-X, viewer's left),
      bandage wrap continues down over the palm to the knuckles!
    - #16: Black fingerless glove on character's LEFT hand (+X, viewer's right) covering the back/front of palm
      and thumb base while leaving all 5 fingers open!
    - #19: Two white bandage bands (~2 cm wide each, thin dark gap between them) wrapped around upper thigh
      on character's RIGHT leg (-X, viewer's left).
    - #21: White/cream calf bandage wraps from ankle (Z=0.145, inside sandal cuff) up to just below knee (Z=0.402)
      on BOTH legs, rendered with stepped spiral ridges.
    """
    bm_band = bmesh.new()
    uv_b = bm_band.loops.layers.uv.new("UVMap")

    # 1. Bare forearm, reached by BOTH wraps (see "arm continuity" below).
    for sign in (-1.0, 1.0):
        core = []
        for k in range(9):
            t = 0.47 + (1.00 - 0.47) * (k / 8.0)
            c = arm_centerline_point(sign, t)
            tang = arm_centerline_point(sign, min(1.0, t + 0.03)) - arm_centerline_point(sign, max(0.0, t - 0.03))
            r = 0.0335 - 0.0090 * ((t - 0.47) / 0.53) ** 0.85
            core.append(make_oriented_limb_ring(c, tang, r, r * 0.96, n=8))
        mu.loft_rings(bm_band, core, closed_ring=True, cap_start=True, cap_end=True,
                      uv_rect=(0.52, 0.52, 0.98, 0.76))

    # 2. Forearm Spiral Bandage Wraps on BOTH arms.
    #    ARM LAYERING (matches ref_front.png): olive kimono sleeve (ends t=0.44) -> visible black
    #    undershirt band (t=0.44..0.52) -> white wrap (starts t=0.52, swallowing the black sleeve's
    #    tapered tip at t=0.55). The wrap root ring is fat enough to close the sleeve mouth, so
    #    there is no bare skin and no floating segment anywhere on the arm.
    for sign in (-1.0, 1.0):
        n_bands = 7
        rings = []
        for bi in range(n_bands * 2 + 1):
            frac = bi / (n_bands * 2)
            t = 0.52 + 0.48 * frac
            c = arm_centerline_point(sign, t)
            tang = arm_centerline_point(sign, min(1.0, t + 0.03)) - arm_centerline_point(sign, max(0.0, t - 0.03))
            # Root ring is fat (0.0425) so it covers the black sleeve tip (r=0.033) with clearance
            # and tucks up inside the olive sleeve mouth (r=0.049 at t=0.44).
            r_base_x = 0.0425 * (1.0 - frac) + 0.0265 * frac
            r_base_y = 0.0400 * (1.0 - frac) + 0.0220 * frac
            ridge = 0.0022 if (bi % 2 == 1) else 0.0005
            # Slight diagonal tilt of each bandage ring for genuine spiral-wrap silhouette
            c_tilted = c + Vector((0.0, 0.0, 0.003 * math.sin(bi * 1.1)))
            rings.append(make_oriented_limb_ring(c_tilted, tang, r_base_x + ridge, r_base_y + ridge, n=8))
        mu.loft_rings(bm_band, rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.52, 0.52, 0.98, 0.76))

    # Right Hand (-X, viewer's left) bandage wrap extending from wrist down to the knuckles (Checklist #16)!
    _build_palm_shell(bm_band, sign=-1.0, thickness_offset=0.0025, uv_rect=(0.52, 0.52, 0.75, 0.75))

    # 2. Checklist #19: TWO White Bandage Bands on Character's RIGHT Upper Thigh (sign = -1.0, viewer's left)
    # Each band ~2.2 cm wide with a ~1.4 cm dark gap showing pants between them (Z=0.742..0.766 and Z=0.704..0.728)
    for z_bot, z_top in [(0.690, 0.714), (0.730, 0.754)]:
        band_rings = []
        for z, pad in [(z_bot, 0.0015), (0.5*(z_bot+z_top), 0.0045), (z_top, 0.0015)]:
            c, prx, pry = pant_profile(-1.0, z)
            pts = []
            for k in range(12):
                ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 12.0)
                ca, sa = math.cos(ang), math.sin(ang)
                z_slant = z - 0.004 * ca
                px = min(-0.052, c.x + ca * (prx + pad))
                py = c.y + sa * (pry + pad)
                pts.append(Vector((px, py, z_slant)))
            band_rings.append(pts)
        mu.loft_rings(bm_band, band_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.52, 0.52, 0.98, 0.62))

    # 3. Checklist #21: White/Cream Spiral Calf Bandage Wraps on BOTH legs
    #    (Z = 0.145 ankle -> Z = 0.412, i.e. the top of the wrap is hidden UP INSIDE the snug dark
    #    pant cuff and its lower rim at Z=0.394 covers it completely: zero skin gap, zero clipping!)
    for sign in (-1.0, 1.0):
        mu.loft_rings(bm_band, calf_wrap_rings(sign), closed_ring=True,
                      cap_start=False, cap_end=False, uv_rect=(0.52, 0.52, 0.98, 0.76))

    band_obj = mu.create_mesh_object("Clothing_Bandages", bm_band, "Clothing", mat=mats["Mat_Bandages"], auto_smooth_deg=None)
    bm_band.free()

    # 4. Checklist #16: Black Fingerless Glove on Character's LEFT Hand (+X, viewer's right)
    bm_glove = bmesh.new()
    bm_glove.loops.layers.uv.new("UVMap")
    _build_palm_shell(bm_glove, sign=1.0, thickness_offset=0.0032, uv_rect=(0.05, 0.05, 0.25, 0.25))
    glove_obj = mu.create_mesh_object("Clothing_LeftGlove", bm_glove, "Clothing", mat=mats["Mat_DarkCloth"], auto_smooth_deg=None)
    bm_glove.free()

    return band_obj, glove_obj


def _build_palm_shell(bm, sign, thickness_offset=0.003, uv_rect=(0, 0, 1, 1)):
    """Build a clean fitted fingerless glove / knuckle-bandage shell over palm + thumb base."""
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

    # The shell STARTS BEHIND the wrist (d = -0.014) so its first ring is buried inside the
    # forearm wrap's last ring, then it opens over the knuckles. (Shifting these forwards instead
    # of extending backwards left a bare wrist between the wrap and the knuckle band.)
    sections = [
        (-0.014, 0.0255 + thickness_offset, 0.0160 + thickness_offset),  # Buried in the wrist wrap
        ( 0.014, 0.0360 + thickness_offset, 0.0180 + thickness_offset),
        ( 0.048, 0.0425 + thickness_offset, 0.0170 + thickness_offset),
        ( 0.078, 0.0435 + thickness_offset, 0.0150 + thickness_offset),  # Knuckle band edge
    ]
    rings = []
    for d, hs, hp in sections:
        rings.append([
            hpt(d,  hs,       -hp * 0.72),
            hpt(d,  hs * 0.4, -hp),
            hpt(d, -hs * 0.4, -hp),
            hpt(d, -hs,       -hp * 0.72),
            hpt(d, -hs,        hp * 0.72),
            hpt(d, -hs * 0.4,  hp),
            hpt(d,  hs * 0.4,  hp),
            hpt(d,  hs,        hp * 0.72),
        ])
    mu.loft_rings(bm, rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=uv_rect)

    # Short thumb-base wrap cuff leaving thumb tip open
    t_rings = []
    for d, s, p_off, r in [
        (0.024, 0.034, 0.004, 0.0115),
        (0.048, 0.049, 0.010, 0.0105),
    ]:
        c = hpt(d, s, p_off)
        t_rings.append([
            c + spread_fwd * r - palm_in * r,
            c - spread_fwd * r - palm_in * r,
            c - spread_fwd * r + palm_in * r,
            c + spread_fwd * r + palm_in * r,
        ])
    mu.loft_rings(bm, t_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=uv_rect)


def build_belt_and_shoulder_strap(mats):
    """
    Checklist #8 & #9 (Leather base layers; knots/tassels/pouches/buckles detailed in Phase 5,
    plus chest square buckle & sandal buckles included cleanly):
    - #9: Wide brown leather waist belt at Z=1.015..1.095 m (wide inner obi + narrower outer strap + belt keeper loops)
    - #8: Brown leather diagonal shoulder strap crossing chest from character's LEFT shoulder (+X, viewer's right)
      diagonally down to RIGHT hip (-X, viewer's left) and continuing across the BACK! Includes square metal chest buckle!
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Wide Brown Leather Waist Belt (matching "Belt & Pouch" detail panel: wide base belt + central cinch strap)
    belt_specs = [
        (1.012, 0.005, 0.144, 0.105),  # Bottom edge
        (1.016, 0.005, 0.150, 0.110),  # Wide belt lower bevel
        (1.090, 0.005, 0.150, 0.110),  # Wide belt upper bevel
        (1.094, 0.005, 0.143, 0.104),  # Top edge
    ]
    b_rings = [mu.ellipse_ring(0.0, cy, z, rx, ry, n=14, phase=-math.pi*0.5) for (z, cy, rx, ry) in belt_specs]
    mu.loft_rings(bm, b_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.04, 0.28, 0.46, 0.38))

    # Central narrower leather strap layered over the wide belt (Z=1.038..1.068)
    inner_strap = [
        (1.036, 0.005, 0.151, 0.111),
        (1.040, 0.005, 0.155, 0.115),
        (1.066, 0.005, 0.155, 0.115),
        (1.070, 0.005, 0.151, 0.111),
    ]
    s_rings = [mu.ellipse_ring(0.0, cy, z, rx, ry, n=14, phase=-math.pi*0.5) for (z, cy, rx, ry) in inner_strap]
    mu.loft_rings(bm, s_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.04, 0.28, 0.46, 0.38))

    # 2. Diagonal Brown Leather Shoulder Baldric Strap (Checklist #8):
    # Crosses the chest from the RIGHT hip (-X, viewer's left) up over the LEFT shoulder (+X),
    # then down the back to the same hip. The over-shoulder crossing is lifted to Z=1.392 and
    # pushed outboard to X=0.150 so the ribbon rides cleanly ON TOP of the tunic shoulder dome
    # (rx<=0.10 above Z=1.39) and outside the scarf cowl (rx<=0.078) - zero phasing either side.
    baldric_pts = []
    N_BAL = 30
    for i in range(N_BAL):
        th = 2.0 * math.pi * (i / N_BAL)
        u = math.cos(th)          # +1 at the left shoulder, -1 at the right hip
        v = math.sin(th)          # +1 on the front (-Y), -1 on the back (+Y)
        # Rise smoothly toward the shoulder, then lift sharply so the strap clears the dome.
        shoulder_lift = 0.025 * max(0.0, (u - 0.55) / 0.45) ** 2
        z = 1.240 + 0.127 * u + shoulder_lift
        x = -0.018 + 0.168 * u - 0.016 * v
        if z < 1.18:
            t_hip = max(0.0, (1.18 - z) / 0.12)          # 0 at the belt -> 1 at the hip tip
            rx_surf = 0.150 - 0.030 * (t_hip ** 2)        # taper the apex into the belt
            ry_surf = 0.114 - 0.020 * (t_hip ** 2)
        elif z < 1.30:
            rx_surf, ry_surf = 0.182, 0.132
        elif z < 1.392:
            f_up = (z - 1.30) / 0.092
            rx_surf = 0.188 + 0.034 * f_up
            ry_surf = 0.130 + 0.030 * f_up
        elif v >= 0:
            # FRONT over-the-shoulder (v>0 => -Y): rides well outside the tunic dome so the
            # chest run stays visible all the way up onto the shoulder.
            rx_surf, ry_surf = 0.196, 0.146
        else:
            # BACK over-the-shoulder: tucks UNDER the cape mantle (hidden, exactly as on the sheet)
            rx_surf, ry_surf = 0.150, 0.108
        x_clamped = max(-rx_surf * 0.96, min(rx_surf * 0.96, x))
        y_mag = math.sqrt(max(0.04, 1.0 - (x_clamped / rx_surf) ** 2)) * ry_surf
        # Fade the fore/aft amplitude to ~0 at the shoulder crest: the strap must ride ON the
        # shoulder there, not swing to the body's mid-plane which buried it inside the tunic dome.
        y_fade = 1.0 - 0.88 * max(0.0, u) ** 6
        y = 0.006 + (-y_mag if v >= 0 else y_mag) * y_fade
        baldric_pts.append(Vector((x_clamped, y, z)))

    # Extrude baldric curve as a thick 4-sided leather strap ribbon (width 3.6 cm, thickness 6 mm)
    strap_rings = []
    half_w = 0.018
    thick = 0.006
    for i in range(N_BAL):
        p = baldric_pts[i]
        tang = (baldric_pts[(i + 1) % N_BAL] - baldric_pts[(i - 1) % N_BAL]).normalized()
        out_nrm = Vector((p.x, p.y - 0.006, 0.12 * (p.z - 1.25))).normalized()
        side = tang.cross(out_nrm).normalized()
        p_in = p + out_nrm * 0.002
        p_out = p + out_nrm * (0.002 + thick)
        strap_rings.append([
            p_in  - side * half_w,
            p_out - side * (half_w * 0.92),
            p_out + side * (half_w * 0.92),
            p_in  + side * half_w,
        ])
    strap_rings.append(strap_rings[0])
    strap_coords = [[ Vector(v) for v in r ] for r in strap_rings]
    mu.loft_rings(bm, strap_coords, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.04, 0.28, 0.46, 0.36))

    # Secondary left-chest-to-rib leather strap visible in ref_front.png (sits cleanly outside tunic!)
    sec_pts = []
    for k in range(7):
        f = k / 6.0
        z = 1.325 - 0.175 * f
        x = 0.082 + 0.082 * (f ** 0.85)
        rx_s, ry_s = 0.180, 0.128
        ym = math.sqrt(max(0.02, 1.0 - min(0.98, x / rx_s) ** 2)) * ry_s
        y = 0.005 - ym
        sec_pts.append(Vector((x, y, z)))
    sec_rings = []
    for k, p in enumerate(sec_pts):
        k0, k1 = max(0, k - 1), min(len(sec_pts) - 1, k + 1)
        tang = (sec_pts[k1] - sec_pts[k0]).normalized()
        out_n = Vector((p.x, p.y - 0.005, 0.0)).normalized()
        side = tang.cross(out_n).normalized()
        sec_rings.append([
            p + out_n * 0.001 - side * 0.015,
            p + out_n * 0.006 - side * 0.014,
            p + out_n * 0.006 + side * 0.014,
            p + out_n * 0.001 + side * 0.015,
        ])
    mu.loft_rings(bm, sec_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.04, 0.28, 0.46, 0.36))

    # Square Metal Chest Buckle on the diagonal strap at upper-left chest (+X=+0.078, Z=1.335)
    _add_square_buckle(
        bm,
        center=Vector((0.070, -0.134, 1.330)),
        normal=Vector((0.36, -0.92, 0.16)).normalized(),
        up_dir=Vector((0.52, 0.28, 0.80)).normalized(),
        outer_w=0.046, outer_h=0.042, rim=0.0075, thick=0.007,
        uv_rect=(0.82, 0.04, 0.96, 0.18),  # Metal swatch UV region in atlas!
    )

    obj = mu.create_mesh_object("Clothing_Belt_Straps", bm, "Clothing", mat=mats["Mat_Leather"], auto_smooth_deg=None)
    bm.free()
    return obj


def _add_square_buckle(bm, center, normal, up_dir, outer_w, outer_h, rim, thick, uv_rect):
    """Build a crisp 3D hollow square frame buckle + center prong bar in pure quads."""
    uv_layer = bm.loops.layers.uv.verify()
    nrm = normal.normalized()
    up = (up_dir - nrm * up_dir.dot(nrm)).normalized()
    rt = up.cross(nrm).normalized()

    hw, hh = outer_w * 0.5, outer_h * 0.5
    iw, ih = hw - rim, hh - rim

    def bpt(x, y, z):
        return center + rt * x + up * y + nrm * z

    # 4 corner pairs around the square frame: loft outerfront -> innerfront -> innerback -> outerback
    corners_outer = [( hw,  hh), (-hw,  hh), (-hw, -hh), ( hw, -hh)]
    corners_inner = [( iw,  ih), (-iw,  ih), (-iw, -ih), ( iw, -ih)]

    ring_back_out  = [bpt(x, y, 0.0)   for (x, y) in corners_outer]
    ring_front_out = [bpt(x, y, thick) for (x, y) in corners_outer]
    ring_front_in  = [bpt(x, y, thick) for (x, y) in corners_inner]
    ring_back_in   = [bpt(x, y, 0.0)   for (x, y) in corners_inner]

    mu.loft_rings(bm, [ring_back_out, ring_front_out, ring_front_in, ring_back_in, ring_back_out],
                  closed_ring=True, cap_start=False, cap_end=False, uv_rect=uv_rect)

    # Center metal prong pin
    prong_rings = [
        [bpt(-0.003, -ih, thick*0.4), bpt(0.003, -ih, thick*0.4), bpt(0.003, -ih, thick*1.05), bpt(-0.003, -ih, thick*1.05)],
        [bpt(-0.0025, ih*0.9, thick*0.5), bpt(0.0025, ih*0.9, thick*0.5), bpt(0.0025, ih*0.9, thick*1.15), bpt(-0.0025, ih*0.9, thick*1.15)],
    ]
    mu.loft_rings(bm, prong_rings, closed_ring=True, cap_start=True, cap_end=True, uv_rect=uv_rect)


def build_shinobi_sandals(mats):
    """
    Checklist #22: Black shinobi sandals matching the "Shinobi Sandals (side / front)" detail panel:
    - Thick flat sole (Z = 0.000 .. 0.019 m) with subtle heel/midfoot tread step
    - Open toes showing all 5 bare toes cleanly at the front
    - Open bare heel cutout at the back & arch cutout on the sides
    - Ankle-high boot cuff (rising to Z = 0.175 m) wrapping over the bottom of the white calf bandages
    - Outer leather ankle strap + vertical rectangular buckle on the lateral side (in Mat_Leather object or UV swatch)!
    """
    bm_sandal = bmesh.new()
    bm_sandal.loops.layers.uv.new("UVMap")

    bm_strap = bmesh.new()
    bm_strap.loops.layers.uv.new("UVMap")

    for sign in (-1.0, 1.0):
        foot_yaw = math.radians(-16.0 * sign)
        rot_z = Matrix.Rotation(foot_yaw, 3, 'Z')
        ankle_xy = Vector((sign * 0.162, 0.032, 0.0))

        def fpt(lx, ly, lz):
            p = rot_z @ Vector((lx, ly, 0.0))
            return Vector((ankle_xy.x + p.x, ankle_xy.y + p.y, lz))

        # 1. Thick flat Shinobi Sole (Z = 0.000 ground contact -> Z = 0.019 footbed)
        # Extends from behind heel (ly = +0.066) to in front of toes (ly = -0.166)
        sole_stations = [
            ( 0.066, 0.034),
            ( 0.030, 0.041),
            (-0.030, 0.044),
            (-0.095, 0.052),
            (-0.142, 0.053),
            (-0.166, 0.040),
        ]
        sole_rings = []
        for ly, hw in sole_stations:
            zb = 0.000
            zt = 0.0140
            sole_rings.append([
                fpt( hw * 0.85, ly, zb),
                fpt( hw,        ly, 0.007),
                fpt( hw * 0.92, ly, zt),
                fpt( 0.0,       ly, zt),
                fpt(-hw * 0.92, ly, zt),
                fpt(-hw,        ly, 0.007),
                fpt(-hw * 0.85, ly, zb),
                fpt( 0.0,       ly, zb),
            ])
        mu.loft_rings(bm_sandal, sole_rings, closed_ring=True, cap_start=True, cap_end=True)

        # 2. Forefoot / Instep Open-Toe Vamp Wrap (covers ly = -0.114 .. -0.015, arching cleanly over foot
        #    while leaving toes [-0.116..-0.158] and back heel [+0.025..+0.058] completely open & visible!)
        vamp_stations = [
            # (ly, hw_bot, hw_top, z_top)
            (-0.114, 0.051, 0.049, 0.043),  # Open-toe front strap edge (right behind bare toes!)
            (-0.082, 0.050, 0.047, 0.054),  # Forefoot strap ridge
            (-0.042, 0.045, 0.043, 0.072),  # Instep arch
            ( 0.002, 0.042, 0.042, 0.098),  # Merge up into ankle boot cuff (leaving heel at ly>+0.024 bare!)
        ]
        vamp_rings = []
        for ly, hwb, hwt, zt in vamp_stations:
            zb = 0.016
            # Open arch shell with inner thickness or closed bottom tucked into sole: closed bottom inside sole (z=0.014) is manifold & clean!
            vamp_rings.append([
                fpt( hwb,        ly, zb),
                fpt( hwt,        ly, zt * 0.65),
                fpt( hwt * 0.65, ly, zt),
                fpt( 0.0,        ly, zt + 0.005),
                fpt(-hwt * 0.65, ly, zt),
                fpt(-hwt,        ly, zt * 0.65),
                fpt(-hwb,        ly, zb),
                fpt( 0.0,        ly, 0.014),
            ])
        mu.loft_rings(bm_sandal, vamp_rings, closed_ring=True, cap_start=False, cap_end=False)

        # 3. Ankle-High Shinobi Boot Cuff (Z = 0.088 .. 0.178 m), wrapping around ankle & heel tendon
        #    Notice in Back View: there is a rounded heel window below Z=0.082 exposing the bare heel!
        cuff_levels = [
            (0.084, 0.042, 0.046,  0.002),  # Lower ankle collar above bare heel cutout
            (0.112, 0.043, 0.046, -0.002),  # Mid ankle crease
            (0.132, 0.044, 0.047, -0.004),  # Strap seat
            (0.148, 0.044, 0.047, -0.005),  # Boot cuff top rim (sits OVER the calf wrap base)
            (0.146, 0.0362, 0.0382, -0.005),  # Inner cuff lip return, tucked INSIDE the calf wrap
        ]
        cuff_rings = []
        for z, rx, ry, ly_off in cuff_levels:
            ring = []
            for k in range(8):
                ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 8.0)
                ring.append(fpt(math.cos(ang) * rx, ly_off + math.sin(ang) * ry, z))
            cuff_rings.append(ring)
        mu.loft_rings(bm_sandal, cuff_rings, closed_ring=True, cap_start=False, cap_end=False)

        # 4. Leather Ankle Strap + Vertical Outer Buckle (matching "Shinobi Sandals" detail panel!)
        # Horizontal leather strap around Z = 0.132 .. 0.156 m
        st_rings = []
        for z, pad in [(0.112, 0.001), (0.115, 0.0035), (0.130, 0.0035), (0.133, 0.001)]:
            ring = []
            for k in range(8):
                ang = -math.pi * 0.5 + 2.0 * math.pi * (k / 8.0)
                ring.append(fpt(math.cos(ang) * (0.0435 + pad), -0.003 + math.sin(ang) * (0.0465 + pad), z))
            st_rings.append(ring)
        mu.loft_rings(bm_strap, st_rings, closed_ring=True, cap_start=False, cap_end=False, uv_rect=(0.04, 0.28, 0.46, 0.36))

        # Vertical elongated leather/metal buckle tab on the OUTER side (lx = sign * 0.053, ly = -0.008, Z = 0.118..0.168)
        bx = sign * 0.052
        b_tab = []
        for z in (0.100, 0.146):
            b_tab.append([
                fpt(bx,              -0.017, z),
                fpt(bx + sign*0.007, -0.016, z),
                fpt(bx + sign*0.007,  0.006, z),
                fpt(bx,               0.007, z),
            ])
        mu.loft_rings(bm_strap, b_tab, closed_ring=True, cap_start=True, cap_end=True, uv_rect=(0.82, 0.04, 0.96, 0.18))

    sandal_obj = mu.create_mesh_object("Clothing_Sandals", bm_sandal, "Clothing", mat=mats["Mat_DarkCloth"], auto_smooth_deg=None)
    bm_sandal.free()

    strap_obj = mu.create_mesh_object("Clothing_SandalStraps", bm_strap, "Clothing", mat=mats["Mat_Leather"], auto_smooth_deg=None)
    bm_strap.free()
    return sandal_obj, strap_obj


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase2.blend")
    mats = mu.ensure_materials()

    build_undershirt(mats)
    build_wrap_tunic(mats)
    build_neck_scarf(mats)
    build_baggy_pants(mats)
    build_bandages_and_glove(mats)
    build_belt_and_shoulder_strap(mats)
    build_shinobi_sandals(mats)

    out_img, v_cnt, t_cnt = mu.render_ortho_checkpoint(
        "PHASE 3: Clothing, Bandages & Sandals", "phase3_checkpoint_clothing.png", samples=16
    )
    _, _, rep = mu.count_scene_triangles()
    for cname, items in rep.items():
        print(f"Collection [{cname}]:")
        for oname, vc, tc in items:
            print(f"  {oname}: {vc} verts, {tc} tris")

    bpy.ops.wm.save_as_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase3.blend")
    print("Phase 3 saved successfully!")
    sys.stdout.flush()
    os._exit(0)
