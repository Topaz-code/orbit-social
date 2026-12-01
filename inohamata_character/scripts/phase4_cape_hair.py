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
        # The shaved band lives here. The cap has to come DOWN to just above the ear (z ~1.622)
        # so there is cap geometry to paint the undercut onto; at the old 1.657 the whole shaved
        # zone sat on bare skull below the cap and could never be textured.
        t = (a - 1.15) / 0.57
        return 1.6000 - 0.0040 * t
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


HAIR_TOP_Z   = 1.7770     # crown of the sculpted hair mass (skull crown sits at 1.740)
HAIR_DOME_Z  = 1.7400     # skull crown height (kept for the dome UV normalisation contract)

# ---------------------------------------------------------------------------------------------
# HAIR SILHOUETTE
# ---------------------------------------------------------------------------------------------
# Measured off the sheet (480x920 crop at 822 px/m, so 1 px = 1.217 mm):
#     z 1.75 -> 13.8 cm wide      z 1.72 -> 20.1     z 1.68 -> 22.4
#     z 1.64 -> 21.2              z 1.60 -> 20.1     z 1.55 -> 18.4 (plus the fringe)
# The old hair ignored all of this: it pushed the *skull* outward by a constant 45 mm, so at the
# crown — where the skull radius is only 20 mm — the hair ballooned to a 150 mm starburst. The hair
# is now its own solid of revolution around the skull, with the measured profile, so the mass is
# widest at eye/temple height and closes to a point on top exactly like the drawing.
# (z, rx, ry_front, ry_back)
HAIR_SILHOUETTE = [
    (1.470, 0.086, 0.086, 0.098),
    (1.520, 0.098, 0.096, 0.112),
    (1.560, 0.108, 0.104, 0.124),
    (1.600, 0.115, 0.108, 0.132),
    (1.640, 0.118, 0.108, 0.134),
    (1.680, 0.114, 0.102, 0.128),
    (1.716, 0.098, 0.086, 0.110),
    (1.748, 0.068, 0.060, 0.076),
    (HAIR_TOP_Z, 0.026, 0.024, 0.030),
]


def hair_shell_section(z):
    """Interpolate the hair mass outer section (rx, ry_front, ry_back) at height z."""
    t = HAIR_SILHOUETTE
    z = max(t[0][0], min(t[-1][0], z))
    for i in range(len(t) - 1):
        z0, rx0, rf0, rb0 = t[i]
        z1, rx1, rf1, rb1 = t[i + 1]
        if z0 <= z <= z1:
            f = 0.0 if z1 == z0 else (z - z0) / (z1 - z0)
            return (rx0 + (rx1 - rx0) * f, rf0 + (rf1 - rf0) * f, rb0 + (rb1 - rb0) * f)
    return t[-1][1], t[-1][2], t[-1][3]


def hair_shell_point(az, z):
    """Point on the hair mass surface at (azimuth, height), plus its outward normal."""
    rx, rf, rb = hair_shell_section(z)
    ca, sa = math.sin(az), -math.cos(az)
    y = HEAD_CENTER.y + (sa * rf if sa < 0 else sa * rb)
    p = Vector((ca * rx, y, z))
    d = p - HEAD_CENTER
    d.z *= 0.62
    if d.length < 1e-5:
        d = Vector((0.0, 0.0, 1.0))
    return p, d.normalized()


# ---------------------------------------------------------------------------------------------
# SWEPT LOCKS
# ---------------------------------------------------------------------------------------------
# Every lock is a flat quad shard lying ALONG the mass and tapering to a point, i.e. real drawn
# hair. The previous version aimed every lock radially outward + upward with a 42% length shove
# along the surface normal, which is what produced a starburst of blades around a bald dome.
#
# (az_deg, z_root, half_w, back_w, length, out, up, twist)
#   out : radial component of the sweep (small = the lock lies on the head)
#   up  : vertical component of the sweep (negative = hangs)
LOCK_SPECS = []


def _add_locks(tier):
    LOCK_SPECS.extend(tier)


# FRINGE - the side-swept curtain over the brow. It must stop at eyebrow height (z ~1.61) or it
# buries the face; only the single long sidelock over the character's LEFT eye reaches lower.
_add_locks([
    (-52, 1.672, 0.030, 0.030, 0.058, 0.34, -1.00,  26),
    (-42, 1.678, 0.032, 0.032, 0.066, 0.30, -1.00,  23),
    (-32, 1.684, 0.033, 0.033, 0.074, 0.28, -1.00,  19),
    (-22, 1.690, 0.034, 0.034, 0.080, 0.26, -1.00,  15),
    (-12, 1.694, 0.034, 0.034, 0.086, 0.24, -1.00,  11),
    ( -2, 1.696, 0.034, 0.034, 0.090, 0.24, -1.00,   7),
    (  8, 1.694, 0.033, 0.033, 0.104, 0.26, -1.00,   3),
    ( 18, 1.690, 0.032, 0.032, 0.096, 0.28, -1.00,  -2),
    ( 28, 1.684, 0.031, 0.031, 0.072, 0.30, -1.00,  -8),
    ( 38, 1.676, 0.030, 0.030, 0.060, 0.32, -1.00, -14),
    ( 48, 1.668, 0.028, 0.028, 0.050, 0.34, -1.00, -20),
])

# FRINGE 2 - a second staggered layer sitting slightly higher so the curtain reads as several
# overlapping locks rather than one skirt.
_add_locks([
    (-47, 1.700, 0.028, 0.026, 0.048, 0.32, -1.00,  24),
    (-27, 1.708, 0.029, 0.026, 0.056, 0.28, -1.00,  17),
    ( -7, 1.712, 0.029, 0.026, 0.058, 0.26, -1.00,   9),
    ( 13, 1.708, 0.028, 0.026, 0.052, 0.28, -1.00,   1),
    ( 33, 1.700, 0.027, 0.025, 0.044, 0.30, -1.00,  -9),
])

# TEMPLE wisps - short, and deliberately kept ABOVE z 1.62 so the shaved undercut underneath stays
# exposed. The old temple locks hung down to z 1.50 and completely hid the shaved sides.
_add_locks([
    ( 58, 1.676, 0.024, 0.022, 0.052, 0.55, -0.84, -10),
    ( 66, 1.668, 0.023, 0.021, 0.048, 0.58, -0.82,  -8),
    (-58, 1.680, 0.024, 0.022, 0.054, 0.55, -0.84,  10),
    (-66, 1.672, 0.023, 0.021, 0.050, 0.58, -0.82,   8),
])

# TOP MASS - locks lying over the crown and sweeping back and down, giving the layered read on the
# dome between the fringe and the peaks.
_add_locks([
    (-160, 1.700, 0.030, 0.030, 0.086, 0.30, -1.00,  14),
    (-140, 1.706, 0.031, 0.030, 0.094, 0.28, -1.00,  16),
    (-120, 1.710, 0.031, 0.030, 0.098, 0.26, -1.00,  17),
    (-100, 1.712, 0.031, 0.030, 0.100, 0.26, -1.00,  18),
    (-176, 1.694, 0.029, 0.029, 0.078, 0.30, -1.00,  10),
    ( 160, 1.700, 0.030, 0.030, 0.086, 0.30, -1.00, -14),
    ( 140, 1.706, 0.031, 0.030, 0.094, 0.28, -1.00, -16),
    ( 120, 1.710, 0.031, 0.030, 0.098, 0.26, -1.00, -17),
    ( 100, 1.712, 0.031, 0.030, 0.100, 0.26, -1.00, -18),
    ( 176, 1.694, 0.029, 0.029, 0.078, 0.30, -1.00, -10),
])

# CROWN PEAKS - pointed tips that break the top silhouette. Irregular in height, length and
# sweep: a ring of evenly spaced upright spikes reads as a tiara, not hair. The tips top out at
# ~1.777 to match the sheet, and their lateral reach is kept inside the measured width profile.
_add_locks([
    (-158, 1.700, 0.024, 0.022, 0.052, 0.30,  0.52,  20),
    (-131, 1.716, 0.022, 0.020, 0.042, 0.22,  0.76,  16),
    (-104, 1.694, 0.024, 0.022, 0.056, 0.26,  0.42,  12),
    ( -76, 1.712, 0.022, 0.020, 0.048, 0.20,  0.70,   8),
    ( -48, 1.696, 0.024, 0.022, 0.054, 0.26,  0.46,   4),
    ( -20, 1.720, 0.021, 0.019, 0.040, 0.18,  0.80,   0),
    (   8, 1.692, 0.024, 0.022, 0.058, 0.24,  0.40,  -4),
    (  36, 1.714, 0.022, 0.020, 0.046, 0.20,  0.74,  -8),
    (  64, 1.698, 0.024, 0.022, 0.052, 0.26,  0.48, -12),
    (  92, 1.718, 0.021, 0.019, 0.044, 0.18,  0.78, -16),
    ( 122, 1.692, 0.024, 0.022, 0.054, 0.28,  0.40, -20),
    ( 150, 1.712, 0.022, 0.020, 0.048, 0.20,  0.72, -24),
])

# CROWN SWEEP - locks lying back over the dome from the front hairline, giving the drawn
# "combed back then flicked out" read instead of a smooth cap. Kept tight to the crown so the
# head does not balloon at the top.
_add_locks([
    (-142, 1.726, 0.026, 0.022, 0.058, 0.42, -0.42,  10),
    (-112, 1.730, 0.026, 0.022, 0.062, 0.44, -0.46,   7),
    ( -82, 1.732, 0.026, 0.022, 0.064, 0.46, -0.50,   4),
    ( -52, 1.734, 0.026, 0.022, 0.066, 0.48, -0.52,   1),
    ( -22, 1.735, 0.026, 0.022, 0.066, 0.48, -0.54,  -2),
    (   8, 1.734, 0.026, 0.022, 0.064, 0.48, -0.52,  -5),
    (  38, 1.732, 0.026, 0.022, 0.062, 0.46, -0.50,  -8),
    (  68, 1.730, 0.026, 0.022, 0.060, 0.44, -0.46, -11),
    (  98, 1.727, 0.026, 0.022, 0.058, 0.42, -0.42, -14),
    ( 128, 1.724, 0.025, 0.022, 0.056, 0.40, -0.40, -17),
])

# SIDE FLARE - short lateral flicks at temple height. The cap already carries most of the width
# here (17.6 cm at z 1.68); the sheet's 22.4 cm means these only need to add about 25 mm.
_add_locks([
    (-120, 1.668, 0.024, 0.022, 0.024, 0.96, -0.50,  14),
    (-105, 1.682, 0.024, 0.022, 0.026, 0.97, -0.46,  10),
    ( -90, 1.690, 0.024, 0.023, 0.026, 0.98, -0.42,   6),
    ( -75, 1.680, 0.024, 0.022, 0.025, 0.97, -0.48,   2),
    (  75, 1.680, 0.024, 0.022, 0.025, 0.97, -0.48,  -2),
    (  90, 1.690, 0.024, 0.023, 0.026, 0.98, -0.42,  -6),
    ( 105, 1.682, 0.024, 0.022, 0.026, 0.97, -0.46, -10),
    ( 120, 1.668, 0.024, 0.022, 0.024, 0.96, -0.50, -14),
])

# TEMPLE COVER - short locks above the ear that stop well clear of the shaved band, so the
# undercut stays visible but the region above it is not a bare cap.
_add_locks([
    (-110, 1.652, 0.026, 0.024, 0.040, 0.86, -0.52,  10),
    ( 110, 1.652, 0.026, 0.024, 0.040, 0.86, -0.52, -10),
    (-100, 1.666, 0.027, 0.024, 0.046, 0.90, -0.44,   8),
    ( 100, 1.666, 0.027, 0.024, 0.046, 0.90, -0.44,  -8),
])

# NAPE - short locks finishing just above the shaved band.
_add_locks([
    (-180, 1.640, 0.028, 0.028, 0.062, 0.22, -1.00,   6),
    (-168, 1.644, 0.028, 0.028, 0.068, 0.22, -1.00,   8),
    (-156, 1.646, 0.028, 0.028, 0.070, 0.22, -1.00,   9),
    ( 156, 1.646, 0.028, 0.028, 0.070, 0.22, -1.00,  -9),
    ( 168, 1.644, 0.028, 0.028, 0.068, 0.22, -1.00,  -8),
    ( 180, 1.640, 0.028, 0.028, 0.062, 0.22, -1.00,  -6),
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
    """Sculpted hair: a close-fitting cap over the skull plus flat swept locks.

    The cap is a thin shell from the hairline (which follows `cap_boundary_z`, so the fringe dips
    over the brow and the sides are shaved clean) up to the crown, standing ~12 mm off the skull.
    All of the silhouette width comes from the locks laid over it — the cap itself is NOT the
    silhouette, which is what the previous constant-45 mm offset got wrong.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    N_RING = 20
    N_V = 6                # rings from the hairline to the crown
    CAP_TOP_Z = 1.7620     # cap crown; the pointed locks carry the top up to ~1.78

    def cap_offset(az, v):
        """Stand-off from the skull. Generous at the hairline so the shell never sinks into the
        skull (which showed bare skin through the cap), slightly fuller on top."""
        return 0.0170 + 0.0140 * (v ** 0.8)

    def cap_pt(az, v):
        """Point on the cap at azimuth `az`, v=0 hairline .. v=1 crown."""
        z_edge = cap_boundary_z(az)
        z = z_edge + (CAP_TOP_Z - z_edge) * v
        cy, rx, rf, rb = head_section(z)
        ca, sa = math.sin(az), -math.cos(az)
        y = cy + (sa * rf if sa < 0 else sa * rb)
        p = Vector((ca * rx, y, z))
        d = p - HEAD_CENTER
        if d.length < 1e-5:
            d = Vector((0.0, 0.0, 1.0))
        return p + d.normalized() * cap_offset(az, v)

    u0, v0, u1, v1 = HAIR_TILE_UV

    def uv_of(az, v):
        f = ((az + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi)
        f = min(0.985, max(0.015, f))
        return (u0 + (u1 - u0) * f, v0 + (v1 - v0) * max(0.0, min(1.0, v)))

    azs = [-math.pi + 2.0 * math.pi * (k / N_RING) for k in range(N_RING)]
    grid = []
    for ri in range(N_V + 1):
        v = ri / N_V
        grid.append([bm.verts.new(cap_pt(a, v)) for a in azs])

    for ri in range(N_V):
        v1_ = ri / N_V
        v2_ = (ri + 1) / N_V
        for k in range(N_RING):
            k2 = (k + 1) % N_RING
            try:
                f = bm.faces.new((grid[ri][k], grid[ri][k2], grid[ri + 1][k2], grid[ri + 1][k]))
            except ValueError:
                continue
            for l, (a, vv) in zip(f.loops, ((azs[k], v1_), (azs[k2], v1_),
                                            (azs[k2], v2_), (azs[k], v2_))):
                l[uv_layer].uv = uv_of(a, vv)
            f.smooth = False

    # crown fan -- give each wedge its own azimuth so the crown is not one flat grey plate
    cen = Vector((0.0, HEAD_CENTER.y, CAP_TOP_Z + 0.006))
    cv = bm.verts.new(cen)
    for k in range(N_RING):
        k2 = (k + 1) % N_RING
        try:
            f = bm.faces.new((grid[N_V][k], grid[N_V][k2], cv))
        except ValueError:
            continue
        a_mid = azs[k] + (azs[k2] - azs[k]) * 0.5
        for l, (a_, vv) in zip(f.loops, ((azs[k], 0.86), (azs[k2], 0.86), (a_mid, 0.93))):
            l[uv_layer].uv = uv_of(a_, vv)
        f.smooth = False

    # rim skirt down onto the skull so the shell is closed and no gap shows at the hairline
    rim = []
    for k, a in enumerate(azs):
        z_edge = cap_boundary_z(a)
        cy, rx, rf, rb = head_section(z_edge)
        ca, sa = math.sin(a), -math.cos(a)
        y = cy + (sa * rf if sa < 0 else sa * rb)
        rim.append(bm.verts.new(Vector((ca * rx, y, z_edge - 0.0022)) +
                                 (Vector((ca * rx, y, z_edge)) - HEAD_CENTER).normalized() * 0.0170))
    for k in range(N_RING):
        k2 = (k + 1) % N_RING
        try:
            f = bm.faces.new((grid[0][k2], grid[0][k], rim[k], rim[k2]))
        except ValueError:
            continue
        for l in f.loops:
            l[uv_layer].uv = (uv_of(azs[k], 0.0)[0], v0 + 0.004)
        f.smooth = False

    # ---- swept locks -------------------------------------------------------------------
    V_ROOT, V_TIP = 0.780, 0.972
    LOCK_U_PAD = 0.125

    def uv_u(az):
        f = ((az + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi)
        f = min(1.0 - LOCK_U_PAD, max(LOCK_U_PAD, f))
        return u0 + (u1 - u0) * f

    def lock(az_d, z_root, half_w, back_w, length, out, up, twist):
        az = math.radians(az_d)
        ang_w = half_w / max(0.02, hair_shell_section(z_root)[0])
        base = []
        for (daz, dz, s_) in ((-1.0, 0.000, 1.0), (-0.85, back_w, 0.62),
                              (0.85, back_w, 0.62), (1.0, 0.000, 1.0),
                              (0.0, -0.004, 0.40)):
            a = az + daz * ang_w * s_
            z = min(HAIR_TOP_Z - 0.004, z_root + dz)
            p_, n_ = hair_shell_point(a, z)
            base.append(p_ + n_ * 0.0015)
        centre = sum(base, Vector((0.0, 0.0, 0.0))) / len(base)
        n_c = centre - HEAD_CENTER
        n_c.z *= 0.62
        if n_c.length < 1e-5:
            n_c = Vector((0.0, 0.0, 1.0))
        n_c.normalize()
        tdir = _spike_dir(az, out, up)
        tdir = (Matrix.Rotation(math.radians(twist), 3, n_c) @ tdir).normalized()
        # only a small normal shove (0.12, was 0.42) so the lock lies along the mass
        tip = centre + tdir * length + n_c * length * 0.12
        spine = centre + tdir * (length * 0.50) + n_c * (0.006 + length * 0.10)

        vb = [bm.verts.new(p_) for p_ in base]
        vt = bm.verts.new(tip)
        vs = bm.verts.new(spine)
        u_lock = uv_u(az)
        nb = len(vb)
        for i in range(nb):
            j = (i + 1) % nb
            try:
                f = bm.faces.new((vb[i], vb[j], vs))
            except ValueError:
                continue
            for l, (du, vv) in zip(f.loops, ((-0.020, V_ROOT), (0.020, V_ROOT), (0.0, 0.900))):
                l[uv_layer].uv = (u_lock + du, vv)
            f.smooth = False
        for i in range(nb):
            j = (i + 1) % nb
            try:
                f = bm.faces.new((vb[i], vs, vt))
            except ValueError:
                continue
            for l, (du, vv) in zip(f.loops, ((-0.020, V_ROOT), (0.0, 0.900), (0.0, V_TIP))):
                l[uv_layer].uv = (u_lock + du, vv)
            f.smooth = False
        try:
            fb = bm.faces.new(tuple(reversed(vb)))
            for l in fb.loops:
                l[uv_layer].uv = (u_lock, V_ROOT - 0.014)
            fb.smooth = False
        except ValueError:
            pass

    # root each lock ON the mass surface: the spec z_root is already a surface height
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
        0.560,
        0.640,
        0.400,
        0.500,
        0.420,
        0.600,
        0.490,
        0.590,
        0.450,
        0.560,
        0.500,
        0.610,
        0.460,
        0.540,
        0.400,
        0.490,
        0.380,
        0.550,
        0.430,
        0.530,
        0.370,
        0.610,
        0.550,
    ]    # Lateral X jitter so torn points angle naturally along the cloth drape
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
        (1.362, 0.178, 0.138),  # Shoulder-blade mantle, clear outside the tunic dome
        (1.300, 0.202, 0.164),  # Upper back, clear outside the baldric's shoulder run
        (1.150, 0.206, 0.160),  # Mid back
        (1.000, 0.216, 0.162),  # Lower back
        (0.860, 0.248, 0.180),  # Upper drape
        (0.720, 0.296, 0.200),  # Wings begin to flare BELOW the hands
        (0.560, 0.344, 0.222),  # Wide lower wings
        (0.420, 0.380, 0.242),  # Nearest the ragged tips -- 76 cm across, matching the sheet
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
