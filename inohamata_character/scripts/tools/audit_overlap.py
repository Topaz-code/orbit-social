"""Interpenetration audit: BVH overlap counts between every pair of character objects.

Run with:  /tmp/run_bpy.sh inohamata_character/scripts/tools/audit_overlap.py [blend_path]

"Overlap" counts intersecting polygon pairs, so a garment legitimately layered over a body
(cuff over a calf wrap, strap sunk into cloth) always reports a non-zero count. Use it as a
trend signal when changing clearances, not as an absolute pass/fail gate.
"""
import sys
import bpy
from mathutils.bvhtree import BVHTree

DEFAULT = "/home/user/orbit-social/inohamata_character/exports/inohamata_shinobi.blend"
blend = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith(".blend") else DEFAULT

bpy.ops.wm.open_mainfile(filepath=blend)

CHAR = [o for o in bpy.data.objects if o.type == "MESH" and o.users_collection
        and o.users_collection[0].name != "Reference"]


def tree(obj):
    me = obj.data
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices],
                               [tuple(p.vertices) for p in me.polygons])
    return bvh, [p.center.copy() for p in me.polygons]


cache = {}
rows = []
for i, a in enumerate(CHAR):
    for b in CHAR[i + 1:]:
        ta, ca = cache.setdefault(a.name, tree(a))
        tb, cb = cache.setdefault(b.name, tree(b))
        ov = ta.overlap(tb)
        if ov:
            rows.append((len(ov), a.name, b.name, ca, cb, ov))

rows.sort(reverse=True)
print("=== overlaps: %d" % len(rows))
for n, a, b, ca, cb, ov in rows:
    print("%5d  %-26s <-> %s" % (n, a, b))

if "-v" in sys.argv:
    for n, a, b, ca, cb, ov in rows:
        print("\n### %s <-> %s: %d" % (a, b, n))
        for ia, ib in ov[:8]:
            pa, pb = ca[ia], cb[ib]
            print("  %+.3f,%+.3f,%+.3f  |  %+.3f,%+.3f,%+.3f"
                  % (pa.x, pa.y, pa.z, pb.x, pb.y, pb.z))
