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
DURATION = float(opt.get("--duration","8.5"))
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
else: sc.eevee.taa_render_samples = int(opt.get('--samples','8'))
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

# --- scene: breathing + sway + talking gesture, painted character ---
TALK0 = 20
N = sc.frame_end
def kf_scale(bname, s, frame):
    p = pb[bname]; p.scale = (1, s, 1); p.keyframe_insert('scale', frame=frame)
for p in pb: p.scale = (1,1,1)
for bn in pb.keys(): swing(bn, 0, 1)
pb['jaw'].location = (0, 0, 0); pb['jaw'].keyframe_insert('location', frame=1)
# breathing (chest stretch ~3%) and body sway
for f in range(1, N+1, 4):
    t = (f-1)/FPS
    kf_scale('torso', 1.0 + 0.03*(0.5-0.5*math.cos(2*math.pi*t/3.4)), f)
    swing('torso', 3.0*math.sin(2*math.pi*t/5.0), f)
    swing('head', -2.2*math.sin(2*math.pi*t/5.0+0.6) + 1.4*math.sin(2*math.pi*t/2.9), f)
    swing('uarm_far', 4.0*math.sin(2*math.pi*t/5.0+0.9), f)
    swing('uarm_near', -4.0*math.sin(2*math.pi*t/5.0+0.9), f)
    swing('farm_far', 3.0*math.sin(2*math.pi*t/4.2+0.3), f)
# talking: head nods on phrase rhythm, forearm gestures
mouth_seq = json.load(open(os.path.join(repo, 'data', 'mouth.json')))
L = len(mouth_seq)
for i in range(0, L, 4):
    f = TALK0 + i
    emph = sum(mouth_seq[i:i+4])/4.0
    swing('head', 4.5*emph*math.sin(i*0.31) + 1.4*math.sin(2*math.pi*(f-1)/FPS/2.9) - 2.2*math.sin(2*math.pi*(f-1)/FPS/5.0+0.6), f)
G0, G1 = TALK0+30, TALK0+L-22
swing('farm_near', 0, G0-6)
swing('farm_near', -52, G0+10); swing('uarm_near', -10, G0+10)
for f in range(G0+10, G1, 8):
    swing('farm_near', -52 + 7*math.sin((f-G0)*0.5), f)
swing('farm_near', 0, G1+16); swing('uarm_near', 0, G1+16)
H0 = TALK0+90
swing('farm_far', 0, H0-4); swing('farm_far', 38, H0+10); swing('uarm_far', 8, H0+10)
swing('farm_far', 34, H0+28); swing('farm_far', 0, H0+46); swing('uarm_far', 0, H0+46)
# jaw: continuous openness from the audio envelope (px -> units)
JAW_MAX = 9 * SCALE
for i, v in enumerate(mouth_seq):
    pb['jaw'].location = (0, v * JAW_MAX, 0)
    pb['jaw'].keyframe_insert('location', frame=TALK0+i)
pb['jaw'].location = (0, 0, 0); pb['jaw'].keyframe_insert('location', frame=TALK0+L+1)
bpy.ops.object.mode_set(mode='OBJECT')

# --- background + contact shadow ---
bg_path = os.path.join(cdir, 'bg.png')
bgo, bw, bh = make_plane('bg', bg_path, [0,0], -0.4)
bs = 3.8/(bh*SCALE)
bgo.scale = (bs, bs, 1); bgo.location = (0.0, 1.0, -0.4)
bgo.keyframe_insert('location', frame=1); bgo.keyframe_insert('scale', frame=1)
bgo.scale = (bs*1.08, bs*1.08, 1); bgo.location = (-0.07, 1.02, -0.4)
bgo.keyframe_insert('location', frame=N); bgo.keyframe_insert('scale', frame=N)
sh, sw_, shh = make_plane('shadow', os.path.join(cdir, 'shadow.png'), [0,0], -0.2)
sh.location = (0, 0.0, -0.1)

# --- camera: wide off-center start, slow push-in to the face, light handheld drift ---
cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'
cam_obj = bpy.data.objects.new('cam', cam)
sc.collection.objects.link(cam_obj); sc.camera = cam_obj
X0, Y0, S0 = 0.13, 0.98, 3.0
X1, Y1, S1 = -0.03, 1.33, 1.5
for f in range(1, N+1, 4):
    u = (f-1)/max(1, N-1)
    e = u*u*(3-2*u)
    t = (f-1)/FPS
    cam.ortho_scale = S0 + (S1-S0)*e
    cam_obj.location = (X0+(X1-X0)*e + 0.008*math.sin(t*1.7), Y0+(Y1-Y0)*e + 0.007*math.sin(t*2.3+1), 8)
    cam_obj.rotation_euler = (0, 0, math.radians(0.35*math.sin(t*1.3)))
    cam.keyframe_insert('ortho_scale', frame=f)
    cam_obj.keyframe_insert('location', frame=f); cam_obj.keyframe_insert('rotation_euler', frame=f)
sc.render.filepath = os.path.join(frames_dir, 'f_')
print('BUILD_OK rendering', sc.frame_end, 'frames to', frames_dir)
bpy.ops.render.render(animation=True)
print('RENDER_DONE')
