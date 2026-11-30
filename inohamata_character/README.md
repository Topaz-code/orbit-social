# Inohamata Chronicles — Low-Poly Shinobi Character

A game-ready low-poly character built procedurally in Blender 4.2 (bpy) to match the
supplied turnaround sheets.

## Specs

| Metric | Value |
| --- | --- |
| Triangles | 7,610 (budget 9,000) |
| Vertices | 4,276 |
| Materials | 8 |
| Atlas | single 512×512 hand-painted texture |
| Bones | 26 (skinned armature) |
| Height | 1.7625 m to the hair crown (~1.74 m skull crown) |
| Pose | A-pose, rest pose matches the bind |
| Ngons | 0 (all quads triangulated on export) |

## Rebuild

Run in order with Blender 4.2. Each phase writes a checkpoint `.blend` to `exports/`
and a render to `renders/`:

```
blender -b -P scripts/phase1_setup.py
blender -b -P scripts/phase2_body.py
blender -b -P scripts/phase3_clothing.py
blender -b -P scripts/phase4_cape_hair.py
blender -b -P scripts/phase5_props.py
blender -b -P scripts/phase6_texturing.py
blender -b -P scripts/phase7_cleanup_export.py
```

Then regenerate the review assets:

```
blender -b -P scripts/tools/audit_overlap.py     # interpenetration report
blender -b -P scripts/tools/render_closeups.py   # 3x3 close-up board
blender -b -P scripts/tools/build_package.py     # evidence board + ZIP
```

## Outputs (`exports/`)

* `inohamata_shinobi.blend` — full scene, rigged and named
* `inohamata_shinobi.glb` — glTF 2.0 binary, embedded atlas
* `phase7_audit_report.json` — metrics + interpenetration clusters
* `Inohamata_Chronicles_3D_Character_Package.zip` — everything above plus renders

The `.blend`/`.glb`/`.zip`/renders are build artefacts and are git-ignored; they are
published to the project's Google Drive folder.

## Layout

* `scripts/mesh_utils.py` — ring lofting, palette, render helpers
* `scripts/phase1..7` — one script per build phase
* `scripts/tools/` — audit, render and packaging utilities
* `references/` — turnaround sheets and detail crops
* `textures/inohamata_atlas_512.png` — the painted atlas
