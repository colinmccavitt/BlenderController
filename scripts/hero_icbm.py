"""Hero shot of the Topol-M ICBM - bright studio lighting"""
import bpy
import math
from mathutils import Vector

# Clear scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Import
filepath = r'C:\Docs\Code\BlenderController\temp_extract\Topol-M (SS-27 Mod 1)_blend.blend'
with bpy.data.libraries.load(filepath) as (data_from, data_to):
    data_to.objects = data_from.objects

for obj in data_to.objects:
    if obj is not None:
        bpy.context.collection.objects.link(obj)

# Apply transforms
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Calculate bounds
min_co = Vector((float('inf'),) * 3)
max_co = Vector((float('-inf'),) * 3)
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        for v in obj.data.vertices:
            world_v = obj.matrix_world @ v.co
            min_co = Vector((min(min_co.x, world_v.x), min(min_co.y, world_v.y), min(min_co.z, world_v.z)))
            max_co = Vector((max(max_co.x, world_v.x), max(max_co.y, world_v.y), max(max_co.z, world_v.z)))

center = (min_co + max_co) / 2
size = max_co - min_co
longest = max(size.x, size.y, size.z)

print(f"Model size: {size.x:.1f} x {size.y:.1f} x {size.z:.1f}")

# Military green matte material
body_mat = bpy.data.materials.new(name="MissileBody")
body_mat.use_nodes = True
bsdf = body_mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.25, 0.30, 0.22, 1)  # Olive green
    bsdf.inputs['Metallic'].default_value = 0.1
    bsdf.inputs['Roughness'].default_value = 0.6

# Metallic details
metal_mat = bpy.data.materials.new(name="MetalDetails")
metal_mat.use_nodes = True
bsdf = metal_mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.5, 0.48, 0.45, 1)  # Brushed steel
    bsdf.inputs['Metallic'].default_value = 0.8
    bsdf.inputs['Roughness'].default_value = 0.3

# Apply materials
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        obj.data.materials.clear()
        if 'Metal' in obj.name:
            obj.data.materials.append(metal_mat)
        else:
            obj.data.materials.append(body_mat)

# Simple gradient background - dark to slightly lighter
world = bpy.data.worlds.new("Studio")
bpy.context.scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
nodes.clear()

bg = nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value = (0.15, 0.15, 0.18, 1)  # Medium gray-blue
bg.inputs['Strength'].default_value = 1.0
out = nodes.new('ShaderNodeOutputWorld')
world.node_tree.links.new(bg.outputs['Background'], out.inputs['Surface'])

# Close, powerful studio lighting
light_dist = longest * 0.8  # Closer lights

# Big soft key light
key = bpy.data.lights.new("Key", 'AREA')
key.energy = 150  # Lower energy but much closer
key.color = (1.0, 0.97, 0.93)
key.size = longest * 1.5  # Very large soft light
key_obj = bpy.data.objects.new("Key", key)
bpy.context.collection.objects.link(key_obj)
key_obj.location = (center.x + light_dist, center.y - light_dist * 0.8, center.z + light_dist * 0.5)

# Fill from below-left
fill = bpy.data.lights.new("Fill", 'AREA')
fill.energy = 50
fill.color = (0.9, 0.92, 1.0)
fill.size = longest
fill_obj = bpy.data.objects.new("Fill", fill)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = (center.x - light_dist * 0.7, center.y - light_dist * 0.5, center.z - light_dist * 0.2)

# Strong rim for edge definition
rim = bpy.data.lights.new("Rim", 'AREA')
rim.energy = 200
rim.color = (1.0, 1.0, 1.0)
rim.size = longest * 0.5
rim_obj = bpy.data.objects.new("Rim", rim)
bpy.context.collection.objects.link(rim_obj)
rim_obj.location = (center.x, center.y + light_dist, center.z + light_dist * 0.3)

# Camera - dramatic diagonal composition
cam = bpy.data.cameras.new('HeroCam')
cam.lens = 55
cam.clip_start = 0.01
cam.clip_end = longest * 50
cam_obj = bpy.data.objects.new('HeroCam', cam)
bpy.context.collection.objects.link(cam_obj)

distance = longest * 1.3
angle_h = math.radians(25)

cam_obj.location = (
    center.x + distance * math.sin(angle_h),
    center.y - distance * math.cos(angle_h),
    center.z + distance * 0.15
)

direction = center - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

bpy.context.scene.camera = cam_obj

# Render settings
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 256
scene.cycles.use_denoising = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.film_transparent = False

# GPU
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = 'GPU'
except:
    pass

print("Rendering...")
scene.render.filepath = r'C:\Docs\Code\BlenderController\renders\Topol-M\hero.png'
bpy.ops.render.render(write_still=True)
print("Done!")
