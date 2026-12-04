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
TINT = 1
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
    if name not in ('bg',) and opt.get('--tint'):
        tv=[float(v) for v in opt['--tint'].split(',')]
        mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'
        mx.inputs[0].default_value=1.0; mx.inputs[7].default_value=(tv[0],tv[1],tv[2],1)
        nt.links.new(tex.outputs['Color'], mx.inputs[6])
        last = mx.outputs[2]
        if opt.get('--shade') and name not in ('shadow',):
            x0,x1,dk,lt,rr,rg,rb = [float(v) for v in opt['--shade'].split(',')]
            tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(tc.outputs['Window'], sep.inputs[0])
            mr = nt.nodes.new('ShaderNodeMapRange'); mr.clamp=True
            mr.inputs[1].default_value=x0; mr.inputs[2].default_value=x1; mr.inputs[3].default_value=dk; mr.inputs[4].default_value=lt
            nt.links.new(sep.outputs[0], mr.inputs[0])
            cc = nt.nodes.new('ShaderNodeCombineColor')
            for k in range(3): nt.links.new(mr.outputs[0], cc.inputs[k])
            m2 = nt.nodes.new('ShaderNodeMix'); m2.data_type='RGBA'; m2.blend_type='MULTIPLY'; m2.inputs[0].default_value=1.0
            nt.links.new(last, m2.inputs[6]); nt.links.new(cc.outputs[0], m2.inputs[7])
            # cool rim: add on the lit side, scaled by the texture colour so it stays inside the silhouette
            mr2 = nt.nodes.new('ShaderNodeMapRange'); mr2.clamp=True
            mr2.inputs[1].default_value=x1; mr2.inputs[2].default_value=x1+0.1; mr2.inputs[3].default_value=0.0; mr2.inputs[4].default_value=1.0
            nt.links.new(sep.outputs[0], mr2.inputs[0])
            rc = nt.nodes.new('ShaderNodeCombineColor')
            for k,v in enumerate((rr,rg,rb)): rc.inputs[k].default_value=v
            sc_ = nt.nodes.new('ShaderNodeVectorMath'); sc_.operation='MULTIPLY'
            # rim colour = (rr,rg,rb) * ramp
            rim = nt.nodes.new('ShaderNodeVectorMath'); rim.operation='SCALE'
            nt.links.new(rc.outputs[0], rim.inputs[0]); nt.links.new(mr2.outputs[0], rim.inputs['Scale'])
            m3 = nt.nodes.new('ShaderNodeMix'); m3.data_type='RGBA'; m3.blend_type='ADD'; m3.inputs[0].default_value=1.0
            nt.links.new(m2.outputs[2], m3.inputs[6]); nt.links.new(rim.outputs[0], m3.inputs[7])
            last = m3.outputs[2]
        nt.links.new(last, emis.inputs['Color'])
    else:
        nt.links.new(tex.outputs['Color'], emis.inputs['Color'])
    nt.links.new(tex.outputs['Alpha'], mix.inputs[0])
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(emis.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    try: mat.surface_render_method = "BLENDED"
    except: mat.blend_method = 'BLEND'
    obj.data.materials.append(mat)
    return obj, iw, ih

limb_objs = {}
mouth_objs = {}
lid_objs = {}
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
    if "lid" in l: lid_objs[l["lid"]] = obj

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
_HO = sorted((float(a.split(':')[0]), float(a.split(':')[1])) for a in opt.get('--headroll','').split(',') if a)
def HOFF(f):
    if not _HO: return 0.0
    if f <= _HO[0][0]: return _HO[0][1]
    for (f0,a0),(f1,a1) in zip(_HO,_HO[1:]):
        if f0 <= f <= f1:
            u=(f-f0)/max(1e-6,f1-f0); u=u*u*(3-2*u); return a0+(a1-a0)*u
    return _HO[-1][1]
def swing_h(a, f): swing('head', a + HOFF(f), f)


# --- scene: breathing + sway + talking gesture + blinks, painted character ---
TALK0 = int(opt.get('--talk0', '20'))
SEED = int(opt.get('--seed', '3'))
MOUTH = opt.get('--mouth', 'data/mouth.json')
BGF = opt.get('--bg', os.path.join(CHAR, 'bg.png'))
CAMP = [float(v) for v in opt.get('--cam', '0.13,0.98,3.0,-0.03,1.33,1.5').split(',')]
N = sc.frame_end
def kf_scale(bname, s, frame):
    p = pb[bname]; p.scale = (1, s, 1); p.keyframe_insert('scale', frame=frame)
for p in pb: p.scale = (1,1,1)
for bn in pb.keys(): swing(bn, 0, 1)
pb['jaw'].location = (0, 0, 0); pb['jaw'].keyframe_insert('location', frame=1)
rnd = random.Random(SEED)
ph = rnd.uniform(0, 6.0)
for f in range(1, N+1, 4):
    t = (f-1)/FPS + ph
    kf_scale('torso', 1.0 + 0.03*(0.5-0.5*math.cos(2*math.pi*t/3.4)), f)
    swing('torso', 3.0*math.sin(2*math.pi*t/5.0), f)
    swing_h(-2.2*math.sin(2*math.pi*t/5.0+0.6) + 1.4*math.sin(2*math.pi*t/2.9), f)
    swing('uarm_far', 4.0*math.sin(2*math.pi*t/5.0+0.9), f)
    swing('uarm_near', -4.0*math.sin(2*math.pi*t/5.0+0.9), f)
    swing('farm_far', 3.0*math.sin(2*math.pi*t/4.2+0.3), f)
mouth_seq = json.load(open(os.path.join(repo, MOUTH)))
L = len(mouth_seq)
for i in range(0, L, 4):
    f = TALK0 + i
    emph = sum(mouth_seq[i:i+4])/4.0
    t = (f-1)/FPS + ph
    swing_h(4.5*emph*math.sin(i*0.31) + 1.4*math.sin(2*math.pi*t/2.9) - 2.2*math.sin(2*math.pi*t/5.0+0.6), f)
# forearm gestures spread across the line (one per ~3.5 s, alternating hands)
gi = 0; g = TALK0 + 30
while g + 40 < TALK0 + L:
    nm, ua, sgn = (('farm_near', 'uarm_near', -1) if gi % 2 == 0 else ('farm_far', 'uarm_far', 1))
    amp = rnd.uniform(40, 54)
    swing(nm, 0, g-6); swing(nm, sgn*amp, g+10); swing(ua, -sgn*-8 if False else sgn*10, g+10)
    swing(nm, sgn*(amp-6), g+26); swing(nm, 0, g+42); swing(ua, 0, g+42)
    gi += 1; g += int(rnd.uniform(75, 100))
# jaw from audio envelope
JAW_MAX = 9 * SCALE
for i, v in enumerate(mouth_seq):
    pb['jaw'].location = (0, v * JAW_MAX, 0)
    pb['jaw'].keyframe_insert('location', frame=TALK0+i)
pb['jaw'].location = (0, 0, 0); pb['jaw'].keyframe_insert('location', frame=TALK0+L+1)
_kf = {}
for it in [x for x in opt.get('--kf','').split(',') if x]:
    b_, r_ = it.split('@'); f_, a_ = r_.split('='); _kf.setdefault(b_, []).append((int(f_), float(a_)))
_act = arm.animation_data.action
for b_, lst in _kf.items():
    for fc in list(_act.fcurves):
        if 'pose.bones["%s"]' % b_ in fc.data_path: _act.fcurves.remove(fc)
    for f_, a_ in sorted(lst): swing(b_, a_, f_)
bpy.ops.object.mode_set(mode='OBJECT')
# --- blinks: every 3-5 s, 3 frames (half, closed, half), occasional double; one before and one after the line ---
for o in lid_objs.values():
    o.hide_render = True; o.hide_viewport = True
    o.keyframe_insert('hide_render', frame=1); o.keyframe_insert('hide_viewport', frame=1)
def set_lid(frame, state):
    for k, o in lid_objs.items():
        show = (state == 1 and k == 1) or (state == 2 and k == 2)
        o.hide_render = not show; o.hide_viewport = o.hide_render
        o.keyframe_insert('hide_render', frame=frame); o.keyframe_insert('hide_viewport', frame=frame)
blink_f = []
tcur = rnd.uniform(0.35, 0.8)
end_f = TALK0 + L
while tcur*FPS < N - 4:
    f = int(tcur*FPS)+1
    if not (TALK0 - 4 < f < TALK0 + 3): blink_f.append(f)
    tcur += rnd.uniform(3.0, 5.0)
if not any(f < TALK0 - 3 for f in blink_f) and TALK0 > 8: blink_f.append(max(2, TALK0 - 7))
if not any(f > end_f + 2 for f in blink_f) and end_f + 12 < N - 4: blink_f.append(end_f + 10)
_sad = [int(v) for v in opt.get('--sad','').split(',') if v]
if _sad: blink_f = [f for f in blink_f if not (_sad[0]-5 < f < _sad[1]+1)]
blink_f += [int(v) for v in opt.get('--blinkx','').split(',') if v]
blink_f = sorted(set(blink_f))
seq = []
for f in blink_f:
    seq.append(f)
    if rnd.random() < 0.15 and f + 8 < N - 4: seq.append(f + 8)
for f in sorted(set(seq)):
    set_lid(f, 1); set_lid(f+1, 2); set_lid(f+2, 1); set_lid(f+3, 0)
if _sad:
    set_lid(_sad[0], 1); set_lid(_sad[1], 0)
for o in lid_objs.values():
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
print('BLINKS at frames', sorted(set(seq)))

# --- background + contact shadow ---
bgo, bw, bh = make_plane('bg', BGF, [0,0], -0.4)
bs = 3.8/(bh*SCALE)
bgo.scale = (bs, bs, 1); bgo.location = (0.0, 1.0, -0.4)
bgo.keyframe_insert('location', frame=1); bgo.keyframe_insert('scale', frame=1)
bgo.scale = (bs*1.08, bs*1.08, 1); bgo.location = (-0.07, 1.02, -0.4)
bgo.keyframe_insert('location', frame=N); bgo.keyframe_insert('scale', frame=N)
sh, sw_, shh = make_plane('shadow', opt.get('--shadowfile', os.path.join(cdir, 'shadow.png')), [0,0], -0.2)
sh.location = (0, 0.0, -0.1)

# --- camera ---
cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'
cam_obj = bpy.data.objects.new('cam', cam)
sc.collection.objects.link(cam_obj); sc.camera = cam_obj
X0, Y0, S0, X1, Y1, S1 = CAMP
for f in range(1, N+1, 4):
    u = (f-1)/max(1, N-1); e = u*u*(3-2*u); t = (f-1)/FPS
    cam.ortho_scale = S0 + (S1-S0)*e
    cam_obj.location = (X0+(X1-X0)*e + 0.008*math.sin(t*1.7+ph), Y0+(Y1-Y0)*e + 0.007*math.sin(t*2.3+1), 8)
    cam_obj.rotation_euler = (0, 0, math.radians(0.35*math.sin(t*1.3+ph)))
    cam.keyframe_insert('ortho_scale', frame=f)
    cam_obj.keyframe_insert('location', frame=f); cam_obj.keyframe_insert('rotation_euler', frame=f)
sc.render.filepath = os.path.join(frames_dir, 'f_')
print('BUILD_OK rendering', sc.frame_end, 'frames to', frames_dir)
if opt.get('--still'):
    sc.frame_set(int(opt['--still'])); sc.render.filepath = os.path.join(frames_dir, 'still_'+opt['--still']+'.png')
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print('RENDER_DONE')
