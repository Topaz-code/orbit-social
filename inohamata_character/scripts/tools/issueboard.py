"""
Render the six-panel defect evidence board (arm / neck / legs / hair front / side / back).
Writes renders/phase7_fix_six_issues.png; tools/build_package.py only packages it.
"""
import bpy, math, sys
from mathutils import Euler, Vector
sys.path.insert(0,'/home/user/orbit-social/inohamata_character/scripts')
import mesh_utils as mu
from PIL import Image, ImageDraw, ImageFont
bpy.ops.wm.open_mainfile(filepath='/home/user/orbit-social/inohamata_character/exports/inohamata_shinobi.blend')
scene=bpy.context.scene; mu.ensure_studio_lights(scene)
ref=bpy.data.collections.get("Reference")
for o in ref.objects:
    if o.type=='MESH': o.hide_render=True
scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=64
scene.cycles.use_denoising=False
scene.render.film_transparent=True
cd=bpy.data.cameras.new("c"); c=bpy.data.objects.new("c",cd); ref.objects.link(c)
cd.type='ORTHO'; scene.camera=c
def aim(t,rot,s,p,rx=760,ry=760):
    scene.render.resolution_x=rx; scene.render.resolution_y=ry
    cd.ortho_scale=s
    e=Euler([math.radians(a) for a in rot],'XYZ'); c.rotation_euler=e
    c.location=Vector(t)-(e.to_matrix()@Vector((0,0,-1)))*3.0
    scene.render.filepath=p; bpy.ops.render.render(write_still=True)
    return Image.open(p).convert('RGBA')
shots=[
 ('arm',  (0.32,0.01,1.10),(88,0,-26),0.36),
 ('neck', (0.0,0.02,1.56),(88,0,12),0.26),
 ('legs', (0.0,0.0,0.42),(88,0,0),0.44),
 ('hair_f',(0.0,0.03,1.665),(86,0,0),0.28),
 ('hair_s',(0.0,0.05,1.665),(86,0,90),0.28),
 ('hair_b',(0.0,0.05,1.665),(86,0,180),0.28),
]
ims=[]
for nm,t,rot,s in shots:
    ims.append(aim(t,rot,s,f'/tmp/work/ib_{nm}.png'))
TILE=520
board=Image.new('RGB',(TILE*3,TILE*2+50),(30,32,38))
d=ImageDraw.Draw(board)
labels=["1. ARM  olive sleeve > black band > white wrap","2. NECK  cowl closed, no bare nape",
        "3. PANTS > CALF WRAP  level cuff, no skin","4. HAIR front  spiky fringe over the brow",
        "5. HAIR side  long swept sidelock","6. HAIR back  mop ends above the shaved swirl"]
for i,(im,lab) in enumerate(zip(ims,labels)):
    bg=Image.new('RGBA',im.size,(30,32,38,255))
    rgb=Image.alpha_composite(bg,im).convert('RGB').resize((TILE,TILE),Image.LANCZOS)
    x=(i%3)*TILE; y=(i//3)*(TILE+25)+25
    board.paste(rgb,(x,y))
    d.text((x+8, y-18 if i>=3 else 8), lab, fill=(240,230,190))
board.save('/home/user/orbit-social/inohamata_character/renders/phase7_fix_six_issues.png')
print('saved evidence board', board.size)
