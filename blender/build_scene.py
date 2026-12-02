# Plan B cutout-rig scene builder (Blender 4.5 headless).
# Builds a bone-rigged 2D character from limb PNGs + rig.json, animates a walk-in
# and a talking beat, renders a PNG sequence for ffmpeg muxing.
# Usage: blender -b -P blender/build_scene.py -- --character art/placeholder --out out/scene1 --engine EEVEE
import bpy, json, math, os, sys, random
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index('--')+1:]
opt = dict(zip(argv[::2], argv[1::2]))
CHAR = opt.get('--character', 'art/placeholder')
OUT = opt.get('--out', 'out/scene1')
ENGINE = opt.get('--engine', 'EEVEE').upper()
FPS = 24
DURATION = 8.5
W, H = 1080, 1920
W = int(opt.get('--width', W)); H = int(opt.get('--height', H))
FSTART = int(opt.get('--fstart', '1')); FEND = int(opt.get('--fend', '0'))

repo = os.getcwd()
cdir = os.path.join(repo, CHAR)
rig = json.load(open(os.path.join(cdir, 'rig.json')))
SCALE = rig['height_units'] / rig['char_px']
J = {k: (v[0]*SCALE, v[1]*SCALE) for k, v in rig['joints_px'].items()}

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, FPS
sc.frame_start, sc.frame_end = FSTART, (FEND or int(DURATION*FPS))
if ENGINE == 'WORKBENCH':
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.color_type = 'TEXTURE'
elif ENGINE == 'EEVEE':
    try: sc.render.engine = 'BLENDER_EEVEE_NEXT'
    except: sc.render.engine = 'BLENDER_EEVEE'
else: sc.render.engine = 'CYCLES'
if ENGINE != 'EEVEE': sc.cycles.samples = 16
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
frames_dir = os.path.join(repo, OUT, 'frames')
os.makedirs(frames_dir, exist_ok=True)
sc.render.filepath = os.path.join(frames_dir, 'f_')

# --- world / background ---
w = bpy.data.worlds.new('w'); sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.03, 0.025, 0.04, 1)
bg.inputs[1].default_value = 1.0

# --- armature ---
arm_data = bpy.data.armatures.new('rig')
arm = bpy.data.objects.new('rig', arm_data)
sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones
bone_defs = {}
for b in rig['bones']:
    ebones = eb.new(b['name'])
    pivot = J[b['tail']]          # rig 'tail' = pivot joint (shoulder, hip, ...)
    if 'head' in b: far = J[b['head']]
    else: far = (pivot[0]+b['dir'][0], pivot[1]+b['dir'][1])
    ebones.head = (pivot[0], pivot[1], 0)   # Blender head = pivot
    ebones.tail = (far[0], far[1], 0)
    bone_defs[b['name']] = ebones
for b in rig['bones']:
    if b.get('parent'): bone_defs[b['name']].parent = bone_defs[b['parent']]
bpy.ops.object.mode_set(mode='OBJECT')

# --- limb planes ---
def make_plane(name, img_path, pivot_px, z):
    img = bpy.data.images.load(img_path)
    iw, ih = img.size
    pw, ph = iw*SCALE, ih*SCALE
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-pw/2,-ph/2,0),(pw/2,-ph/2,0),(pw/2,ph/2,0),(-pw/2,ph/2,0)], [], [(0,1,2,3)])
    mesh.update()
    uv = mesh.uv_layers.new()
    for i, co in enumerate([(0,0),(1,0),(1,1),(0,1)]):
        uv.data[i].uv = co
    obj = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(obj)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    emis = nt.nodes.new('ShaderNodeEmission')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    nt.links.new(tex.outputs['Color'], emis.inputs['Color'])
    nt.links.new(tex.outputs['Alpha'], mix.inputs[0])
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(emis.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    try: mat.surface_render_method = 'DITHERED'
    except: mat.blend_method = 'BLEND'
    obj.data.materials.append(mat)
    return obj, iw, ih

limb_objs = {}
mouth_objs = {}
for l in rig['limbs']:
    obj, iw, ih = make_plane(l['name'], os.path.join(cdir, l['file']), l['pivot_px'], l['z'])
    bone = next(b for b in rig['bones'] if b['name'] == l['bone'])
    tail = J[bone['tail']]
    px_, py_ = l['pivot_px']
    # world position so that pivot pixel lands on bone tail
    ox = tail[0] - (px_ - iw/2)*SCALE
    oy = tail[1] + (py_ - ih/2)*SCALE
    obj.location = (ox, oy, l['z'])
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = arm
    obj.parent_type = 'BONE'
    obj.parent_bone = l['bone']
    obj.matrix_world = mw
    limb_objs[l['name']] = obj
    if 'mouth' in l: mouth_objs[l['mouth']] = obj

# --- pose helpers ---
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
pb = arm.pose.bones

def swing(bname, angle_deg, frame):
    from mathutils import Matrix
    p = pb[bname]
    M = p.bone.matrix_local
    H = p.bone.head_local          # pivot point in armature space
    R = Quaternion((0, 0, 1), math.radians(angle_deg)).to_matrix().to_4x4()
    A = Matrix.Translation(H) @ R @ Matrix.Translation(-H)   # world-Z rotation about pivot
    p.matrix_basis = M.inverted() @ A @ M
    p.keyframe_insert('rotation_quaternion', frame=frame)

for p in pb: p.rotation_mode = 'QUATERNION'

# --- walk cycle ---
WALK_START, WALK_END, CYCLE = 10, 82, 36
phases = {
 'thigh_near': (0, 26), 'thigh_far': (180, 26),
 'uarm_near': (180, 18), 'uarm_far': (0, 18),
}
def shin_angle(deg_phase):
    # knee bends most while leg swings forward
    return -8 - 34*max(0, math.sin(math.radians(deg_phase + 110)))
def arm_bend(deg_phase):
    return -14 - 10*math.sin(math.radians(deg_phase))

for f in range(WALK_START, WALK_END+1, 3):
    ph = ((f - WALK_START) / CYCLE) * 360
    for bn, (off, amp) in phases.items():
        swing(bn, amp*math.sin(math.radians(ph+off)), f)
    swing('shin_near', shin_angle(ph), f)
    swing('shin_far', shin_angle(ph+180), f)
    swing('farm_near', arm_bend(ph), f)
    swing('farm_far', arm_bend(ph+180), f)
    swing('torso', 2.5*math.sin(math.radians(2*ph)), f)
    swing('head', 1.5*math.sin(math.radians(2*ph+45)), f)

# settle to neutral after walk
END_SETTLE = WALK_END+6
for bn, (off, amp) in phases.items(): swing(bn, 0, END_SETTLE)
for bn in ('shin_near','shin_far'): swing(bn, -8, END_SETTLE)
for bn in ('farm_near','farm_far'): swing(bn, -14, END_SETTLE)
swing('torso', 0, END_SETTLE); swing('head', 0, END_SETTLE)

# --- forward motion + camera follow ---
WALK_DIST = 1.55
arm.location = (-1.6, 0, 0)
arm.keyframe_insert('location', frame=1, index=0)
arm.location.x = -1.6 + WALK_DIST
arm.keyframe_insert('location', frame=WALK_END, index=0)
# bob
for f in range(WALK_START, WALK_END+1, 6):
    ph = ((f - WALK_START) / CYCLE) * 360
    arm.location.y = 0.03*abs(math.sin(math.radians(ph)))
    arm.keyframe_insert('location', frame=f, index=1)
arm.location.y = 0; arm.keyframe_insert('location', frame=END_SETTLE, index=1)
if arm.animation_data and arm.animation_data.action:
    for fc in arm.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = 'BEZIER'

# --- talking beat: sword raise + head nods + mouth ---
TALK0 = END_SETTLE + 6
swing('uarm_near', 0, TALK0)
swing('uarm_near', -65, TALK0+14)
swing('farm_near', -14, TALK0)
swing('farm_near', -30, TALK0+14)
swing('uarm_near', -65, TALK0+50)
swing('farm_near', -30, TALK0+50)
swing('uarm_near', 0, TALK0+64)
swing('farm_near', -14, TALK0+64)
swing('head', 0, TALK0)
swing('head', 4, TALK0+10); swing('head', -2, TALK0+26)
swing('head', 3, TALK0+42); swing('head', 0, TALK0+56)

# only closed mouth visible before the talking beat
for mi, mo in mouth_objs.items():
    mo.hide_render = (mi != 0); mo.hide_viewport = (mi != 0)
    mo.keyframe_insert('hide_render', frame=1)
    mo.keyframe_insert('hide_viewport', frame=1)
random.seed(7)
f = TALK0
pattern = []
while f < TALK0+60:
    pattern.append((f, random.choice([0,1,1,2,2,1])))
    f += random.choice([3,4,5])
for fr, shape in pattern:
    for mi, mo in mouth_objs.items():
        mo.hide_render = (mi != shape)
        mo.hide_viewport = mo.hide_render
        mo.keyframe_insert('hide_render', frame=fr)
        mo.keyframe_insert('hide_viewport', frame=fr)
for mi, mo in mouth_objs.items():
    mo.hide_render = (mi != 0); mo.hide_viewport = (mi != 0)
    mo.keyframe_insert('hide_render', frame=TALK0+62)
    mo.keyframe_insert('hide_viewport', frame=TALK0+62)
for mo in mouth_objs.values():
    if mo.animation_data and mo.animation_data.action:
        for fc in mo.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'

bpy.ops.object.mode_set(mode='OBJECT')

# --- background plane ---
bg_path = os.path.join(cdir, 'bg.png')
if os.path.exists(bg_path):
    bgo, bw, bh = make_plane('bg', bg_path, [0,0], -0.4)
    bgo.scale = (1,1,1)
    bgo.location = (0, 1.0, -0.4)
    target_h = 3.2
    bgo.scale = (target_h/(bh*SCALE), target_h/(bh*SCALE), 1)

# --- camera ---
cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = 2.7
cam_obj = bpy.data.objects.new('cam', cam)
sc.collection.objects.link(cam_obj)
cam_obj.location = (-0.85, 1.0, 8)
cam_obj.rotation_euler = (0, 0, 0)
sc.camera = cam_obj
cam_obj.keyframe_insert('location', frame=1, index=0)
cam_obj.location.x = -1.6 + WALK_DIST
cam_obj.keyframe_insert('location', frame=WALK_END, index=0)

sc.render.filepath = os.path.join(frames_dir, 'f_')
print('CAM', tuple(round(v,2) for v in cam_obj.location), 'ortho', cam.ortho_scale)
print('ARM', tuple(round(v,2) for v in arm.location))
for n,o in limb_objs.items():
    w = o.matrix_world.translation
    print('LIMB', n, round(w.x,2), round(w.y,2), round(w.z,2))
print('BUILD_OK rendering', sc.frame_end, 'frames to', frames_dir)
bpy.ops.render.render(animation=True)
print('RENDER_DONE')
