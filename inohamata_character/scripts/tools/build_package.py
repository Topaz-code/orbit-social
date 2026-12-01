"""Assemble the "three reported defects" evidence board and the deliverable ZIP.

Run with:  /tmp/run_bpy.sh inohamata_character/scripts/tools/build_package.py

Reads the 3x3 close-up board plus the final showcase, writes:
  renders/phase7_fix_six_issues.png   (hair / shoulder / pants->calf, current revision)
  exports/Inohamata_Chronicles_3D_Character_Package.zip
"""
import os
import zipfile

from PIL import Image, ImageDraw

ROOT = "/home/user/orbit-social/inohamata_character"
TILE = 520

board = Image.open(f"{ROOT}/renders/phase7_closeup_board.png").convert("RGB")

# Panels 1 and 2 come from the dedicated close-ups; panel 3 from the 3x3 board.
arm = Image.open(f"{ROOT}/renders/phase7_fix1_arm_continuity.png").convert("RGB")
neck = board.crop((0, 0, TILE, TILE))
legs = board.crop((0, 2 * TILE, TILE, 3 * TILE))

LABELS = [
    "1. ARM - sleeve, wrap and hand read as one continuous limb",
    "2. NECK - short wide cowl, closed around the neck and nape",
    "3. PANTS -> CALF WRAP - level cuff, wrap tucked inside",
]
PANELS = [arm.resize((TILE, TILE * arm.size[1] // arm.size[0])), neck, legs]

out = Image.new("RGB", (TILE * 3, TILE + 44), (30, 32, 38))
d = ImageDraw.Draw(out)
for i, (pim, label) in enumerate(zip(PANELS, LABELS)):
    ph = pim.size[1]
    top = 44 + max(0, (TILE - ph) // 2)
    out.paste(pim.crop((0, 0, TILE, min(ph, TILE))), (i * TILE, top))
    d.text((i * TILE + 8, 16), label, fill=(240, 230, 190))
fix_board = f"{ROOT}/renders/phase7_fix_six_issues.png"
# NOTE: the six-panel evidence board is produced by scripts/tools/issueboard.py; do not regenerate
# or crop it here or the arm/neck/legs panels get truncated.
print("evidence board:", fix_board, os.path.exists(fix_board))

FILES = [
    ("exports/inohamata_shinobi.blend", "inohamata_shinobi.blend"),
    ("exports/inohamata_shinobi.glb", "inohamata_shinobi.glb"),
    ("textures/inohamata_atlas_512.png", "inohamata_atlas_512.png"),
    ("exports/phase7_audit_report.json", "phase7_audit_report.json"),
    ("renders/phase7_final_showcase.png", "renders/phase7_final_showcase.png"),
    ("renders/phase7_checkpoint_final_ortho.png", "renders/phase7_checkpoint_final_ortho.png"),
    ("renders/phase7_fix_six_issues.png", "renders/phase7_fix_six_issues.png"),
    ("renders/phase7_closeup_board.png", "renders/phase7_closeup_board.png"),
    ("renders/phase7_hair_vs_reference.png", "renders/phase7_hair_vs_reference.png"),
    ("renders/phase6_checkpoint_textured_ortho.png", "renders/phase6_checkpoint_textured_ortho.png"),
]

zip_path = f"{ROOT}/exports/Inohamata_Chronicles_3D_Character_Package.zip"
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for src, dst in FILES:
        p = os.path.join(ROOT, src)
        if os.path.exists(p):
            z.write(p, dst)
            print("  +", dst, os.path.getsize(p) // 1024, "KB")
        else:
            print("  MISSING", src)
print("zip", os.path.getsize(zip_path) // 1024, "KB ->", zip_path)
