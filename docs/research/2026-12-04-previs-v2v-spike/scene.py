import bpy, math, sys, mathutils
move = sys.argv[sys.argv.index("--")+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.fps = 24; sc.frame_start, sc.frame_end = 1, 120
sh = sc.display.shading; sh.light='STUDIO'; sh.color_type='OBJECT'; sh.show_cavity=True; sh.show_shadows=True
sc.world = bpy.data.worlds.new("w"); sc.world.color=(0.55,0.58,0.62)
def add(op, loc, scale, col):
    op(location=loc); o=bpy.context.active_object; o.scale=scale; o.color=(*col,1); return o
add(lambda **k: bpy.ops.mesh.primitive_plane_add(size=1,**k),(0,0,0),(30,30,1),(0.45,0.45,0.45))
# checker-ish tiles for tracking
for i in range(-4,5):
    for j in range(-4,5):
        if (i+j)%2==0: add(lambda **k: bpy.ops.mesh.primitive_plane_add(size=1,**k),(i*1.5,j*1.5,0.005),(1.5,1.5,1),(0.62,0.62,0.62))
add(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1,**k),(0,0,0.75),(1.6,1.0,1.5),(0.8,0.8,0.8))
add(lambda **k: bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6,**k),(2.4,1.2,0.6),(1,1,1),(0.7,0.7,0.7))
add(lambda **k: bpy.ops.mesh.primitive_cylinder_add(radius=0.5,depth=2.2,**k),(-2.5,0.8,1.1),(1,1,1),(0.9,0.9,0.9))
add(lambda **k: bpy.ops.mesh.primitive_cone_add(radius1=0.7,depth=1.6,**k),(1.0,-2.2,0.8),(1,1,1),(0.6,0.6,0.6))
add(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1,**k),(-1.6,-2.0,0.4),(1,1,0.8),(0.75,0.75,0.75))
cam_d = bpy.data.cameras.new("c"); cam_d.lens=35
cam = bpy.data.objects.new("cam",cam_d); sc.collection.objects.link(cam); sc.camera=cam
tgt = bpy.data.objects.new("t",None); sc.collection.objects.link(tgt); tgt.location=(0,0,0.9)
c=cam.constraints.new('TRACK_TO'); c.target=tgt; c.track_axis='TRACK_NEGATIVE_Z'; c.up_axis='UP_Y'
def key(f,loc): sc.frame_set(f); cam.location=loc; cam.keyframe_insert("location",frame=f)
if move=="dolly":
    key(1,(0,-9,1.6)); key(120,(0,-4,1.3))
elif move=="pan":
    cam.constraints.remove(c); cam.location=(0,-7,1.5)
    cam.rotation_euler=(math.radians(88),0,math.radians(-28)); cam.keyframe_insert("rotation_euler",frame=1)
    cam.rotation_euler=(math.radians(88),0,math.radians(28)); cam.keyframe_insert("rotation_euler",frame=120)
elif move=="orbit":
    for f in range(1,121,6):
        a=math.radians(-50+100*(f-1)/119); key(f,(7*math.sin(a),-7*math.cos(a),2.0))
    key(120,(7*math.sin(math.radians(50)),-7*math.cos(math.radians(50)),2.0))
for fc in cam.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if hasattr(cam.animation_data.action,'layers') else cam.animation_data.action.fcurves:
    for kp in fc.keyframe_points: kp.interpolation='LINEAR' if move!="orbit" else 'BEZIER'
sc.render.image_settings.media_type='VIDEO' if hasattr(sc.render.image_settings,'media_type') else None
sc.render.image_settings.file_format='FFMPEG'; sc.render.ffmpeg.format='MPEG4'; sc.render.ffmpeg.codec='H264'
sc.render.filepath=f"/tmp/previs-spike/plate_{move}.mp4"
bpy.ops.wm.save_as_mainfile(filepath=f"/tmp/previs-spike/plate_{move}.blend")
bpy.ops.render.render(animation=True)
