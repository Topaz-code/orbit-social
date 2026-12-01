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


HAIR_CROWN_Z = 1.7800     # tallest spiky lock tip (skull crown 1.740 + spiky hair volume)
HAIR_DOME_Z  = 1.7400     # skull crown: the dome's own UV v = 1 reference (locks go above this)


# ---------------------------------------------------------------------------------------------
# SPIKY ANIME HAIR
# ---------------------------------------------------------------------------------------------
# The sheet's hair is spiky: dense pointed locks radiating from the crown, a long asymmetric
# fringe sweeping down over the character's LEFT eye (+X), shorter layered locks across the
# forehead, pointed sideburn wedges, and a shaved undercut at the nape / around the ears with the
# carved spiral showing through. This replaces the old smooth painted cap.
#
# Geometry = a dome "base" (skull polygons pushed out, so the skull can never poke through) plus a
# fan of chunky flat-shaded WEDGE locks. Each lock is a small quad patch sitting on the dome that
# tapers to a single point standing off the surface, so it reads as a solid pointed tuft rather
# than a sheet. Lock base verts sample the atlas ROOT band and the tip samples the TIP band, so the
# painted strands read as hair growing out of the mass.

HAIR_ROOT = Vector((0.0, 0.020, 1.678))     # spike convergence point


def hair_uv_bands():
    """Atlas v values for the lock root band and lock tip band."""
    return 0.782, 0.958


# (az_deg, z_root, half_w_m, back_w_m, len_m, out, up, twist_deg)
#   az      : 0 = front centre, + = character's LEFT (+X), +-180 = back
#   z_root  : height of the lock base on the dome
#   half_w  : tangential half-width of the lock base
#   back_w  : how far up the dome the base quad reaches
#   len/out/up : tip offset — `out` radial, `up` vertical (negative = hangs down)
#
# The reference hair is a big shaggy anime mop: long pointed locks that flare well OUTSIDE the
# skull silhouette, a heavy side-swept fringe hanging over the brow, and a shaved undercut at the
# right temple / nape. Locks are therefore long, wide at the root and strongly outward-angled,
# rather than short spikes standing up off a smooth cap.
LOCK_SPECS = []


def _add_locks(tier):
    LOCK_SPECS.extend(tier)


# TIER 1 - the big side-swept FRINGE. Long locks that hang DOWN over the forehead and brow,
# swept across to the character's LEFT (+X) exactly as drawn on the sheet.
_add_locks([
    (-46, 1.694, 0.032, 0.030, 0.098, 0.52, -0.80,  24),
    (-35, 1.700, 0.034, 0.032, 0.116, 0.54, -0.84,  20),
    (-24, 1.706, 0.035, 0.033, 0.134, 0.56, -0.88,  15),
    (-13, 1.710, 0.036, 0.034, 0.172, 0.60, -0.99,  10),
    ( -2, 1.712, 0.036, 0.034, 0.177, 0.64, -0.99,   4),
    (  9, 1.710, 0.035, 0.033, 0.172, 0.66, -0.99,  -3),
    ( 20, 1.704, 0.034, 0.032, 0.120, 0.62, -0.86, -10),
    ( 31, 1.696, 0.032, 0.030, 0.100, 0.54, -0.84, -17),
    ( 42, 1.686, 0.030, 0.028, 0.080, 0.50, -0.82, -24),
])

# TIER 2 - second fringe layer set higher and staggered between the tier-1 locks
_add_locks([
    (-40, 1.722, 0.030, 0.026, 0.078, 0.66, -0.58,  26),
    (-18, 1.730, 0.031, 0.027, 0.090, 0.72, -0.54,  16),
    (  4, 1.732, 0.031, 0.027, 0.092, 0.74, -0.52,   2),
    ( 26, 1.726, 0.030, 0.026, 0.082, 0.70, -0.54, -14),
    ( 46, 1.716, 0.028, 0.024, 0.070, 0.66, -0.56, -26),
])

# TIER 2b - a flat middle layer lying directly on the forehead, closing the gap between the long
# tier-1 curtain and the tier-2 locks so no bare dome reads between the fringe points.
_add_locks([
    (-44, 1.706, 0.034, 0.022, 0.048, 0.30, -0.72,  20),
    (-30, 1.712, 0.035, 0.022, 0.056, 0.32, -0.74,  15),
    (-15, 1.716, 0.036, 0.022, 0.062, 0.34, -0.76,   8),
    (  0, 1.718, 0.036, 0.022, 0.062, 0.36, -0.76,   0),
    ( 15, 1.714, 0.035, 0.022, 0.056, 0.34, -0.76,  -8),
    ( 30, 1.708, 0.034, 0.022, 0.050, 0.32, -0.74, -16),
    ( 44, 1.700, 0.032, 0.022, 0.042, 0.30, -0.72, -22),
])

# TIER 3 - temple / ear-level locks flaring out and down (they break the skull silhouette)
_add_locks([
    ( 58, 1.690, 0.026, 0.024, 0.070, 0.78, -0.60, -12),
    ( 70, 1.664, 0.025, 0.023, 0.062, 0.84, -0.56,  -8),
    ( 82, 1.632, 0.022, 0.020, 0.050, 0.88, -0.50,  -4),
    (-58, 1.694, 0.026, 0.024, 0.072, 0.78, -0.60,  12),
    (-70, 1.670, 0.025, 0.023, 0.064, 0.84, -0.56,   8),
    (-82, 1.638, 0.022, 0.020, 0.050, 0.88, -0.50,   4),
])

# TIER 3b - MID-DOME layer. These lie at a shallow angle over the smooth part of the dome between
# the fringe and the crown, so the whole hair mass reads as layered locks instead of a bald cap.
_add_locks([
    (-84, 1.748, 0.032, 0.024, 0.040, 0.62, -0.16,  16),
    (-62, 1.752, 0.034, 0.024, 0.046, 0.58, -0.10,  12),
    (-40, 1.755, 0.035, 0.024, 0.050, 0.55, -0.06,   7),
    (-17, 1.758, 0.035, 0.024, 0.052, 0.54, -0.02,   2),
    (  6, 1.757, 0.035, 0.024, 0.050, 0.54, -0.06,  -4),
    ( 29, 1.754, 0.035, 0.024, 0.048, 0.56, -0.08, -10),
    ( 52, 1.750, 0.033, 0.024, 0.044, 0.60, -0.12, -16),
    ( 74, 1.746, 0.032, 0.024, 0.040, 0.62, -0.16, -20),
])

# TIER 3c - a second mid-dome layer, staggered higher and between the first
_add_locks([
    (-108, 1.760, 0.032, 0.022, 0.044, 0.58,  0.02,  22),
    (-74, 1.764, 0.034, 0.022, 0.048, 0.52,  0.06,  16),
    (-44, 1.766, 0.035, 0.022, 0.052, 0.48,  0.10,  10),
    (-14, 1.768, 0.035, 0.022, 0.052, 0.46,  0.12,   3),
    ( 17, 1.766, 0.035, 0.022, 0.050, 0.48,  0.10,  -6),
    ( 48, 1.763, 0.034, 0.022, 0.048, 0.52,  0.06, -12),
    ( 80, 1.759, 0.032, 0.022, 0.044, 0.56,  0.02, -18),
])

# TIER 4 - crown locks standing up and out, the main body of the mop
_add_locks([
    (-92, 1.714, 0.030, 0.028, 0.070, 0.94,  0.34,  20),
    (-74, 1.722, 0.032, 0.030, 0.080, 0.90,  0.42,  16),
    (-56, 1.730, 0.033, 0.031, 0.088, 0.86,  0.50,  11),
    (-38, 1.736, 0.034, 0.032, 0.094, 0.80,  0.58,   7),
    (-20, 1.740, 0.034, 0.032, 0.098, 0.76,  0.64,   3),
    (  1, 1.742, 0.034, 0.032, 0.096, 0.74,  0.66,  -2),
    ( 22, 1.738, 0.034, 0.032, 0.092, 0.78,  0.62,  -7),
    ( 42, 1.732, 0.033, 0.031, 0.086, 0.84,  0.54, -12),
    ( 62, 1.724, 0.032, 0.030, 0.078, 0.88,  0.46, -17),
    ( 80, 1.716, 0.030, 0.028, 0.070, 0.92,  0.38, -22),
])

# TIER 5 - apex cluster: the tallest points of the mop
_add_locks([
    (-136, 1.726, 0.032, 0.028, 0.084, 0.60,  0.72,  26),
    (-116, 1.732, 0.033, 0.029, 0.090, 0.64,  0.74,  22),
    ( -96, 1.738, 0.034, 0.030, 0.094, 0.68,  0.76,  17),
    (-158, 1.718, 0.031, 0.028, 0.078, 0.58,  0.68,  20),
    (-178, 1.710, 0.030, 0.027, 0.072, 0.56,  0.66,  10),
    ( 158, 1.716, 0.031, 0.028, 0.076, 0.58,  0.68, -18),
    ( 138, 1.724, 0.032, 0.029, 0.082, 0.60,  0.72, -24),
    ( 116, 1.730, 0.033, 0.029, 0.088, 0.64,  0.74, -20),
])

# TIER 5b - BACK CURTAIN. The reference back is a smooth fall of long strands, not overlapping
# shingles: a few LONG locks that start high on the crown, hug the skull (small `out`) and hang
# down past the occiput to end in points just above the shaved nape band.
_add_locks([
    (-176, 1.700, 0.030, 0.030, 0.104, 0.16, -1.00,  6),
    (-166, 1.706, 0.031, 0.031, 0.116, 0.18, -1.00,  8),
    (-156, 1.710, 0.032, 0.032, 0.124, 0.20, -1.00, 10),
    (-146, 1.712, 0.032, 0.032, 0.126, 0.22, -1.00, 12),
    (-136, 1.710, 0.032, 0.032, 0.122, 0.22, -1.00, 13),
    (-126, 1.706, 0.031, 0.031, 0.114, 0.20, -1.00, 14),
    ( 126, 1.706, 0.031, 0.031, 0.114, 0.20, -1.00, -14),
    ( 136, 1.710, 0.032, 0.032, 0.122, 0.22, -1.00, -13),
    ( 146, 1.712, 0.032, 0.032, 0.126, 0.22, -1.00, -12),
    ( 156, 1.710, 0.032, 0.032, 0.124, 0.20, -1.00, -10),
    ( 166, 1.706, 0.031, 0.031, 0.116, 0.18, -1.00, -8),
    ( 176, 1.700, 0.030, 0.030, 0.104, 0.16, -1.00, -6),
])

# TIER 5c - a second shorter back layer, staggered between the curtain strands, to break the
# silhouette into points without building up shingle steps.
_add_locks([
    (-171, 1.712, 0.026, 0.030, 0.086, 0.34, -0.94, 12),
    (-161, 1.714, 0.027, 0.030, 0.093, 0.34, -0.94, 14),
    (-151, 1.715, 0.027, 0.030, 0.094, 0.34, -0.94, 15),
    (-141, 1.714, 0.027, 0.030, 0.091, 0.34, -0.94, 16),
    (-131, 1.712, 0.026, 0.030, 0.084, 0.34, -0.94, 17),
    ( 131, 1.742, 0.026, 0.030, 0.102, 0.34, -0.94, -17),
    ( 141, 1.744, 0.027, 0.030, 0.110, 0.34, -0.94, -16),
    ( 151, 1.745, 0.027, 0.030, 0.114, 0.34, -0.94, -15),
    ( 161, 1.744, 0.027, 0.030, 0.112, 0.34, -0.94, -14),
    ( 171, 1.742, 0.026, 0.030, 0.104, 0.34, -0.94, -12),
])


def _spike_dir(az, out, up):
    """Radial-outward direction at azimuth `az` blended with an up/down tilt."""
    radial = Vector((math.sin(az), -math.cos(az), 0.0))
    d = radial * out + Vector((0.0, 0.0, 1.0)) * up
    if d.length < 1e-6:
        d = Vector((0.0, 0.0, 1.0))
    return d.normalized()


def dome_offset(az, z):
    """How far the hair dome stands off the skull at (azimuth, z). Mirrors the dome push-out."""
    edge = cap_boundary_z(az)
    t = max(0.0, min(1.0, (z - edge) / max(1e-4, HAIR_DOME_Z - edge)))
    if abs(az) > 1.9:
        return 0.0062 + 0.0060 * t      # shaved nape band
    return 0.0100 + 0.0450 * (t ** 1.05)


def _hair_surface(az, z):
    """Point on the OUTER hair-dome surface at (azimuth, z) plus its outward normal.

    Locks must be rooted on this pushed-out surface, not on the bare skull, otherwise the mid-dome
    locks end up buried inside the dome and the hair reads as a bald cap.
    """
    cy, rx, rf, rb = head_section(z)
    ca, sa = math.sin(az), -math.cos(az)
    y = cy + (sa * rf if sa < 0 else sa * rb)
    p = Vector((ca * rx, y, z))
    d = p - HEAD_CENTER
    if d.length < 1e-5:
        d = Vector((0.0, 0.0, 1.0))
    p = p + d.normalized() * dome_offset(az, z)
    d2 = p - HEAD_CENTER
    d2.z *= 0.55
    if d2.length < 1e-5:
        d2 = Vector((0.0, 0.0, 1.0))
    return p, d2.normalized()


def build_painted_hair(mats):
    """
    Checklist #3 & #4 - SPIKY PAINTED HAIR:
    `Hair_PaintedScalp` keeps the skull-derived base dome (the head's own polygons above the
    hairline, pushed outward, boundary snapped onto the exact fringe/undercut curve) so the skull
    can never poke through, and adds a radiating fan of chunky wedge locks rooted in the dome.
    All of the colour design is hand-painted on the atlas: dark green-black mass, green strand
    highlights, the asymmetric swept fringe, the shaved undercut stubble band and the carved
    stone-grey SPIRAL curls from the back view.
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
    for v in bm.verts:
        if any(len(e.link_faces) == 1 for e in v.link_edges):
            target = cap_boundary_z(head_azimuth(v.co))
            if abs(v.co.z - target) < 0.06:
                v.co.z = target

    for v in bm.verts:
        d = v.co - HEAD_CENTER
        edge = cap_boundary_z(head_azimuth(v.co))
        t = max(0.0, min(1.0, (v.co.z - edge) / max(1e-4, HAIR_CROWN_Z - edge)))
        # Extra dome thickness so the skull-crown ring (which the head mesh closes at z=1.740)
        # does not become a hair-thin sliver where the locks are rooted: that sliver was reading as
        # a hole straight through the crown.
        off = 0.0100 + 0.0450 * (t ** 1.05)
        a = abs(head_azimuth(v.co))
        if a > 1.9:
            off = 0.0062 + 0.0060 * t   # shaved nape: tight to the skull but never inside it
        v.co = HEAD_CENTER + d * (1.0 + off / max(1e-4, d.length))

    # ---- dome UVs: u = azimuth (0 = centre-back seam), v = hairline -> crown -------------
    u0, v0, u1, v1 = HAIR_TILE_UV
    for f in bm.faces:
        us = [(head_azimuth(l.vert.co) + math.pi) / (2.0 * math.pi) for l in f.loops]
        if max(us) - min(us) > 0.5:
            # Face straddles the centre-back seam. Unwrap it relative to its first corner instead
            # of flattening every corner to u=0.5 — that used to pin the entire nape band to the
            # FRONT texture column, so the shaved undercut never appeared on the model.
            base = us[0]
            us = [base + ((un - base + 0.5) % 1.0) - 0.5 for un in us]
            # Keep inside the hair tile with a 2% margin: clamping to 0/1 sampled the strip of
            # SKIN painted along the tile edge, which showed as tan patches on the nape.
            us = [max(0.02, min(0.98, un)) for un in us]
        for l, un in zip(f.loops, us):
            edge = cap_boundary_z(head_azimuth(l.vert.co))
            # The dome stops at the skull crown, so its v must be normalised against HAIR_DOME_Z.
            # Using the taller spike-tip height here squeezed the whole dome into a 2-pixel strip
            # at the bottom of the atlas tile, which sampled the undercut/stubble rows.
            vn = (l.vert.co.z - edge) / max(1e-4, HAIR_DOME_Z - edge)
            l[uv_layer].uv = (u0 + (u1 - u0) * un, v0 + (v1 - v0) * max(0.0, min(1.0, vn)))

    # ---- close the skull-crown ring -------------------------------------------------------
    # The head mesh ends at z=1.740, so the copied dome has an OPEN ring at the very top once it is
    # pushed outward. Skull-coloured geometry showed through it from behind. Cap it with a small
    # fan so the hair volume is a closed surface.
    ring = [v for v in bm.verts if v.co.z > HAIR_DOME_Z - 0.030]
    if ring:
        cen = Vector((0.0, 0.0, 0.0))
        for v in ring:
            cen += v.co
        cen /= len(ring)
        cen.z = max(v.co.z for v in ring) + 0.006
        cv = bm.verts.new(cen)
        # order the ring by azimuth so the fan is not a bow-tie
        ring.sort(key=lambda v: math.atan2(v.co.x, v.co.y))
        nj = len(ring)
        for i in range(nj):
            a, b = ring[i], ring[(i + 1) % nj]
            try:
                f = bm.faces.new((a, b, cv))
            except ValueError:
                continue
            for l in f.loops:
                l[uv_layer].uv = (0.125, 0.985)
            f.smooth = False

    # ---- chunky wedge locks -------------------------------------------------------------
    V_ROOT, V_TIP = hair_uv_bands()
    dome_faces = list(bm.faces)

    # A lock's UVs span u_lock -+ 0.026, and uv_u() returns u0 + (u1-u0)*f with (u1-u0) = 0.23,
    # so f must stay at least 0.026/0.23 = 0.114 away from 0 and 1 for every corner to land inside
    # the hair tile. The previous pad of 0.030 left locks at the centre-back seam sampling the
    # neighbouring SKIN band, which showed as tan wedges on the crown.
    LOCK_U_PAD = 0.125

    def uv_u(az):
        f = ((az + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi)
        f = min(1.0 - LOCK_U_PAD, max(LOCK_U_PAD, f))
        return u0 + (u1 - u0) * f

    def lock(az_d, z_root, half_w, back_w, length, out, up, twist):
        """One hair lock: a broad root patch on the dome that tapers to a point.

        The root is a 6-gon (two tangential points plus two rows) and the tip is pulled well off
        the surface, with a mid-spine vertex so the silhouette gets a crease instead of reading as a
        smooth pyramid. Long locks therefore read as flat pointed shards, like drawn hair.
        """
        az = math.radians(az_d)
        ang_w = half_w / 0.072          # tangential half-width in radians
        base = []
        # ring order: right-lower, right-upper, left-upper, left-lower, centre-lower
        for (daz, dz, s_) in ((-1.0, 0.000, 1.0), (-0.85, back_w, 0.62),
                              (0.85, back_w, 0.62), (1.0, 0.000, 1.0),
                              (0.0, -0.004, 0.40)):
            a = az + daz * ang_w * s_
            # clamp against the DOME crown, not the spike-tip height: clamping to HAIR_CROWN_Z
            # (1.78) let back locks get a taller root than their tip, so they collapsed inside the
            # dome and the whole nape rendered bare.
            z = min(HAIR_DOME_Z - 0.006, z_root + dz)
            p_, n_ = _hair_surface(a, z)
            base.append(p_ + n_ * 0.002)
        centre = sum(base, Vector((0.0, 0.0, 0.0))) / len(base)
        n_c = (centre - HEAD_CENTER)
        n_c.z *= 0.55
        n_c.normalize()
        tdir = _spike_dir(az, out, up)
        tdir = (Matrix.Rotation(math.radians(twist), 3, n_c) @ tdir).normalized()
        # Push every lock clear of the dome. A lock that ends flush with the base surface is
        # invisible, which is exactly what happened to the whole back curtain.
        tip = centre + tdir * length + n_c * length * 0.42
        # mid-spine vertex gives the shard a crease down its middle
        spine = centre + tdir * (length * 0.46) + n_c * (0.010 + length * 0.20)

        vb = [bm.verts.new(p_) for p_ in base]
        vt = bm.verts.new(tip)
        vs = bm.verts.new(spine)
        u_lock = uv_u(az)
        n_base = len(vb)
        # root ring -> spine, then spine -> tip
        for i in range(n_base):
            j = (i + 1) % n_base
            try:
                f = bm.faces.new((vb[i], vb[j], vs))
            except ValueError:
                continue
            for l, (du, vv) in zip(f.loops, ((-0.020, V_ROOT), (0.020, V_ROOT), (0.0, 0.905))):
                l[uv_layer].uv = (u_lock + du, vv)
            f.smooth = False
        for i in range(n_base):
            j = (i + 1) % n_base
            try:
                f = bm.faces.new((vb[i], vs, vt))
            except ValueError:
                continue
            for l, (du, vv) in zip(f.loops, ((-0.020, V_ROOT), (0.0, 0.905), (0.0, V_TIP))):
                l[uv_layer].uv = (u_lock + du, vv)
            f.smooth = False
        try:
            fb = bm.faces.new(tuple(reversed(vb)))
            for l in fb.loops:
                l[uv_layer].uv = (u_lock, V_ROOT - 0.014)
            fb.smooth = False
        except ValueError:
            pass

    for spec in LOCK_SPECS:
        lock(*spec)

    hair_obj = mu.create_mesh_object("Hair_PaintedScalp", bm, "Hair", mat=mats["Mat_Hair"],
                                     auto_smooth_deg=None)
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
