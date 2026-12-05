"""Render depth-cue reference images (Workbench, studio light): same room and man as the flat refs, but in 3D."""
import bpy, math, sys
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"; sh.studio_light = "Default" if False else sh.studio_light; sh.color_type = "OBJECT"; sh.show_shadows = True; sh.shadow_intensity = 0.35
    sh.show_cavity = False
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.8, 0.88, 0.95)
    return sc

def box(name, loc, size, rgb):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = size; o.color = (*rgb, 1)
    return o

def room():
    TEAL, WOOD1, WOOD2, WIN, CAB = (0.05, 0.62, 0.62), (0.85, 0.52, 0.22), (0.72, 0.42, 0.16), (0.9, 0.97, 1.0), (0.5, 0.27, 0.12)
    box("back", (0, 3.0, 1.5), (12, 0.1, 3.0), TEAL)
    box("left", (-6, -1.0, 1.5), (0.1, 8.0, 3.0), TEAL)
    box("right", (6, -1.0, 1.5), (0.1, 8.0, 3.0), TEAL)
    for i in range(24):                                   # planks: strong perspective cue on the floor
        box(f"plank{i}", (-5.75 + i * 0.5, -1.0, -0.05), (0.505, 8.0, 0.1), WOOD1 if i % 2 else WOOD2)
    box("window_frame", (2.0, 2.93, 1.6), (2.2, 0.06, 1.5), (1.0, 1.0, 1.0))
    box("window", (2.0, 2.89, 1.6), (2.0, 0.06, 1.3), WIN)
    box("cabinet", (-3.2, 2.5, 0.9), (1.0, 0.7, 1.8), CAB)

def man(x, facing_right=True, y=0.0):
    ORANGE, JEANS, SKIN, HAIR = (1.0, 0.36, 0.0), (0.10, 0.22, 0.75), (1.0, 0.78, 0.62), (0.05, 0.04, 0.04)
    box("torso", (x, y, 1.15), (0.5, 0.28, 0.62), ORANGE)
    box("armL", (x - 0.32, y, 1.15), (0.14, 0.2, 0.6), ORANGE); box("armR", (x + 0.32, y, 1.15), (0.14, 0.2, 0.6), ORANGE)
    box("legL", (x - 0.12, y, 0.4), (0.2, 0.22, 0.8), JEANS); box("legR", (x + 0.12, y, 0.4), (0.2, 0.22, 0.8), JEANS)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(x, y, 1.62)); h = bpy.context.object; h.color = (*SKIN, 1)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(x, y + 0.02, 1.68)); c = bpy.context.object; c.scale = (1, 1, 0.6); c.color = (*HAIR, 1)
    box("nose", (x + (0.15 if facing_right else 0), y - (0 if facing_right else 0.15), 1.6), (0.06, 0.06, 0.05), SKIN)

def cam(pos, target, lens, res):
    sc = bpy.context.scene
    bpy.ops.object.camera_add(location=pos); c = bpy.context.object; sc.camera = c
    c.data.lens = lens; c.data.sensor_width = 36
    d = Vector(target) - Vector(pos); c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100

def shot(name, build, pos, target, lens, res):
    sc = reset(); build(); cam(pos, target, lens, res)
    sc.render.filepath = f"{out}/{name}.png"; bpy.ops.render.render(write_still=True)

shot("REF-S01-C01-panel3d", lambda: (room(), man(-2.2)), (0, -6, 1.5), (0, 0, 1.0), 35, (1280, 720))
shot("REF-LOC-01-view-front3d", room, (0, -6, 1.5), (0, 0, 1.0), 35, (1280, 720))
shot("REF-CHR-01-front3d", lambda: (box("bg", (0, 2, 1), (8, 0.1, 4), (0.92, 0.92, 0.94)), man(0, y=0)), (0, -3.4, 1.15), (0, 0, 1.0), 50, (768, 1024))
print("done")
