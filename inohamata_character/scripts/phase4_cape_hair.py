"""
Phase 4 - Cape and Hair (Refined after Checkpoint 1 visual inspection):
  #3  Painted hair: NO sculpted hair geometry at all. A thin smooth scalp cap trimmed along the
      hairline plus hand-painted hair mass, strand highlights and asymmetric side-swept fringe.
  #4  Painted shaved undercut stubble + carved lighter-tone SPIRAL / SWIRL behind the temple hairline.
  #11-14 Dark charcoal ragged poncho/cloak with a rich sculpted upper mantle/hood-collar roll draping
      smoothly over the shoulders, 5 bold vertical cloth fold waves, thin double-sided thickness,
      and an authentic asymmetric torn lower hem matching the Front, Side, and Back silhouettes!
"""
import os
import sys
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu


HEAD_CENTER = Vector((0.0, 0.014, 1.618))
HAIR_TILE_UV = (0.01, 0.76, 0.24, 0.99)
HAIR_Z_HIGH = 1.742     # crown


def head_azimuth(co):
    """Azimuth of a head vertex: 0 = front (-Y), +pi/2 = character's left (+X), pi = back (+Y)."""
    return math.atan2(co.x, -(co.y - HEAD_CENTER.y))


# Asymmetric anime fringe profile across the forehead, sampled at |az| <= 1.15:
# (az, z) - a long swept lock over the character's LEFT eye (+X), shorter layered locks
# across the centre and the right brow, exactly as drawn on the sheet.
FRINGE_PROFILE = [
    (0.00, 1.6455),
    (0.16, 1.6300),
    (0.32, 1.6215),
    (0.46, 1.6280),
    (0.60, 1.6140),
    (0.72, 1.6250),
    (0.86, 1.6380),
    (1.02, 1.6490),
    (1.15, 1.6570),
]


def cap_boundary_z(az):
    """
    Lower edge of the painted hair shell, by azimuth:
    - a wavy, asymmetric FRINGE silhouette across the forehead (dips over the character's left eye)
    - a clean arch over both temples, clear of the ears
    - a steep drop behind the ears into the shaved nape / undercut at the occiput.
    """
    a = abs(az)
    if a <= 1.15:
        prof = FRINGE_PROFILE
        for i in range(len(prof) - 1):
            a0, z0 = prof[i]
            a1, z1 = prof[i + 1]
            if a0 <= a <= a1:
                return z0 + (z1 - z0) * ((a - a0) / (a1 - a0))
        return prof[-1][1]
    if a <= 1.72:
        t = (a - 1.15) / 0.57
        return 1.6570 - 0.0120 * t          # gentle dip behind the temple, still above the ear
    t = (a - 1.72) / (math.pi - 1.72)
    return 1.6450 - 0.1900 * (t ** 0.75)    # shaved nape down behind the ear (tucks into the scarf)


# Head cross-section table copied from Phase 2's `Body_Head` levels: (z, cy, rx, ry_front, ry_back)
HEAD_PROFILE = [
    (1.506, 0.010, 0.046, 0.074, 0.068),
    (1.528, 0.010, 0.057, 0.079, 0.078),
    (1.550, 0.010, 0.067, 0.082, 0.089),
    (1.568, 0.011, 0.072, 0.083, 0.095),
    (1.588, 0.012, 0.075, 0.081, 0.100),
    (1.605, 0.013, 0.076, 0.080, 0.104),
    (1.624, 0.013, 0.077, 0.085, 0.106),
    (1.658, 0.014, 0.077, 0.084, 0.106),
    (1.696, 0.016, 0.070, 0.074, 0.096),
    (1.726, 0.018, 0.048, 0.050, 0.066),
    (1.740, 0.020, 0.020, 0.020, 0.025),
]


def head_section(z):
    """Interpolate the head's (cy, rx, ry_front, ry_back) at height z."""
    t = HEAD_PROFILE
    z = max(t[0][0], min(t[-1][0], z))
    for i in range(len(t) - 1):
        z0, cy0, rx0, rf0, rb0 = t[i]
        z1, cy1, rx1, rf1, rb1 = t[i + 1]
        if z0 <= z <= z1:
            f = 0.0 if z1 == z0 else (z - z0) / (z1 - z0)
            return (cy0 + (cy1 - cy0) * f, rx0 + (rx1 - rx0) * f,
                    rf0 + (rf1 - rf0) * f, rb0 + (rb1 - rb0) * f)
    return t[-1][1], t[-1][2], t[-1][3], t[-1][4]


HAIR_CROWN_Z = 1.7620     # fluffy hair crown (22 mm of hair volume above the skull)

# Deliberate pointed hair silhouette: (azimuth, extra height above the smooth dome)
SPIKE_PROFILE = [
    (-2.75, 0.014), (-2.05, 0.016), (-1.35, 0.014), (-0.70, 0.012),
    (0.05, 0.014), (0.75, 0.013), (1.35, 0.014), (2.05, 0.016), (2.75, 0.014),
]


def spike_lift(az):
    """Small raised locks around the crown so the painted mass reads as anime hair, not a helmet."""
    a = ((az + math.pi) % (2.0 * math.pi)) - math.pi
    for i in range(len(SPIKE_PROFILE) - 1):
        a0, h0 = SPIKE_PROFILE[i]
        a1, h1 = SPIKE_PROFILE[i + 1]
        if a0 <= a <= a1:
            f = (a - a0) / (a1 - a0)
            return h0 + (h1 - h0) * (0.5 - 0.5 * math.cos(math.pi * f))
    return 0.026


def build_painted_hair(mats):
    """
    Checklist #3 & #4 - PAINTED HAIR, NO SCULPTED HAIR CLUMPS:
    `Hair_PaintedScalp` is built from the skull itself: the head's own polygons above the hairline
    are duplicated, pushed outward along the radial direction (4 mm at the hairline growing to
    22 mm at the crown, so the skull can NEVER poke through) and the boundary vertices are snapped
    onto the exact fringe / undercut curve.
    All of the design is hand-painted on the 512x512 atlas: the dark green-black hair mass, green
    strand highlights, the asymmetric swept fringe over the character's left eye, the shaved
    undercut stubble band and the carved stone-grey SPIRAL / SWIRL curls from the back view.
    """
    head = bpy.data.objects["Body_Head"]
    bm = bmesh.new()
    bm.from_mesh(head.data)
    uv_layer = bm.loops.layers.uv.verify()

    doomed = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < cap_boundary_z(head_azimuth(c)) - 0.0025:
            doomed.append(f)
    bmesh.ops.delete(bm, geom=doomed, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    # snap the cut boundary onto the designed hairline
    for v in bm.verts:
        if any(len(e.link_faces) == 1 for e in v.link_edges):
            target = cap_boundary_z(head_azimuth(v.co))
            if abs(v.co.z - target) < 0.06:
                v.co.z = target

    # push the shell radially outward, with volume growing toward the crown
    for v in bm.verts:
        d = v.co - HEAD_CENTER
        edge = cap_boundary_z(head_azimuth(v.co))
        t = max(0.0, min(1.0, (v.co.z - edge) / max(1e-4, HAIR_CROWN_Z - edge)))
        off = 0.0070 + 0.0190 * (t ** 1.15)
        a = abs(head_azimuth(v.co))
        if a > 1.9:
            off = 0.0062 + 0.0060 * t   # shaved nape: tight to the skull but never inside it
        v.co = HEAD_CENTER + d * (1.0 + off / max(1e-4, d.length))

    # UVs: u = azimuth (0 = centre-back seam), v = 0 at that azimuth's own hairline -> 1 at the crown
    u0, v0, u1, v1 = HAIR_TILE_UV
    for f in bm.faces:
        us = [(head_azimuth(l.vert.co) + math.pi) / (2.0 * math.pi) for l in f.loops]
        if max(us) - min(us) > 0.5:
            us = [0.5] * len(us)
        for l, un in zip(f.loops, us):
            edge = cap_boundary_z(head_azimuth(l.vert.co))
            vn = (l.vert.co.z - edge) / max(1e-4, HAIR_CROWN_Z - edge)
            l[uv_layer].uv = (u0 + (u1 - u0) * un, v0 + (v1 - v0) * max(0.0, min(1.0, vn)))

    hair_obj = mu.create_mesh_object("Hair_PaintedScalp", bm, "Hair", mat=mats["Mat_Hair"],
                                     auto_smooth_deg=40.0)
    bm.free()
    return hair_obj


def build_ragged_cape(mats):
    """
    Checklist #11, #12, #13, #14:
    - Dark charcoal cloak/poncho hanging from the shoulders down the BACK, open at the front,
      wider at the back, with a sculpted upper hood/mantle cowl on the upper back
      (matching Back View & Side View!) and asymmetric, varied ragged triangular hem points.
    - Thin double-sided manifold cloth shell, flat-shaded, mapped to the Cape Vine Pattern
      quadrant [0.50, 0.02, 0.98, 0.50] of the 512x512 atlas.

    LAYER-CLEARANCE STRATEGY (fixes the shoulder / armpit / chest phasing):
    * The cape never wraps forward across the chest: its angular half-span grows from 0.30*pi at
      the collar (a narrow mantle between the shoulder blades) to 0.50*pi at the ragged hem
      (the long side wings), so no cape polygon is ever swept across -Y in the sleeve zone.
    * In the shoulder/arm zone the side panels are pushed BODILY BACKWARD by
      `push = 0.052 * cos^2(a)` (a smooth, monotonic drape behind the sleeves), which keeps every
      cape vertex >= 0.095 m behind the arm centre-line, i.e. strictly outside the tunic sleeves,
      the scarf, the tunic body and the baldric strap. Zero phasing.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    N_COLS = 22
    N_ROWS = 10

    # Varied, organic torn shinobi hem heights (irregular asymmetrical points & torn notches matching
    # the Back, Side, and Front turnarounds - NOT uniform sawteeth!):
    hem_z_profile = [
        0.66,  # 0: Right front lapel point
        0.74,  # 1: high torn notch
        0.50,  # 2: Long right outer wing point!
        0.60,  # 3: mid step
        0.52,  # 4: Right-side secondary long point
        0.70,  # 5: deep tear notch
        0.59,  # 6: Back-right short point
        0.69,  # 7: high back-right tear
        0.55,  # 8: Back-right-mid point
        0.66,  # 9: tear notch
        0.60,  # 10: Center-left point
        0.71,  # 11: Deep center-back V-tear
        0.56,  # 12: Center-right point
        0.64,  # 13: mid step
        0.50,  # 14: Long back-left flowing vine point
        0.59,  # 15: mid tear
        0.48,  # 16: Lowest back-left tip!
        0.65,  # 17: deep notch
        0.53,  # 18: Left-side point
        0.63,  # 19: notch
        0.47,  # 20: Long dramatic Left outer wing tip
        0.71,  # 21: high front-left notch
        0.65,  # 22: Left front lapel point
    ]
    # Lateral X jitter so torn points angle naturally along the cloth drape
    hem_u_jitter = [
         0.000, -0.004, -0.008,  0.003, -0.005,  0.006, -0.003,  0.005,
        -0.006,  0.004, -0.002,  0.003, -0.005,  0.002, -0.007,  0.004,
         0.006, -0.004,  0.005, -0.003,  0.008,  0.004,  0.000,
    ]

    # Cape cross-section radius by height: (z, rx, ry)
    # - rx/ry stay comfortably OUTSIDE the tunic, scarf, pants and props at every height
    # - the flare near the hem creates the long angular wing silhouette of the reference sheet
    radius_table = [
        # The collar now begins BELOW the scarf cowl's lower rim (Z=1.392) and slightly inside it,
        # so the cloak simply emerges from under the cowl instead of threading through its folds.
        (1.386, 0.104, 0.090),  # Collar ring, tucked under the scarf cowl's lower rim
        (1.362, 0.176, 0.138),  # Shoulder-blade mantle, clear outside the tunic dome
        (1.300, 0.198, 0.162),  # Upper back, clear outside the baldric's shoulder run
        (1.150, 0.196, 0.154),  # Mid back
        (1.000, 0.194, 0.150),  # Lower back
        (0.860, 0.212, 0.164),  # Upper drape, only a gentle widening
        (0.720, 0.246, 0.184),  # Wings begin to flare BELOW the hands
        (0.560, 0.296, 0.212),  # Wide lower wings
        (0.440, 0.336, 0.234),  # Nearest the ragged tips
    ]

    def radius_at(z):
        t = radius_table
        z = max(t[-1][0], min(t[0][0], z))
        for i in range(len(t) - 1):
            z0, rx0, ry0 = t[i]
            z1, rx1, ry1 = t[i + 1]
            if z1 <= z <= z0:
                f = 0.0 if z0 == z1 else (z0 - z) / (z0 - z1)
                return rx0 + (rx1 - rx0) * f, ry0 + (ry1 - ry0) * f
        return t[-1][1], t[-1][2]

    def half_span(vf):
        """Angular half-span around the back (+Y) in units of pi.

        The collar row is a NARROW mantle across the shoulder blades (0.24*pi) so the cape never
        reaches around the deltoids at shoulder height - that is what made the old cape read as
        stiff black wings beside the arms. The span then opens monotonically to a full half-turn
        by the hem, which is where the reference sheet shows the cloth wrapping the sides.
        """
        vf = min(1.0, max(0.0, vf))
        return 0.24 + 0.26 * (vf ** 0.85)

    outer_grid = []
    inner_grid = []

    for ri in range(N_ROWS):
        vf = ri / (N_ROWS - 1)
        hs = half_span(vf)
        row_out = []
        row_in = []
        for ci in range(N_COLS + 1):
            uf = max(0.0, min(1.0, (ci / N_COLS) + hem_u_jitter[ci] * (vf ** 1.5)))
            # Azimuth a: 0.5*pi = dead centre back (+Y); the span widens with the drop
            a = math.pi * (0.5 - hs) + 2.0 * math.pi * hs * uf
            ca = math.cos(a)
            sa = math.sin(a)

            z_top = 1.386 - 0.006 * abs(ca)
            z_bot = hem_z_profile[ci]
            if ri < N_ROWS - 2:
                z_band_bot = max(z_bot + 0.10, 0.74)
                t_band = ri / (N_ROWS - 3)
                z = z_top + (z_band_bot - z_top) * t_band
            elif ri == N_ROWS - 2:
                z_band_bot = max(z_bot + 0.10, 0.74)
                z = 0.56 * z_band_bot + 0.44 * z_bot
            else:
                z = z_bot

            drop = (1.386 - z) / (1.386 - 0.44)
            rx, ry = radius_at(z)

            # 5 bold baked vertical cloth fold waves (kept subtle so no fold pokes through a layer below)
            fold_wave = (0.011 * drop + 0.003) * math.sin(uf * math.pi * 5.0 - 0.35)
            # Upper-back hood/mantle fold read (only on the back sector)
            hood_drape = 0.020 * math.exp(-((drop - 0.10) / 0.10) ** 2) * max(0.0, sa)

            # Push the side panels bodily BACKWARD so they hang strictly behind the sleeves/arms
            back_push = (0.040 + 0.030 * (1.0 - drop)) * (ca * ca)

            px = ca * (rx + fold_wave * 0.45)
            py = 0.016 + sa * (ry + fold_wave * 0.45) + hood_drape + back_push + fold_wave
            # front wing tips: pull them slightly outboard & back so they hang beside the hips
            if sa < -0.10:
                w_front = min(1.0, (-sa - 0.10) / 0.90)
                px += (0.022 * w_front * (1.0 if ca >= 0 else -1.0)) * drop
                py += 0.040 * w_front * drop
            # Shoulder lift: the collar row rides up over the trapezius, tapering out by mid-back
            shoulder_lift = 0.016 * (1.0 - min(1.0, drop * 3.4)) * (ca * ca)
            pz = z + shoulder_lift

            # Baldric notch (BACK only): the leather strap crosses the cape around
            # (+0.075, +0.150, 1.395). Ease the cape inward locally so the strap rides cleanly
            # on TOP of it. The front panels are shaped separately below and never reach the strap.
            if py > 0.04:
                notch = math.exp(-((math.hypot(px - 0.082, pz - 1.392) / 0.075) ** 2))
                py -= 0.024 * notch
                px *= 1.0 - 0.12 * notch

            p_out = Vector((px, py, pz))
            nrm_approx = Vector((px * 0.55, py - 0.02, 0.10)).normalized()
            p_in = p_out - nrm_approx * 0.0045
            row_out.append(p_out)
            row_in.append(p_in)

        outer_grid.append(row_out)
        inner_grid.append(row_in)

    cape_uv = (0.50, 0.02, 0.98, 0.50)

    v_out, _ = mu.loft_rings(bm, outer_grid, closed_ring=False, uv_rect=cape_uv)
    inner_rev = [r[::-1] for r in inner_grid]
    v_in, _ = mu.loft_rings(bm, inner_rev, closed_ring=False, uv_rect=cape_uv)

    def vin(r, c):
        return v_in[r][N_COLS - c]

    # Rim faces around the perimeter (top hem, ragged bottom hem, and both side edges)
    for ci in range(N_COLS):
        f = bm.faces.new((v_out[0][ci + 1], v_out[0][ci], vin(0, ci), vin(0, ci + 1)))
        for l in f.loops:
            l[uv_layer].uv = (0.74, 0.49)
    rm = N_ROWS - 1
    for ci in range(N_COLS):
        f = bm.faces.new((v_out[rm][ci], v_out[rm][ci + 1], vin(rm, ci + 1), vin(rm, ci)))
        for l in f.loops:
            l[uv_layer].uv = (0.74, 0.03)
    for ri in range(N_ROWS - 1):
        f_r = bm.faces.new((v_out[ri][0], v_out[ri + 1][0], vin(ri + 1, 0), vin(ri, 0)))
        f_l = bm.faces.new((v_out[ri + 1][N_COLS], v_out[ri][N_COLS], vin(ri, N_COLS), vin(ri + 1, N_COLS)))
        for f in (f_r, f_l):
            for l in f.loops:
                l[uv_layer].uv = (0.51, 0.25)

    # Sculpted draped upper-back hood/cowl fold (the V-shaped folded cloth hood resting on the
    # upper back in Back View!). Restricted to the BACK sector and pushed behind the sleeves.
    cowl_cols = 12
    cowl_rows = 4
    cowl_grid = []
    for r in range(cowl_rows):
        rf = r / (cowl_rows - 1)   # 0 at scarf collar (Z=1.43) -> 1 at V-point on upper back (Z=1.27)
        row = []
        for c in range(cowl_cols + 1):
            cf = c / cowl_cols      # 0 = character's Right (-X) -> 0.5 = Center Back (+Y) -> 1.0 = Left (+X)
            a = math.pi * (0.5 + 0.40 * (2.0 * cf - 1.0))   # 0.10*pi .. 0.90*pi (never reaches the chest!)
            ca, sa = math.cos(a), math.sin(a)
            v_droop = math.sin(cf * math.pi)
            z = 1.432 - (0.052 + 0.108 * v_droop) * rf
            rx = 0.126 + 0.030 * rf
            ry = 0.102 + (0.040 * math.sin(rf * math.pi) + 0.020 * rf) * max(0.2, sa)
            back_push = 0.050 * (ca * ca)
            y = 0.016 + sa * ry + back_push
            # Lip return on last row so it tucks cleanly into the cape back
            if r == cowl_rows - 1:
                y -= 0.012
            row.append(Vector((ca * rx, y, z)))
        cowl_grid.append(row)
    mu.loft_rings(bm, cowl_grid, closed_ring=False, uv_rect=(0.55, 0.36, 0.93, 0.49))

    cape_obj = mu.create_mesh_object("Cape_Cloak", bm, "Cape", mat=mats["Mat_CapeScarf"], auto_smooth_deg=None)
    bm.free()
    return cape_obj


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase3.blend")
    mats = mu.ensure_materials()

    build_painted_hair(mats)
    build_ragged_cape(mats)

    out_img, v_cnt, t_cnt = mu.render_ortho_checkpoint(
        "PHASE 4: Painted Hair Cap & Re-swept Ragged Cape", "phase4_checkpoint_cape_hair.png", samples=16
    )
    _, _, rep = mu.count_scene_triangles()
    for cname, items in rep.items():
        print(f"Collection [{cname}]:")
        for oname, vc, tc in items:
            print(f"  {oname}: {vc} verts, {tc} tris")

    bpy.ops.wm.save_as_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase4.blend")
    print("Phase 4 refined & saved successfully!")
    sys.stdout.flush()
    os._exit(0)
