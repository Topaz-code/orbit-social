"""
Phase 6 - Hand-Painted 512x512 Shared Texture Atlas & UV Remapping:
  - Generates ONE shared 512x512 hand-painted texture atlas (`inohamata_atlas_512.png`, zero photo textures)
  - Remaps every mesh object cleanly into its dedicated non-overlapping region of the 512x512 atlas
  - Wires all 8 character materials (`Mat_Skin`, `Mat_Hair`, `Mat_Eyes`, `Mat_Tunic`, `Mat_DarkCloth`,
    `Mat_CapeScarf`, `Mat_Leather`, `Mat_Bandages`) to sample `inohamata_atlas_512.png`
  - Paints all required checklist texture details:
      * #2: Almond GREEN eyes (`#8FAF6B` iris, dark pupil, dark upper/lower outline `#1A1A1A`, crisp white highlight)
      * #1: Subtle anime mouth line, nose bridge warmth, and neck/chin shadow on Skin
      * #3: Dark green-black hair (`#17261E`) with hand-painted `#2C4A38` highlight streaks toward tips
      * #4: Shaved undercut charcoal-brown stubble grain + crisp lighter skin-tone SPIRAL / SWIRL pattern
      * #6 & #8: Olive kimono tunic (`#4C5A36`) cloth weave, seam shading & darker cuff trim; stitched leather straps
      * #12 & #13: Large flowing tan-grey (`#6E6753`) vine/scroll botanical pattern on the back of the cape + smaller
        vine motifs along the front edges + weathered lighter dust near the ragged hem & darker crease shading!
      * #15, #19, #21: Cream/white (`#D9D0BA`) layered spiral bandage wrap seams & subtle warm edge wear
      * #20: Cylindrical olive-tan scroll case body with dark reinforced end caps, leather collar strap, and the
        exact Inohamata SPIRAL / SWIRL emblem painted dead-center on the front!
      * Metal buckles (`#8A8A82`) with hand-painted metallic bevel highlights.
"""
import os
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, "/home/user/orbit-social/inohamata_character/scripts")
import mesh_utils as mu

ATLAS_SIZE = 512
ATLAS_PATH = f"{mu.TEX_DIR}/inohamata_atlas_512.png"


def hex_rgb(hx):
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def uv_to_px(u, v, size=ATLAS_SIZE):
    """Convert Blender UV (u right, v up) to PIL image pixel coordinates (x right, y down)."""
    return (u * size, (1.0 - v) * size)


def rect_uv_to_pil(u0, v0, u1, v1, size=ATLAS_SIZE):
    """Return integer PIL box (left, top, right, bottom) for UV box [u0, v0, u1, v1]."""
    left = int(round(u0 * size))
    right = int(round(u1 * size))
    top = int(round((1.0 - v1) * size))
    bottom = int(round((1.0 - v0) * size))
    return (left, top, right, bottom)


def add_handpainted_brush_variation(arr, box, amp=7, scale=8, seed=42):
    """Add soft low-frequency hand-painted gouache/watercolor value variation (no photo noise!)."""
    l, t, r, b = box
    h, w = b - t, r - l
    if h <= 2 or w <= 2:
        return
    rng = np.random.default_rng(seed)
    gh = max(2, h // scale)
    gw = max(2, w // scale)
    coarse = rng.normal(0.0, amp, size=(gh, gw)).astype(np.float32)
    im_c = Image.fromarray(np.clip(coarse + 128.0, 0, 255).astype(np.uint8), mode="L")
    im_s = im_c.resize((w, h), Image.Resampling.BILINEAR)
    delta = (np.array(im_s, dtype=np.float32) - 128.0)[..., None]
    patch = np.clip(arr[t:b, l:r].astype(np.float32) + delta, 0, 255).astype(np.uint8)
    arr[t:b, l:r] = patch


def draw_smooth_vine(draw, pts, width_start, width_end, color):
    """Draw a smooth Catmull-Rom / quadratic interpolated tapered vine stem."""
    if len(pts) < 2:
        return
    # Subdivide polyline smoothly
    dense = []
    n_seg = len(pts) - 1
    for i in range(n_seg):
        p0 = np.array(pts[max(0, i - 1)], dtype=float)
        p1 = np.array(pts[i], dtype=float)
        p2 = np.array(pts[i + 1], dtype=float)
        p3 = np.array(pts[min(n_seg, i + 2)], dtype=float)
        for s in range(16):
            t = s / 16.0
            t2, t3 = t * t, t * t * t
            # Catmull-Rom spline
            q = 0.5 * (
                (2.0 * p1) +
                (-p0 + p2) * t +
                (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            dense.append((q[0], q[1]))
    dense.append(tuple(pts[-1]))

    total = len(dense)
    for i in range(total - 1):
        f = i / max(1, total - 1)
        w = width_start * (1.0 - f) + width_end * f
        r = max(0.8, w * 0.5)
        x, y = dense[i]
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def draw_spiral_tendril(draw, cx, cy, r_init, turns, start_deg, dir_sign, stroke_w, color, leaf_tip=True):
    """Draw a curling botanical vine scroll tendril + optional pointed leaf flourish."""
    pts = []
    n_steps = 48
    for i in range(n_steps):
        f = i / (n_steps - 1)
        ang = math.radians(start_deg) + dir_sign * turns * 2.0 * math.pi * f
        rad = r_init * (1.0 - 0.82 * f)
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw_smooth_vine(draw, pts, stroke_w, max(1.2, stroke_w * 0.35), color)
    if leaf_tip:
        a0 = math.radians(start_deg)
        lx = cx + math.cos(a0) * (r_init * 1.08)
        ly = cy + math.sin(a0) * (r_init * 1.08)
        ang_l = a0 + dir_sign * 0.65
        p_tip = (lx + math.cos(ang_l) * (r_init * 0.42), ly + math.sin(ang_l) * (r_init * 0.42))
        nrm = (-math.sin(ang_l) * (r_init * 0.14), math.cos(ang_l) * (r_init * 0.14))
        p_mid1 = (0.5*(lx + p_tip[0]) + nrm[0], 0.5*(ly + p_tip[1]) + nrm[1])
        p_mid2 = (0.5*(lx + p_tip[0]) - nrm[0], 0.5*(ly + p_tip[1]) - nrm[1])
        draw.polygon([ (lx, ly), p_mid1, p_tip, p_mid2 ], fill=color)


def draw_inohamata_emblem(draw, cx, cy, radius, dark_col, bg_col):
    """
    Paint the signature Inohamata Swirl / Mitsudomoe-Spiral clan emblem seen on the
    Thigh Scroll Case front AND top-left character sheet crest!
    """
    # Outer broken calligraphic ring
    for start_a, span_a in [(15, 95), (135, 95), (255, 95)]:
        pts = []
        for s in range(20):
            a = math.radians(start_a + span_a * (s / 19.0))
            pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
        draw_smooth_vine(draw, pts, radius * 0.20, radius * 0.14, dark_col)

    # Three interlocking inward-curling spiral arms + central swirl eye
    for arm in range(3):
        base_deg = arm * 120.0 + 35.0
        pts = []
        for s in range(28):
            f = s / 27.0
            a = math.radians(base_deg + 250.0 * f)
            r = radius * (0.82 * (1.0 - 0.78 * f))
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        draw_smooth_vine(draw, pts, radius * 0.22, radius * 0.08, dark_col)

    # Vertical top notch accent matching scroll case emblem
    draw_smooth_vine(draw, [(cx, cy - radius * 1.18), (cx, cy - radius * 0.65)], radius * 0.16, radius * 0.12, dark_col)


def generate_512_atlas():
    """
    Build the 100% hand-painted 512x512 shared texture atlas (2x supersampled at 1024x1024 and
    downsampled with Lanczos to 512x512 for razor-sharp anti-aliased brushwork!).

    UV Layout (all coordinates in normalized Blender UV space [0..1] x [0..1]):
      1. [0.00, 0.75, 0.25, 1.00] : Painted hair cap (dark `#141F19` mass -> `#2C4A38` strand
                                    highlights, side-swept fringe, nape stubble + carved SPIRAL swirl)
      2. [0.25, 0.75, 0.50, 1.00] : Almond Green Eye (`#8FAF6B` iris, `#1A1A1A` outline, white highlight)
      3. [0.00, 0.50, 0.25, 0.75] : Face & Skin (`#E2A982` + subtle mouth line, nose bridge warmth, ear shading)
      4. [0.25, 0.50, 0.50, 0.75] : Bandages (`#D9D0BA` cream cloth + crisp layered spiral wrap lines & warm edge wear)
      5. [0.00, 0.25, 0.25, 0.50] : Olive Tunic (`#4C5A36` woven fabric + dark collar/hem trim + subtle fold AO)
      6. [0.25, 0.25, 0.50, 0.50] : Dark Cloth (`#26262B` undershirt, baggy pants, glove, shinobi sandals)
      7. [0.00, 0.00, 0.24, 0.25] : Leather (`#7A4A2A` belt, diagonal strap with stitch dots, pouches)
      8. [0.24, 0.00, 0.50, 0.25] : Thigh Scroll Case (`#8A7A5A` olive-tan cylinder + dark caps + Inohamata SPIRAL emblem!)
      9. [0.80, 0.82, 1.00, 1.00] : Metal Buckles (`#8A8A82` brushed iron + edge highlight)
     10. [0.50, 0.76, 0.80, 1.00] : Neck Scarf & Shaved Undercut Stubble (`#3A3A40` / `#4A433E` stippled stubble)
     11. [0.50, 0.00, 1.00, 0.76] : Ragged Cape (`#3A3A40` charcoal base + `#6E6753` flowing botanical vine/scroll
                                    pattern on back & front edges + weathered dusty hem + dark fold valleys!)
    """
    SS = 2  # Supersample at 1024x1024 -> downsample to 512x512!
    S = ATLAS_SIZE * SS
    im = Image.new("RGB", (S, S), hex_rgb("#26262B"))
    arr = np.array(im)

    def fill_uv_box(u0, v0, u1, v1, hx, brush_amp=6, seed=1):
        box = rect_uv_to_pil(u0, v0, u1, v1, S)
        l, t, r, b = box
        arr[t:b, l:r] = hex_rgb(hx)
        if brush_amp > 0:
            add_handpainted_brush_variation(arr, box, amp=brush_amp, scale=10, seed=seed)
        return box

    # Base fills with hand-painted gouache variation
    b_hair   = fill_uv_box(0.00, 0.75, 0.25, 1.00, "#17261E", brush_amp=4, seed=11)
    # BLEED-PAD: repaint the strips left/right of the hair tile with hair colour. Locks rooted at
    # the centre-back UV seam sample within a couple of pixels of the tile border, and without this
    # pad those samples landed on the SKIN / eye tiles and showed as tan patches on the nape.
    for pad_box in ((0.955, 0.75, 1.00, 1.00), (0.25, 0.75, 0.295, 1.00)):
        bx = rect_uv_to_pil(pad_box[0], pad_box[1], pad_box[2], pad_box[3], S)
        arr[bx[1]:bx[3], bx[0]:bx[2]] = hex_rgb("#171B18")
    b_eye    = fill_uv_box(0.25, 0.75, 0.50, 1.00, "#F2C69E", brush_amp=2, seed=12)
    b_skin   = fill_uv_box(0.00, 0.50, 0.25, 0.75, "#F2C69E", brush_amp=3, seed=13)
    b_band   = fill_uv_box(0.25, 0.50, 0.50, 0.75, "#D9D0BA", brush_amp=5, seed=14)
    b_tunic  = fill_uv_box(0.00, 0.25, 0.25, 0.50, "#4C5A36", brush_amp=6, seed=15)
    b_dark   = fill_uv_box(0.25, 0.25, 0.50, 0.50, "#26262B", brush_amp=5, seed=16)
    b_leath  = fill_uv_box(0.00, 0.00, 0.24, 0.25, "#7A4A2A", brush_amp=7, seed=17)
    b_scroll = fill_uv_box(0.24, 0.00, 0.50, 0.25, "#8E7E5E", brush_amp=7, seed=18)
    b_scarf  = fill_uv_box(0.50, 0.76, 0.80, 1.00, "#3A3A40", brush_amp=6, seed=19)
    b_metal  = fill_uv_box(0.80, 0.82, 1.00, 1.00, "#8A8A82", brush_amp=5, seed=20)
    b_cape   = fill_uv_box(0.50, 0.00, 1.00, 0.82, "#3A3A40", brush_amp=7, seed=21)
    # Re-ensure metal box is crisp on top of [0.80..1.00, 0.82..1.00]
    b_metal  = fill_uv_box(0.80, 0.82, 1.00, 1.00, "#8A8A82", brush_amp=4, seed=20)

    # -------------------------------------------------------------------------
    # Paint Cape Weathered Gradient + Fold Valleys in NumPy BEFORE vine drawing
    # -------------------------------------------------------------------------
    cl, ct, cr, cb = rect_uv_to_pil(0.50, 0.00, 1.00, 0.76, S)
    cape_patch = arr[ct:cb, cl:cr].astype(np.float32)
    ch, cw, _ = cape_patch.shape
    ys = np.linspace(0.0, 1.0, ch)[:, None]   # 0 at collar (v=0.76) -> 1 at ragged hem (v=0.00)
    xs = np.linspace(0.0, 1.0, cw)[None, :]   # 0 at Right front edge -> 0.5 at Center Back -> 1 at Left front edge

    # Checklist #13: "Add weathered texture variation: lighter dust/wear near the hem and darker near the folds."
    fold_shade = -14.0 * np.sin(xs * math.pi * 5.0 - 0.35) * (0.35 + 0.65 * ys)
    collar_ao  = -18.0 * np.exp(-((ys) / 0.14) ** 2)
    hem_dust_w = np.clip((ys - 0.62) / 0.38, 0.0, 1.0) ** 1.5
    dust_rgb = np.array([108.0, 99.0, 84.0], dtype=np.float32)  # Dusty warm tan-grey wear at ragged hem

    cape_patch = cape_patch + fold_shade[..., None] + collar_ao[..., None]
    cape_patch = cape_patch * (1.0 - 0.42 * hem_dust_w[..., None]) + dust_rgb * (0.42 * hem_dust_w[..., None])
    arr[ct:cb, cl:cr] = np.clip(cape_patch, 0, 255).astype(np.uint8)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)

    # -------------------------------------------------------------------------
    # 1. PAINTED HAIR CAP [0.00, 0.75, 0.25, 1.00]
    #    Phase-4 UV convention for `Hair_PaintedScalp`:
    #       u = 0.00 .. 0.25  -> azimuth, with the CENTRE BACK seam at u = 0.00 / 0.25,
    #                            the FRONT centreline at u = 0.125, the character's LEFT temple
    #                            at u = 0.1875 and the character's RIGHT temple at u = 0.0625.
    #       v = 0.76 at the shaved nape / hairline edge -> 0.99 at the crown.
    #    Everything is painted here (no sculpted hair): hair mass, strand highlights, the
    #    asymmetric swept fringe hanging over the character's left eye, the shaved undercut
    #    stubble band and the carved stone-grey SPIRAL / SWIRL curls from the back view.
    # -------------------------------------------------------------------------
    hl, ht, hr, hb = b_hair
    hw = hr - hl
    hh = hb - ht

    def hair_px(u_f, v_f):
        return (hl + hw * u_f, hb - hh * v_f)

    # Reference-matched hair: a very dark charcoal-green, almost black, with only faint green
    # sheen on the strand tips. The old palette was far too green/saturated.
    HAIR_DARK   = hex_rgb("#171B18")   # near-black hair mass
    HAIR_MID    = hex_rgb("#1E2420")
    HAIR_HI     = hex_rgb("#2B3830")   # subtle green-slate strand sheen
    HAIR_HI2    = hex_rgb("#38473C")
    STUBBLE     = hex_rgb("#6E6252")   # warm grey-brown shaved stubble (must read against the hair)
    STUBBLE_DK  = hex_rgb("#3E372F")
    STUBBLE_HI  = hex_rgb("#8A7C68")
    SWIRL_COL   = hex_rgb("#C9BFA9")   # carved lighter-tone swirl
    SKIN_EAR    = hex_rgb("#C58A64")

    # (a) Hair mass over the WHOLE tile, so no part of the shell can ever sample bare skin
    draw.rectangle([hl, ht, hr - 1, hb - 1], fill=HAIR_DARK)

    # soft vertical value gradient (darker hairline roots -> lighter crown)
    for row in range(int(hh)):
        vv = 1.0 - row / max(1.0, hh)
        k = 0.82 + 0.30 * vv
        draw.line([(hl, ht + row), (hr - 1, ht + row)],
                  fill=tuple(min(255, int(c * k)) for c in HAIR_MID))

    # (b) SHAVED UNDERCUT - painted in pass (e3) at the very end, because the strand and tip
    #     passes below run over the whole tile and paint straight over it.

    # (c) Green strand highlights, sweeping up toward the crown.
    #     The atlas v axis now serves two consumers: the dome (v 0.76 hairline -> 0.99 crown) and the
    #     chunky locks (root band v 0.782, tip band v 0.958). Streaks are drawn across the full range
    #     so a lock blade picks up dark root -> lit tip either way round.
    # Dense long strand structure: 26 lit strands + 18 dark grooves running the full tile height.
    for i in range(26):
        ux = 0.012 + 0.976 * ((i + 0.5) / 26.0)
        lean = 0.030 * math.sin(i * 1.7) + 0.012 * math.sin(i * 4.1)
        wdt = 3.4 + 1.8 * ((i * 7) % 5) / 4.0
        pts = []
        for k in range(11):
            f = k / 10.0
            pts.append(hair_px(ux + lean * f * f, 0.04 + 0.94 * f + 0.008 * math.sin(f * 7.0 + i)))
        draw_smooth_vine(draw, pts, wdt, 1.1, HAIR_HI)
    for i in range(18):
        ux = 0.030 + 0.940 * (i / 17.0)
        lean = -0.020 * math.sin(i * 2.3)
        pts = []
        for k in range(10):
            f = k / 9.0
            pts.append(hair_px(ux + lean * f * f, 0.02 + 0.96 * f))
        draw_smooth_vine(draw, pts, 4.6, 1.8, HAIR_DARK)
    # short accent strands: the broken, layered look of drawn hair
    rng_s = np.random.default_rng(919)
    for _ in range(340):
        ux = float(rng_s.random())
        v0 = float(rng_s.random()) * 0.80
        ln = 0.06 + 0.20 * float(rng_s.random())
        pts = [(hair_px(ux + 0.006 * math.sin(k * 0.9), v0 + ln * (k / 5.0))) for k in range(6)]
        col = HAIR_HI if float(rng_s.random()) < 0.55 else HAIR_DARK
        draw_smooth_vine(draw, pts, 2.6, 0.9, col)

    # (c2) LOCK TIP BAND (v 0.90..0.99): every lock samples this strip near its point, so it must be
    #      the LIGHT end of the hair. A warm green sheen here is what makes the spikes read as hair
    #      catching the light rather than flat dark triangles.
    TIP_LIT = hex_rgb("#4A5A4C")     # lit lock tip: the light-catching end of every spike
    # NOTE: PIL y grows downward while UV v grows upward, so v -> y = hb - hh*v.
    # v 0.88..1.00 is the TOP strip of the tile = y 0..hb-hh*0.88.
    tip_y = int(hb - hh * 0.880)
    for y in range(ht, tip_y):
        f = (tip_y - y) / max(1.0, (tip_y - ht))
        mix = min(1.0, (f ** 1.15) * 1.35)
        col_c = tuple(int(HAIR_MID[k] * (1 - mix) + TIP_LIT[k] * mix) for k in range(3))
        draw.line([(hl, y), (hr - 1, y)], fill=col_c)
    # scattered lit strands inside the tip band
    rng_t = np.random.default_rng(707)
    for _ in range(320):
        uf = float(rng_t.random())
        vv = 0.875 + 0.120 * float(rng_t.random())
        x = int(hl + hw * uf)
        y = int(hb - hh * vv)
        ln = 3 + int(9 * float(rng_t.random()))
        draw.line([(x, y), (x, y - ln)], fill=HAIR_HI2, width=1)
    for _ in range(140):
        uf = float(rng_t.random())
        vv = 0.880 + 0.115 * float(rng_t.random())
        x = int(hl + hw * uf)
        y = int(hb - hh * vv)
        ln = 2 + int(5 * float(rng_t.random()))
        draw.line([(x, y), (x, y - ln)], fill=HAIR_DARK, width=1)
    # and a darker root band right where the locks are welded to the dome (v 0.700..0.790)
    root_hi = int(hb - hh * 0.700)
    root_lo = int(hb - hh * 0.790)
    for y in range(root_lo, min(hb, root_hi)):
        f = (y - root_lo) / max(1.0, (root_hi - root_lo))
        mix = min(1.0, f)
        col_c = tuple(int(HAIR_DARK[k] * (0.72 + 0.28 * mix)) for k in range(3))
        draw.line([(hl, y), (hr - 1, y)], fill=col_c)

    # (d) FRINGE locks hanging from the hairline over the brow (front: u 0.30..0.70).
    #     These are painted on the DOME band, so they read as the dark under-layer behind the
    #     sculpted fringe blades.
    def sweep_of(uf):
        s_ = 0.20 * math.exp(-(((uf - 0.630) / 0.045) ** 2))    # long lock over the LEFT eye
        s_ += 0.11 * math.exp(-(((uf - 0.505) / 0.040) ** 2))   # centre forelock
        s_ += 0.13 * math.exp(-(((uf - 0.385) / 0.040) ** 2))   # right brow lock
        return s_

    edge = []
    for k in range(61):
        uf = 0.300 + 0.400 * (k / 60.0)
        edge.append((uf, 0.10 + sweep_of(uf) * (0.80 + 0.20 * math.cos((uf - 0.50) * 70.0))))
    poly = [hair_px(0.300, 0.00), hair_px(0.700, 0.00)] + [hair_px(u, v) for (u, v) in reversed(edge)]
    draw.polygon(poly, fill=HAIR_DARK)

    # (e) swirls are painted in pass (e3) with the undercut band.
    # (f) Short sideburn wedges surviving on both temples (u = 0.25 / 0.75)
    for u_t in (0.25, 0.75):
        draw.polygon([hair_px(u_t - 0.018, 0.40), hair_px(u_t + 0.018, 0.40),
                      hair_px(u_t + 0.010, 0.16), hair_px(u_t - 0.004, 0.14)], fill=HAIR_DARK)

    # (e3) SHAVED UNDERCUT + CARVED SWIRL - final hair pass.
    #      This has to run AFTER the strand / tip / fringe passes above, because those paint over
    #      the whole tile. It was previously drawn first and then completely covered, which is why
    #      the undercut never appeared on the model no matter how the geometry was arranged.
    #
    #      The UV contract from phase 4 is:  u = azimuth with 0.125 at the FRONT centreline and
    #      0 / 0.25 at the BACK seam, so the shaved zone is the two strips either side of the seam.
    #      v = 0 at the hairline, 1 at the crown.
    # UV contract from phase 4's cap: uf is the fraction across the tile, with the FRONT
    # centreline at uf = 0.5 and the BACK seam at uf = 0 / 1. The sides of the head (above the
    # ears, where the reference actually shaves) are therefore uf = 0.25 and 0.75 — not the seam.
    # The first two attempts painted the seam, which is the nape, and the nape is hidden by the
    # scarf, which is why the undercut never showed.
    NAPE_HALF = 0.075          # narrow: just the patch above each ear and the nape between them
    V_LINE = 0.20              # shallow: well under the lock line, so it cannot reach the crown

    def undercut_v(uf):
        """Boundary of the shaved band: highest over the ears, fading out toward the nape."""
        # distance from the nearest SIDE (uf 0.25 / 0.75)
        d_side = min(abs(uf - 0.25), abs(uf - 0.75))
        f = min(1.0, d_side / NAPE_HALF)
        return V_LINE * (1.0 - 0.60 * (f ** 1.2))

    SH_STUB   = hex_rgb("#7C6E5C")   # shaved hair, lighter than the hair mass
    SH_STUB_D = hex_rgb("#5B5041")
    SH_SKIN_T = hex_rgb("#C09B78")   # skin showing through at the very bottom
    SH_EDGE   = hex_rgb("#20231F")   # crisp hairline where the long hair meets the shave

    for col in range(int(hw)):
        uf = col / max(1.0, hw - 1)
        d = min(uf, 1.0 - uf)
        if abs(uf - 0.5) < 0.15:       # the front of the head is never shaved
            continue
        v_top = undercut_v(uf)
        y0 = int(hb - hh * v_top)
        for y in range(max(ht, y0), hb):
            f = (y - y0) / max(1.0, (hb - y0))          # 0 at the line -> 1 at the hairline
            col_c = tuple(int(SH_STUB[k] * (1 - f) + SH_SKIN_T[k] * f) for k in range(3))
            draw.point((hl + col, y), fill=col_c)
        # crisp hairline stroke along the boundary
        for yy in (y0 - 1, y0):
            if ht <= yy < hb:
                draw.point((hl + col, yy), fill=SH_EDGE)

    # stubble follicle grain across the shaved band
    rng_u = np.random.default_rng(4242)
    for _ in range(2600):
        uf = float(rng_u.random())
        if abs(uf - 0.5) < 0.15:
            continue
        vv = float(rng_u.random()) * undercut_v(uf)
        x = int(hl + hw * uf)
        y = int(hb - hh * vv)
        if not (ht <= y < hb):
            continue
        c = SH_STUB_D if float(rng_u.random()) < 0.55 else hex_rgb("#8E7F69")
        draw.point((x, y), fill=c)

    # the carved swirl, sitting in the middle of the shaved patch on both sides of the seam.
    # Drawn as an Archimedean spiral with a tapered stroke, in a lighter stone tone.
    SWIRL = hex_rgb("#B9AC93")
    for sign in (1.0, -1.0):
        cx_u = 0.250 if sign > 0 else 0.750
        cx_v = 0.095
        pts = []
        for k in range(46):
            t = k / 45.0
            ang = t * 2.0 * math.pi * 1.55
            rad = 0.0018 + 0.0110 * t
            uu = cx_u + sign * rad * math.cos(ang)
            vv = cx_v + rad * math.sin(ang) * 0.85
            pts.append(hair_px(uu, vv))
        draw_smooth_vine(draw, pts, 1.4, 3.2, SWIRL)
        # short tail flick leaving the spiral
        tail = []
        for k in range(12):
            t = k / 11.0
            tail.append(hair_px(cx_u + sign * (0.033 + 0.016 * t),
                                cx_v + 0.028 - 0.010 * t + 0.004 * math.sin(t * 4.0)))
        draw_smooth_vine(draw, tail, 2.6, 0.8, SWIRL)

    # -------------------------------------------------------------------------
    # 2. ALMOND GREEN EYE [0.25, 0.75, 0.50, 1.00] (Checklist #2 & "EYE DETAIL" panel!)
    # -------------------------------------------------------------------------
    el, et, er, eb = b_eye
    ew, eh = er - el, eb - et
    ecx, ecy = el + ew * 0.50, et + eh * 0.50
    # Warm off-white sclera almond fill
    sclera_pts = []
    for k in range(32):
        a = 2.0 * math.pi * (k / 32.0)
        rx_s = ew * 0.45
        ry_s = eh * 0.34 * (1.0 - 0.18 * (math.cos(a) ** 2))
        sclera_pts.append((ecx + math.cos(a) * rx_s, ecy + math.sin(a) * ry_s))
    draw.polygon(sclera_pts, fill=hex_rgb("#EAE4D7"))
    # Upper eyelid cast shadow across top of sclera
    draw.pieslice([ecx - ew*0.45, ecy - eh*0.35, ecx + ew*0.45, ecy + eh*0.35], 185, 355, fill=hex_rgb("#C5BEAF"))

    # Large GREEN Iris (`#8FAF6B`) with dark limbal ring (`#1A1A1A`), deeper olive upper shade (`#597342`),
    # luminous lower crescent (`#A8C980`), vertical oval dark pupil, and crisp white anime highlight!
    ir = ew * 0.255
    draw.ellipse([ecx - ir * 1.12, ecy - ir * 1.12, ecx + ir * 1.12, ecy + ir * 1.12], fill=hex_rgb("#1F2A1E"))
    draw.ellipse([ecx - ir, ecy - ir, ecx + ir, ecy + ir], fill=hex_rgb("#8FAF6B"))
    # Upper iris shadow arc
    draw.pieslice([ecx - ir, ecy - ir, ecx + ir, ecy + ir], 190, 350, fill=hex_rgb("#5A7542"))
    # Lower luminous green-gold crescent
    ir_in = ir * 0.78
    draw.pieslice([ecx - ir_in, ecy - ir_in, ecx + ir_in, ecy + ir_in], 20, 160, fill=hex_rgb("#A9C882"))
    # Vertical dark pupil
    pw_p, ph_p = ir * 0.34, ir * 0.48
    draw.ellipse([ecx - pw_p, ecy - ph_p, ecx + pw_p, ecy + ph_p], fill=hex_rgb("#141814"))
    # Crisp white upper-right specular highlight + tiny lower-left secondary catchlight (matches "EYE DETAIL"!)
    hl_r = ir * 0.24
    draw.ellipse([ecx + ir*0.20, ecy - ir*0.56, ecx + ir*0.20 + hl_r*2, ecy - ir*0.56 + hl_r*1.5], fill=(252, 252, 248))
    draw.ellipse([ecx - ir*0.38, ecy + ir*0.28, ecx - ir*0.22, ecy + ir*0.44], fill=(235, 242, 225))

    # Thick dark upper eyelash outline (`#1A1A1A`) & subtle lower lash line
    upper_lid = []
    lower_lid = []
    for k in range(25):
        u = -1.0 + 2.0 * (k / 24.0)
        x = ecx + u * ew * 0.46
        y_up = ecy - eh * 0.33 * (1.0 - 0.82 * u * u)
        y_dn = ecy + eh * 0.31 * (1.0 - 0.82 * u * u)
        upper_lid.append((x, y_up))
        lower_lid.append((x, y_dn))
    draw_smooth_vine(draw, upper_lid, 14.0, 9.0, hex_rgb("#1A1A1A"))
    draw_smooth_vine(draw, lower_lid, 5.0, 4.0, hex_rgb("#2E2822"))

    # -------------------------------------------------------------------------
    # 3. FACE & SKIN [0.00, 0.50, 0.25, 0.75]: subtle anime mouth line & nose/chin shading
    # -------------------------------------------------------------------------
    # In Body_Head UV mapping, u=0.125 is front centerline (-Y), and mouth level is around v=0.585:
    # Let's remap Body_Head cleanly in `remap_all_uvs()` so front face maps predictably to [0.02..0.23, 0.52..0.73]!
    # Specifically, in `remap_all_uvs()` we project front face X in [-0.08..+0.08] -> u in [0.02..0.23] (center u=0.125)
    # and Z in [1.48..1.74] -> v in [0.52..0.74]!
    # Mouth at Z = 1.540 -> v = 0.52 + (1.540 - 1.480)/(1.740 - 1.480) * 0.22 = 0.5708!
    # Nose tip at Z = 1.568 -> v = 0.5945!
    mx_l, my_m = uv_to_px(0.125 - 0.0210, 0.5775, S)
    mx_r, _    = uv_to_px(0.125 + 0.0210, 0.5775, S)
    # Calm slightly serious anime mouth line (slight downward corners matching "CALM" expression!)
    draw_smooth_vine(draw, [(mx_l, my_m + 2), (0.5*(mx_l + mx_r), my_m - 1), (mx_r, my_m + 2)], 3.8, 3.4, hex_rgb("#6E4833"))
    # Subtle lower-lip shadow dot
    nx_c, ny_l = uv_to_px(0.125, 0.5718, S)
    draw.line([(nx_c - 6, ny_l), (nx_c + 6, ny_l)], fill=hex_rgb("#C48A65"), width=3)
    # Crisp anime nose bridge shadow accent on one side of nose tip (Z=1.568..1.590 -> v=0.594..0.613)
    nx0, ny0 = uv_to_px(0.1305, 0.6183, S)
    nx1, ny1 = uv_to_px(0.1325, 0.6073, S)
    nx2, ny2 = uv_to_px(0.1235, 0.6040, S)
    draw_smooth_vine(draw, [(nx0, ny0), (nx1, ny1), (nx2, ny2)], 3.2, 2.5, hex_rgb("#B37956"))

    # -------------------------------------------------------------------------
    # 4. BANDAGES [0.25, 0.50, 0.50, 0.75]: layered spiral wrap seams & warm cloth shading
    # -------------------------------------------------------------------------
    bl, bt, br, bb = b_band
    n_wraps = 8
    for wi in range(1, n_wraps):
        yf = wi / n_wraps
        y0 = int(bt + (bb - bt) * yf - 6)
        y1 = y0 + 12  # Slight diagonal slant across tile for authentic spiral bandage overlap!
        # Soft warm shadow directly beneath each overlapping bandage strip + crisp dark seam line + bright upper edge!
        draw.line([(bl, y0 + 4), (br - 1, y1 + 4)], fill=hex_rgb("#B8AD95"), width=6)
        draw.line([(bl, y0),     (br - 1, y1)],     fill=hex_rgb("#786E5C"), width=3)
        draw.line([(bl, y0 - 3), (br - 1, y1 - 3)], fill=hex_rgb("#EAE2CF"), width=3)

    # -------------------------------------------------------------------------
    # 5. OLIVE TUNIC [0.00, 0.25, 0.25, 0.50]: woven olive + darker lapel/hem trim (`#394428`)
    # -------------------------------------------------------------------------
    tl, tt, tr, tb = b_tunic
    # Darker olive trim band along top of tile (v=0.44..0.50) used by collar lapel bands & sleeve cuffs!
    trim_h = int((tb - tt) * 0.22)
    draw.rectangle([tl, tt, tr - 1, tt + trim_h], fill=hex_rgb("#3B4729"))
    draw.line([(tl, tt + trim_h), (tr - 1, tt + trim_h)], fill=hex_rgb("#262E1A"), width=4)
    # Subtle hand-painted vertical fold shading across main tunic cloth
    for k in range(5):
        fx = tl + int((tr - tl) * ((k + 0.5) / 5.0))
        draw.line([(fx, tt + trim_h + 4), (fx, tb - 1)], fill=hex_rgb("#414E2E"), width=8)

    # -------------------------------------------------------------------------
    # 6. DARK CLOTH [0.25, 0.25, 0.50, 0.50]: clean matte charcoal weave (subtle organic brush variation, no pinstripes)
    # -------------------------------------------------------------------------
    dl, dt, dr, db = b_dark
    draw.rectangle([dl + 4, dt + 4, dr - 5, db - 5], outline=hex_rgb("#1E1E24"), width=4)

    # -------------------------------------------------------------------------
    # 7. LEATHER [0.00, 0.00, 0.24, 0.25]: warm worn leather + stitched strap border!
    # -------------------------------------------------------------------------
    ll, lt, lr, lb = b_leath
    # Top strip [v=0.16..0.25]: Diagonal strap & belt strap with light tan edge stitching!
    st_b = lt + int((lb - lt) * 0.36)
    draw.rectangle([ll, lt, lr - 1, st_b], fill=hex_rgb("#7A4A2A"))
    draw.line([(ll, lt + 5), (lr - 1, lt + 5)], fill=hex_rgb("#4E2D17"), width=4)
    draw.line([(ll, st_b - 5), (lr - 1, st_b - 5)], fill=hex_rgb("#4E2D17"), width=4)
    # Hand-painted stitch dashes along both edges of the leather strap (Checklist #8!)
    for sx in range(ll + 8, lr - 8, 16):
        draw.line([(sx, lt + 11), (sx + 8, lt + 11)], fill=hex_rgb("#B58963"), width=3)
        draw.line([(sx, st_b - 11), (sx + 8, st_b - 11)], fill=hex_rgb("#B58963"), width=3)
    # Lower pouch leather area [v=0.00..0.16]: rich beveled pouch border
    draw.rectangle([ll + 8, st_b + 8, lr - 9, lb - 9], outline=hex_rgb("#96613C"), width=4)
    draw.rectangle([ll + 4, st_b + 4, lr - 5, lb - 5], outline=hex_rgb("#4A2B16"), width=3)

    # -------------------------------------------------------------------------
    # 8. THIGH SCROLL CASE [0.24, 0.00, 0.50, 0.25] (Checklist #20 & Detail Panel!)
    # -------------------------------------------------------------------------
    sl, st, sr, sb = b_scroll
    sw, sh = sr - sl, sb - st
    # Bottom dark leather/iron cap band (v=0.00..0.06) & upper leather collar strap (v=0.18..0.22) + top dark stopper
    y_bot_cap = sb - int(sh * 0.24)
    draw.rectangle([sl, y_bot_cap, sr - 1, sb - 1], fill=hex_rgb("#4B392C"))
    draw.line([(sl, y_bot_cap), (sr - 1, y_bot_cap)], fill=hex_rgb("#2A2019"), width=4)

    y_strap_t = st + int(sh * 0.14)
    y_strap_b = st + int(sh * 0.32)
    draw.rectangle([sl, y_strap_t, sr - 1, y_strap_b], fill=hex_rgb("#5A3E28"))
    draw.line([(sl, y_strap_t), (sr - 1, y_strap_t)], fill=hex_rgb("#2E1F14"), width=3)
    draw.line([(sl, y_strap_b), (sr - 1, y_strap_b)], fill=hex_rgb("#2E1F14"), width=3)
    # Top stopper dark rim
    draw.rectangle([sl, st, sr - 1, st + int(sh * 0.08)], fill=hex_rgb("#44352A"))

    # Inohamata SPIRAL Emblem dead-center on front of cylinder (u = 0.37, v = 0.115)!
    em_x, em_y = uv_to_px(0.365, 0.112, S)
    draw_inohamata_emblem(draw, em_x, em_y, radius=sw * 0.155, dark_col=hex_rgb("#35302A"), bg_col=hex_rgb("#8E7E5E"))

    # -------------------------------------------------------------------------
    # 9. METAL BUCKLES [0.80, 0.82, 1.00, 1.00] (`#8A8A82` aged iron + crisp bevel highlight)
    # -------------------------------------------------------------------------
    ml, mt, mr, mb = b_metal
    draw.rectangle([ml + 6, mt + 6, mr - 7, mb - 7], outline=hex_rgb("#B8B8AE"), width=6)
    draw.rectangle([ml + 2, mt + 2, mr - 3, mb - 3], outline=hex_rgb("#4A4A45"), width=4)

    # -------------------------------------------------------------------------
    # 10. SCARF & UNDERCUT STUBBLE [0.50, 0.76, 0.80, 1.00]
    # -------------------------------------------------------------------------
    ul, ut, ur, ub = b_scarf
    # Left half [0.50..0.65]: Shaved undercut warm charcoal-brown stippled hair follicles!
    um_x = (ul + ur) // 2
    draw.rectangle([ul, ut, um_x, ub], fill=hex_rgb("#4A423B"))
    rng_st = np.random.default_rng(99)
    for _ in range(420):
        px = int(rng_st.integers(ul + 2, um_x - 2))
        py = int(rng_st.integers(ut + 2, ub - 2))
        draw.ellipse([px - 1, py - 1, px + 2, py + 2], fill=hex_rgb("#2B2927"))

    # Right half [0.65..0.80]: Dark charcoal rolled scarf cloth (`#3A3A40`) with fold shadow bands
    for k in range(4):
        fy = ut + int((ub - ut) * ((k + 0.5) / 4.0))
        draw.line([(um_x + 2, fy), (ur - 2, fy)], fill=hex_rgb("#28282D"), width=10)
        draw.line([(um_x + 2, fy - 7), (ur - 2, fy - 7)], fill=hex_rgb("#484850"), width=5)

    # -------------------------------------------------------------------------
    # 11. RAGGED CAPE VINE / SCROLL PATTERN [0.50, 0.00, 1.00, 0.76] (Checklist #12 & #13!)
    #     "Vine / scroll pattern in a lighter tan-grey color on the cape (a large flowing vine
    #      pattern on the back, a smaller one on the front edges). Paint this in the texture;
    #      do not model the vines as geometry."
    #     Note on Cape UVs:
    #       u = 0.50 is Right Front Cloak Edge (-X front)
    #       u = 0.75 is Center BACK (+Y spine)
    #       u = 1.00 is Left Front Cloak Edge (+X front)
    #       v = 0.76 is Upper Shoulder/Collar -> v = 0.00 is Ragged Lower Hem!
    #       In Back View (`Cam_Back`), viewer's LEFT is +X (`u > 0.75`) and viewer's RIGHT is -X (`u < 0.75`)!
    #       Look at Back View in `character_sheet.png`:
    #         - A grand sweeping S-curve main vine rises on the viewer's-left (`u ~ 0.80..0.86`) from the lower
    #           ragged hem all the way up toward the upper-back hood (`v ~ 0.66`), branching into lush curling
    #           scroll tendrils!
    #         - A secondary sweeping vine rises on the viewer's-right lower back (`u ~ 0.63..0.71`, `v ~ 0.06..0.44`)
    #           curling gracefully with scroll tendrils!
    #         - Smaller delicate scroll vines run along BOTH front lapel edges (`u ~ 0.52..0.58` and `u ~ 0.92..0.98`)
    #           so they show clearly on the front cape edges in Front View and Side View!
    # -------------------------------------------------------------------------
    vine_col = hex_rgb("#6E6753")
    vine_hi  = hex_rgb("#7D755F")

    def uv_pts(uv_list):
        return [uv_to_px(u, v, S) for (u, v) in uv_list]

    # A. Main Grand Flowing Back Vine (sweeping from bottom hem up to upper-back left, matching Back View!)
    main_stem = uv_pts([
        (0.79, 0.03),
        (0.83, 0.15),
        (0.78, 0.28),
        (0.84, 0.42),
        (0.79, 0.55),
        (0.82, 0.66),
    ])
    draw_smooth_vine(draw, main_stem, 15.0, 5.5, vine_col)
    draw_smooth_vine(draw, main_stem,  7.0, 2.5, vine_hi)

    # Branching curling scroll tendrils along the main back vine
    back_tendrils = [
        # (u, v, radius_px, turns, start_deg, dir_sign, stroke_w)
        (0.845, 0.11, 34, 1.35, 190,  1, 9.5),
        (0.755, 0.21, 38, 1.45,  10, -1, 9.5),
        (0.860, 0.31, 36, 1.35, 175,  1, 8.5),
        (0.755, 0.39, 34, 1.40,  15, -1, 8.5),
        (0.855, 0.49, 30, 1.30, 185,  1, 7.5),
        (0.765, 0.58, 26, 1.25,  20, -1, 6.5),
        (0.835, 0.64, 20, 1.15, 160,  1, 5.5),
    ]
    for u_t, v_t, rad_p, trn, sdeg, dsg, sw_t in back_tendrils:
        cx_t, cy_t = uv_to_px(u_t, v_t, S)
        draw_spiral_tendril(draw, cx_t, cy_t, rad_p, trn, sdeg, dsg, sw_t, vine_col, leaf_tip=True)

    # B. Secondary Flowing Lower-Right Back Vine (`u ~ 0.62..0.71`, matching viewer's-right side of Back View!)
    sec_stem = uv_pts([
        (0.64, 0.04),
        (0.68, 0.14),
        (0.63, 0.26),
        (0.69, 0.37),
        (0.66, 0.47),
    ])
    draw_smooth_vine(draw, sec_stem, 13.0, 4.5, vine_col)
    for u_t, v_t, rad_p, trn, sdeg, dsg, sw_t in [
        (0.705, 0.11, 30, 1.35, 180,  1, 8.0),
        (0.610, 0.20, 32, 1.35,   5, -1, 8.0),
        (0.710, 0.30, 28, 1.30, 175,  1, 7.5),
        (0.635, 0.42, 24, 1.25,  15, -1, 6.5),
    ]:
        cx_t, cy_t = uv_to_px(u_t, v_t, S)
        draw_spiral_tendril(draw, cx_t, cy_t, rad_p, trn, sdeg, dsg, sw_t, vine_col, leaf_tip=True)

    # C. Smaller Vine / Scroll Motifs along BOTH Front Cloak Edges & Side Wings (`u ~ 0.53..0.58` and `u ~ 0.92..0.97`)
    #    Checklist #12: "(a large flowing vine pattern on the back, a smaller one on the front edges)"
    right_front_vine = uv_pts([
        (0.545, 0.08),
        (0.565, 0.22),
        (0.535, 0.38),
        (0.560, 0.54),
        (0.540, 0.66),
    ])
    draw_smooth_vine(draw, right_front_vine, 9.5, 4.0, vine_col)
    for u_t, v_t, rad_p, sdeg, dsg in [
        (0.575, 0.16, 22, 180,  1),
        (0.525, 0.30, 20,   0, -1),
        (0.572, 0.46, 20, 180,  1),
        (0.530, 0.60, 17,   5, -1),
    ]:
        cx_t, cy_t = uv_to_px(u_t, v_t, S)
        draw_spiral_tendril(draw, cx_t, cy_t, rad_p, 1.25, sdeg, dsg, 6.0, vine_col, leaf_tip=True)

    left_front_vine = uv_pts([
        (0.955, 0.08),
        (0.935, 0.22),
        (0.965, 0.38),
        (0.940, 0.54),
        (0.960, 0.66),
    ])
    draw_smooth_vine(draw, left_front_vine, 9.5, 4.0, vine_col)
    for u_t, v_t, rad_p, sdeg, dsg in [
        (0.925, 0.16, 22,   0, -1),
        (0.972, 0.30, 20, 180,  1),
        (0.928, 0.46, 20,   0, -1),
        (0.968, 0.60, 17, 175,  1),
    ]:
        cx_t, cy_t = uv_to_px(u_t, v_t, S)
        draw_spiral_tendril(draw, cx_t, cy_t, rad_p, 1.25, sdeg, dsg, 6.0, vine_col, leaf_tip=True)

    # Downsample cleanly from 1024x1024 to 512x512 (strictly <= 512x512 per Low-Poly Constraints!)
    final_im = im.resize((ATLAS_SIZE, ATLAS_SIZE), Image.Resampling.LANCZOS)
    # FINAL hair bleed-pad. Locks rooted on the centre-back UV seam sample a few pixels outside the
    # hair tile; those strips must be hair-coloured, otherwise they pick up the SKIN / eye tiles and
    # show as tan patches at the nape. Done last so no later tile paint can overwrite it.
    fd = ImageDraw.Draw(final_im)
    hair_left = int(round(ATLAS_SIZE * 0.955))
    hair_r0 = int(round(ATLAS_SIZE * 0.245))
    hair_r1 = int(round(ATLAS_SIZE * 0.302))
    top = 0
    bot = int(round(ATLAS_SIZE * (1.0 - 0.750)))
    fd.rectangle([hair_left, top, ATLAS_SIZE - 1, bot], fill=hex_rgb("#171B18"))
    fd.rectangle([hair_r0, top, hair_r1, bot], fill=hex_rgb("#171B18"))
    final_im.save(ATLAS_PATH)
    print(f"Saved shared hand-painted {ATLAS_SIZE}x{ATLAS_SIZE} atlas: {ATLAS_PATH}")
    return ATLAS_PATH


def remap_uv_box_linear(obj, u0, v0, u1, v1, filter_fn=None):
    """Linearly rescale existing UVs (or filtered subset) of `obj` into [u0, v0, u1, v1]."""
    if obj.name == "Hair_PaintedScalp":
        return  # purpose-built hair UVs are authored in Phase 4; never rescale them into a flat swatch
    mesh = obj.data
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        uv_layer = mesh.uv_layers.new(name="UVMap")
    pts = []
    for poly in mesh.polygons:
        if filter_fn and not filter_fn(poly):
            continue
        for li in poly.loop_indices:
            pts.append(uv_layer.data[li].uv.copy())
    if not pts:
        return
    umin = min(p.x for p in pts)
    umax = max(p.x for p in pts)
    vmin = min(p.y for p in pts)
    vmax = max(p.y for p in pts)
    du = max(1e-5, umax - umin)
    dv = max(1e-5, vmax - vmin)
    for poly in mesh.polygons:
        if filter_fn and not filter_fn(poly):
            continue
        for li in poly.loop_indices:
            old = uv_layer.data[li].uv
            nu = u0 + (u1 - u0) * ((old.x - umin) / du)
            nv = v0 + (v1 - v0) * ((old.y - vmin) / dv)
            uv_layer.data[li].uv = (nu, nv)


def remap_all_uvs_to_atlas():
    """
    Ensure EVERY mesh object's UVs land accurately inside its designated quadrant/tile of
    the 512x512 shared atlas (`inohamata_atlas_512.png`).
    """
    # 1. Body_Head: planar front projection for front facial vertices so painted mouth line & nose accent align dead-on,
    #    and clean skin swatch for neck/back/ears/limbs!
    head = bpy.data.objects["Body_Head"]
    uv_h = head.data.uv_layers.active.data
    verts_h = head.data.vertices
    for poly in head.data.polygons:
        # Check if polygon faces forward (center Y < 0.005 and Z > 1.49)
        c = poly.center
        if c.y < 0.005 and c.z > 1.485 and abs(c.x) < 0.072:
            for li in poly.loop_indices:
                vco = verts_h[head.data.loops[li].vertex_index].co
                u = 0.125 + (vco.x / 0.160) * 0.175
                v = 0.538 + ((vco.z - 1.480) / (1.740 - 1.480)) * 0.180
                uv_h[li].uv = (max(0.038, min(0.212, u)), max(0.532, min(0.722, v)))
        else:
            # Clean plain skin patch inside [0.02..0.09, 0.64..0.73] (away from mouth/nose strokes!)
            for li in poly.loop_indices:
                vco = verts_h[head.data.loops[li].vertex_index].co
                uv_h[li].uv = (0.033 + 0.045 * (abs(vco.x) / 0.10),
                               max(0.545, min(0.715, 0.645 + 0.075 * ((vco.z - 1.41) / 0.33))))

    # Other skin objects -> plain warm skin region [0.02, 0.64, 0.10, 0.73]
    for oname in ("Body_Torso", "Body_Arms_Hands", "Body_Legs_Feet", "Body_Nose"):
        remap_uv_box_linear(bpy.data.objects[oname], 0.02, 0.65, 0.09, 0.73)

    # 2. Body_Eyes -> [0.26, 0.76, 0.49, 0.99] (each eye already spans [0..1]x[0..1]!)
    eyes = bpy.data.objects["Body_Eyes"]
    uv_e = eyes.data.uv_layers.active.data
    for poly in eyes.data.polygons:
        for li in poly.loop_indices:
            old = uv_e[li].uv
            # Keep [0..1] directly mapped to [0.26..0.49, 0.76..0.99]
            uv_e[li].uv = (0.26 + 0.23 * max(0.0, min(1.0, old.x)), 0.76 + 0.23 * max(0.0, min(1.0, old.y)))

    # 3. Body_Eyebrows -> dark hair-root region [0.02, 0.76, 0.22, 0.80] for crisp dark brows!
    remap_uv_box_linear(bpy.data.objects["Body_Eyebrows"], 0.02, 0.76, 0.22, 0.80)

    # 4. Hair_PaintedScalp already carries purpose-built cylindrical UVs written in Phase 4
    #    (u = azimuth, v = nape -> crown) so the painted hair mass, the undercut stipple and the
    #    carved SPIRAL motif land exactly where the atlas expects them. Nothing to remap here.

    # 5. Clothing_Scarf -> Charcoal scarf fold region [0.66, 0.77, 0.79, 0.99]
    remap_uv_box_linear(bpy.data.objects["Clothing_Scarf"], 0.66, 0.77, 0.79, 0.99)

    # 6. Cape_Cloak -> Smooth 3D angular/height UV projection onto [0.51, 0.01, 0.99, 0.75]!
    #    Using exact 3D vertex azimuth around the torso & vertical Z height guarantees silky-smooth,
    #    artifact-free flowing vine & scroll curves across the entire cape (zero sawtooth UV distortion
    #    above the ragged hem points, and hood cowl tucked onto plain charcoal cloth)!
    cape = bpy.data.objects["Cape_Cloak"]
    uv_c = cape.data.uv_layers.active.data
    verts_c = cape.data.vertices
    n_polys_c = len(cape.data.polygons)
    # Note: the last 36 polygons of Cape_Cloak are the sculpted upper-back cowl drape (`cowl_cols*3 = 36`)
    cowl_start_idx = n_polys_c - 36
    for pidx, poly in enumerate(cape.data.polygons):
        if pidx >= cowl_start_idx:
            # Map upper-back hood cowl cleanly to plain weathered charcoal top patch [0.68..0.82, 0.68..0.75]
            for li in poly.loop_indices:
                vco = verts_c[cape.data.loops[li].vertex_index].co
                u_h = 0.75 + (vco.x / 0.25) * 0.06
                v_h = 0.68 + ((vco.z - 1.25) / 0.20) * 0.06
                uv_c[li].uv = (max(0.66, min(0.84, u_h)), max(0.67, min(0.75, v_h)))
        else:
            for li in poly.loop_indices:
                vco = verts_c[cape.data.loops[li].vertex_index].co
                # Smooth azimuth around spine (0, +0.02, z):
                # Back (+Y) -> atan2(x, y) = 0 -> u_norm = 0.50 -> atlas u = 0.75!
                # Left (+X) -> atan2(+x, y) > 0 -> u_norm > 0.50 -> atlas u -> 0.98!
                # Right (-X) -> atan2(-x, y) < 0 -> u_norm < 0.50 -> atlas u -> 0.52!
                az = math.atan2(vco.x, vco.y - 0.01)  # in [-pi, +pi], 0 at Center Back (+Y)!
                un = 0.50 + (az / (0.82 * math.pi)) * 0.48
                un = max(0.01, min(0.99, un))
                vn = (vco.z - 0.42) / (1.44 - 0.42)   # 0.0 at lowest hem tip -> 1.0 at collar!
                vn = max(0.01, min(0.99, vn))
                uv_c[li].uv = (0.51 + 0.48 * un, 0.01 + 0.74 * vn)

    # 7. Clothing_Tunic -> Olive tunic [0.01, 0.26, 0.24, 0.49] (collar trim faces had old v > 0.40 -> map to dark trim v=0.45..0.49!)
    tunic = bpy.data.objects["Clothing_Tunic"]
    remap_uv_box_linear(tunic, 0.01, 0.26, 0.24, 0.49)

    # 8. Dark Cloth objects -> [0.26, 0.26, 0.49, 0.49]
    for oname in ("Clothing_Undershirt", "Clothing_Pants", "Clothing_LeftGlove", "Clothing_Sandals"):
        remap_uv_box_linear(bpy.data.objects[oname], 0.26, 0.26, 0.49, 0.49)

    # 9. Bandages & Belt Knot/Tassels -> [0.26, 0.51, 0.49, 0.74]
    remap_uv_box_linear(bpy.data.objects["Clothing_Bandages"], 0.26, 0.51, 0.49, 0.74)
    remap_uv_box_linear(bpy.data.objects["Props_BeltKnot_Tassels"], 0.27, 0.52, 0.48, 0.58)

    # 10. Leather & Metal Buckles (`Clothing_Belt_Straps`, `Clothing_SandalStraps`, `Props_BeltPouches`):
    #     Faces originally tagged with Metal UV (`old.x > 0.75`) go to Metal Buckle tile `[0.82, 0.84, 0.98, 0.98]`;
    #     Leather strap/pouch faces go to Leather tile `[0.01, 0.01, 0.23, 0.24]`!
    for oname in ("Clothing_Belt_Straps", "Clothing_SandalStraps", "Props_BeltPouches"):
        obj = bpy.data.objects[oname]
        remap_uv_box_linear(obj, 0.82, 0.84, 0.98, 0.98,
                            filter_fn=lambda p, o=obj: o.data.uv_layers.active.data[p.loop_indices[0]].uv.x > 0.75)
        remap_uv_box_linear(obj, 0.01, 0.16, 0.23, 0.24,
                            filter_fn=lambda p, o=obj: o.data.uv_layers.active.data[p.loop_indices[0]].uv.x <= 0.75 and oname != "Props_BeltPouches")
        if oname == "Props_BeltPouches":
            remap_uv_box_linear(obj, 0.01, 0.01, 0.23, 0.15,
                                filter_fn=lambda p, o=obj: o.data.uv_layers.active.data[p.loop_indices[0]].uv.x <= 0.75)

    # 11. Props_ScrollCase:
    #     - Cylinder faces (`0.23 <= old.x <= 0.50`) -> Scroll Case + Spiral Emblem tile `[0.245, 0.01, 0.495, 0.245]`!
    #     - Clasp medallion (`old.x > 0.75`) -> Metal tile `[0.82, 0.84, 0.98, 0.98]`
    #     - Lanyard & hanger strap (`old.x < 0.235`) -> Stitched leather tile `[0.01, 0.16, 0.23, 0.24]`
    sc = bpy.data.objects["Props_ScrollCase"]
    uv_s = sc.data.uv_layers.active.data
    for poly in sc.data.polygons:
        u_first = uv_s[poly.loop_indices[0]].uv.x
        if u_first > 0.75:
            for li in poly.loop_indices:
                uv_s[li].uv = (0.90, 0.91)
        elif u_first < 0.235:
            for li in poly.loop_indices:
                old = uv_s[li].uv
                uv_s[li].uv = (0.02 + 0.18 * (old.x / 0.24), 0.17 + 0.06 * ((old.y - 0.28) / 0.10))
        else:
            # Cylinder body: old u in [0.24..0.49], old v in [0.02..0.28] -> scale v cleanly into [0.01..0.245]!
            for li in poly.loop_indices:
                old = uv_s[li].uv
                vn = (old.y - 0.02) / (0.28 - 0.02)
                uv_s[li].uv = (old.x, 0.01 + 0.235 * max(0.0, min(1.0, vn)))


def wire_materials_to_shared_atlas(atlas_path):
    """
    Connect all 8 character materials (`Mat_Skin`, `Mat_Hair`, `Mat_Eyes`, `Mat_Tunic`,
    `Mat_DarkCloth`, `Mat_CapeScarf`, `Mat_Leather`, `Mat_Bandages`) to the ONE shared
    512x512 hand-painted texture atlas (`inohamata_atlas_512.png`), packed inside the .blend
    for 100% self-contained .blend and .glb export!
    """
    atlas_img = bpy.data.images.load(atlas_path, check_existing=True)
    atlas_img.name = "Inohamata_Atlas_512"
    atlas_img.pack()

    roughness_map = {
        "Mat_Skin":      0.72,
        "Mat_Hair":      0.86,
        "Mat_Eyes":      0.28,  # Slight anime cornea gloss!
        "Mat_Tunic":     0.85,
        "Mat_DarkCloth": 0.86,
        "Mat_CapeScarf": 0.88,
        "Mat_Leather":   0.62,
        "Mat_Bandages":  0.88,
    }

    for mname, rough in roughness_map.items():
        mat = bpy.data.materials.get(mname)
        if mat is None:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (300, 0)

        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (0, 0)
        bsdf.inputs["Roughness"].default_value = rough
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.22 if mname != "Mat_Eyes" else 0.45

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-320, 0)
        tex.image = atlas_img
        tex.interpolation = 'Linear'

        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def render_phase6_detail_closeups():
    """
    Render high-clarity textured close-ups verifying every painted detail from Phase 6:
      1) Face, Almond Green Eyes, Calm Mouth & Side-Swept Fringe
      2) Left Side Undercut Swirl & Hair Highlight Streaks
      3) Ragged Cape Back Vine / Scroll Pattern & Weathered Hem
      4) Thigh Scroll Case Spiral Emblem & Stitched Leather Belt/Pouches
    """
    scene = bpy.context.scene
    mu.ensure_studio_lights(scene)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 24
    scene.render.film_transparent = False
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.22, 0.22, 0.25, 1.0)

    cam_data = bpy.data.cameras.new("Cam_TexCheck")
    cam_data.type = 'ORTHO'
    cam_obj = bpy.data.objects.new("Cam_TexCheck", cam_data)
    mu.get_or_create_collection("Reference").objects.link(cam_obj)

    def shoot(pos, target, scale, rx=420, ry=420):
        cam_obj.location = Vector(pos)
        direction = (Vector(target) - Vector(pos)).normalized()
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        cam_obj.data.ortho_scale = scale
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        scene.camera = cam_obj
        out = "/tmp/p6_shot.png"
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        return Image.open(out).convert("RGB")

    s_face   = shoot(( 0.00, -0.80, 1.61), ( 0.00,  0.00, 1.60), 0.34)
    s_hair   = shoot(( 0.80, -0.18, 1.64), ( 0.00,  0.02, 1.62), 0.34)
    s_cape   = shoot(( 0.00,  1.20, 0.94), ( 0.00,  0.14, 0.94), 1.06)
    s_scroll = shoot((-0.72, -0.58, 0.75), (-0.21, -0.01, 0.73), 0.30)

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)

    atlas_im = Image.open(ATLAS_PATH).convert("RGB").resize((420, 420), Image.Resampling.NEAREST)

    panels = [
        ("512x512 Shared Hand-Painted Atlas", atlas_im),
        ("Face, Green Almond Eyes & Fringe", s_face),
        ("Undercut Swirl & Hair Highlights", s_hair),
        ("Cape Vine Pattern & Weathered Hem", s_cape),
        ("Scroll Case Spiral Emblem & Lanyard", s_scroll),
    ]

    board = Image.new("RGB", (420 * 5 + 16 * 6, 420 + 64), (20, 20, 24))
    d = ImageDraw.Draw(board)
    for i, (title, pim) in enumerate(panels):
        x = 16 + i * (420 + 16)
        d.text((x + 4, 14), title, fill=(240, 228, 188))
        board.paste(pim, (x, 42))

    out_path = f"{mu.RENDER_DIR}/phase6_checkpoint_texture_details.png"
    board.save(out_path)
    print("Saved Phase 6 texture close-up board:", out_path)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase5.blend")
    atlas_path = generate_512_atlas()
    remap_all_uvs_to_atlas()
    wire_materials_to_shared_atlas(atlas_path)

    render_phase6_detail_closeups()
    mu.render_ortho_checkpoint(
        "PHASE 6: Textured Orthographic Views (512x512 Shared Atlas)",
        "phase6_checkpoint_textured_ortho.png",
        samples=20,
    )

    bpy.ops.wm.save_as_mainfile(filepath=f"{mu.EXPORT_DIR}/inohamata_phase6.blend")
    print("Phase 6 complete!")
    sys.stdout.flush()
    os._exit(0)
