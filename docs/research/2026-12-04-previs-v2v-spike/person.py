import bpy, math, sys
cut = sys.argv[sys.argv.index("--")+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'
sc.render.resolution_x,sc.render.resolution_y=1280,720; sc.render.fps=24; sc.frame_start,sc.frame_end=1,120
sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='OBJECT'; sh.show_cavity=True; sh.show_shadows=True
sc.world=bpy.data.worlds.new("w"); sc.world.color=(0.55,0.58,0.62)
G=(0.75,0.75,0.75,1)
def prim(kind,loc=(0,0,0),parent=None,scale=(1,1,1),col=G,**kw):
    getattr(bpy.ops.mesh,kind)(location=loc,**kw); o=bpy.context.active_object; o.scale=scale; o.color=col
    if parent: o.parent=parent
    return o
def empty(loc,parent=None):
    e=bpy.data.objects.new("e",None); sc.collection.objects.link(e); e.location=loc
    if parent: e.parent=parent
    return e
floor=prim("primitive_plane_add",scale=(40,40,1),col=(0.45,0.45,0.45,1),size=1)
for i in range(-8,9):
    for j in range(-6,7):
        if (i+j)%2==0: prim("primitive_plane_add",loc=(i*1.5,j*1.5,0.005),scale=(1.5,1.5,1),col=(0.62,0.62,0.62,1),size=1)
# mannequin (height ~1.75), root empty
root=empty((0,0,0))
hip=empty((0,0,0.95),root)
prim("primitive_cylinder_add",(0,0,0.25),hip,scale=(0.17,0.11,0.30),radius=1,depth=2)  # torso lower
prim("primitive_cylinder_add",(0,0,0.55),hip,scale=(0.20,0.12,0.25),radius=1,depth=2)  # chest
prim("primitive_uv_sphere_add",(0,0,0.95),hip,scale=(0.11,0.12,0.14),radius=1)         # head
prim("primitive_cylinder_add",(0,0,0.78),hip,scale=(0.045,0.045,0.05),radius=1,depth=2) # neck
def limb(parent,loc,upper,lower,name):
    j1=empty(loc,parent)
    prim("primitive_cylinder_add",(0,0,-upper/2),j1,scale=(0.05,0.05,upper/2),radius=1,depth=2)
    j2=empty((0,0,-upper),j1)
    prim("primitive_cylinder_add",(0,0,-lower/2),j2,scale=(0.04,0.04,lower/2),radius=1,depth=2)
    prim("primitive_uv_sphere_add",(0,0,-lower-0.04),j2,scale=(0.045,0.03,0.06),radius=1)  # hand/foot blob
    return j1,j2
shL,elL=limb(hip,(-0.24,0,0.68),0.30,0.27,"armL")
shR,elR=limb(hip,(0.24,0,0.68),0.30,0.27,"armR")
hpL,knL=limb(hip,(-0.09,0,0.0),0.44,0.44,"legL")
hpR,knR=limb(hip,(0.09,0,0.0),0.44,0.44,"legR")
if cut=="gesture":
    # right arm raises and holds a cup; slight torso lean
    prim("primitive_cylinder_add",(0,-0.0,-0.36),elR,scale=(0.04,0.04,0.05),radius=1,depth=2,col=(0.9,0.9,0.9,1))  # cup
    for f,(sx,ex) in {1:(0,0),50:(-1.2,-1.6),120:(-1.3,-1.9)}.items():
        shR.rotation_euler=(sx,0,0); shR.keyframe_insert("rotation_euler",frame=f)
        elR.rotation_euler=(ex,0,0); elR.keyframe_insert("rotation_euler",frame=f)
    for f,x in {1:0,120:0.10}.items():
        hip.rotation_euler=(x,0,0); hip.keyframe_insert("rotation_euler",frame=f)
    root.rotation_euler=(0,0,math.radians(15))
    cam_d=bpy.data.cameras.new("c"); cam_d.lens=50
    cam=bpy.data.objects.new("cam",cam_d); sc.collection.objects.link(cam); sc.camera=cam
    tgt=empty((0,0,1.55)); 
    c=cam.constraints.new('TRACK_TO'); c.target=tgt; c.track_axis='TRACK_NEGATIVE_Z'; c.up_axis='UP_Y'
    for f,loc in {1:(1.2,-4.5,1.6),120:(0.5,-2.2,1.55)}.items(): cam.location=loc; cam.keyframe_insert("location",frame=f)
else:
    # walk: root moves along +x, legs/arms swing
    for f in range(1,121,1):
        t=(f-1)/119; root.location=(-3.5+7*t,0,0); root.keyframe_insert("location",frame=f)
    root.rotation_euler=(0,0,math.radians(-90)); 
    for f in range(1,121,6):
        ph=2*math.pi*(f-1)/24; a=0.6*math.sin(ph)
        for j,s in ((hpL,a),(hpR,-a),(shL,-a*0.8),(shR,a*0.8)):
            j.rotation_euler=(s,0,0); j.keyframe_insert("rotation_euler",frame=f)
        for j,s in ((knL,max(0,-a)*1.2),(knR,max(0,a)*1.2)):
            j.rotation_euler=(s*1.0,0,0); j.keyframe_insert("rotation_euler",frame=f)
        hip.location=(0,0,0.95+0.03*abs(math.sin(ph))); hip.keyframe_insert("location",frame=f)
    cam_d=bpy.data.cameras.new("c"); cam_d.lens=55
    cam=bpy.data.objects.new("cam",cam_d); sc.collection.objects.link(cam); sc.camera=cam
    tgt=empty((0,0,1.1)); tgt.parent=None
    for f in range(1,121,4):
        t=(f-1)/119; tgt.location=(-3.5+7*t,0,1.1); tgt.keyframe_insert("location",frame=f)
    c=cam.constraints.new('TRACK_TO'); c.target=tgt; c.track_axis='TRACK_NEGATIVE_Z'; c.up_axis='UP_Y'
    cam.location=(0.5,-6.5,1.5)
sc.render.image_settings.media_type='VIDEO'
sc.render.image_settings.file_format='FFMPEG'; sc.render.ffmpeg.format='MPEG4'; sc.render.ffmpeg.codec='H264'
sc.render.filepath=f"/tmp/previs-spike2/plate_{cut}.mp4"
bpy.ops.wm.save_as_mainfile(filepath=f"/tmp/previs-spike2/plate_{cut}.blend")
bpy.ops.render.render(animation=True)
