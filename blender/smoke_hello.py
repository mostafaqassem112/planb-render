# Headless smoke test: proves Blender runs and renders on CPU with no GPU/display.
# Renders one Cycles frame of a cube + text and writes out/hello.png next to the repo root.
import bpy, os
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 16
sc.render.resolution_x = 640
sc.render.resolution_y = 360
sc.render.fps = 24
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
cube = bpy.context.object
mat = bpy.data.materials.new('orange'); mat.diffuse_color = (1.0, 0.35, 0.1, 1.0)
cube.data.materials.append(mat)
bpy.ops.object.light_add(type='AREA', location=(4, -4, 5))
bpy.context.object.data.energy = 800
bpy.ops.object.camera_add(location=(6, -6, 4), rotation=(1.1, 0, 0.7854))
sc.camera = bpy.context.object
out = os.path.join(os.getcwd(), 'out')
os.makedirs(out, exist_ok=True)
sc.render.filepath = os.path.join(out, 'hello.png')
bpy.ops.render.render(write_still=True)
print('SMOKE_RENDER_OK', sc.render.filepath)
