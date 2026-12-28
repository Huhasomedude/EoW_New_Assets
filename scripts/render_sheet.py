"""Contact-sheet preview:  python3 render_sheet.py out.png cols spacing frame_fraction:clip file1.glb ..."""
import bpy, sys, math, os
from mathutils import Vector
out, cols, sp, pose = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
frac, clip = pose.split(':')
files = sys.argv[5:]
bpy.ops.wm.read_factory_settings(use_empty=True)
import addon_utils; addon_utils.enable('io_scene_gltf2')
sc = bpy.context.scene
rows = math.ceil(len(files) / cols)
for i, f in enumerate(files):
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=f)
    new = [o for o in sc.objects if o not in before]
    for o in new:
        if o.animation_data:
            o.animation_data.action = None
            for tr in o.animation_data.nla_tracks:
                tr.mute = True
                if clip and tr.name.startswith(clip) and tr.strips:
                    a = tr.strips[0].action
                    o.animation_data.action = a
    holder = bpy.data.objects.new('h%d' % i, None); sc.collection.objects.link(holder)
    for o in new:
        if o.parent is None:
            o.parent = holder
    holder.location = ((i % cols) * sp, 0, -(i // cols) * sp)
    holder.rotation_euler = (0, 0, math.radians(float(os.environ.get('YAW', '28'))))
if clip:
    acts = [a for a in bpy.data.actions]
    sc.frame_set(int(float(frac) * 30))
w = cols * sp; h = rows * sp
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = max(w, h)
co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
center = Vector(((cols - 1) * sp / 2, 0, -(rows - 1) * sp / 2 + sp * float(os.environ.get('ZOFF', '0.42'))))
el = math.radians(float(os.environ.get('ELEV', '12')))
co.location = center + Vector((0, -math.cos(el), math.sin(el))) * 30
co.rotation_euler = (math.radians(90) - el, 0, 0)
for d, e, col in (((-0.6, -0.8, 0.8), 3.2, (1, .95, .88)), ((0.9, -0.3, 0.3), 1.2, (.7, .8, 1)), ((0.2, 0.9, 0.6), 2.5, (1, 1, 1))):
    l = bpy.data.lights.new('s', 'SUN'); l.energy = e; l.color = col
    lo = bpy.data.objects.new('s', l); sc.collection.objects.link(lo)
    lo.rotation_euler = Vector(d).to_track_quat('Z', 'Y').to_euler()
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs[0].default_value = (0.09, 0.1, 0.13, 1)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
W = int(os.environ.get('W', '1400'))
sc.render.resolution_x = W; sc.render.resolution_y = max(200, int(W * h / w))
sc.view_settings.view_transform = 'Standard'
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
