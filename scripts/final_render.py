"""Final render of ICBM with proper materials and lighting"""
import bpy
import math
from mathutils import Vector

# Clear and import
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

filepath = r'C:\Docs\Code\BlenderController\temp_extract\Topol-M (SS-27 Mod 1)_blend.blend'
with bpy.data.libraries.load(filepath) as (data_from, data_to):
    data_to.objects = data_from.objects

for obj in data_to.objects:
    if obj is not None:
        bpy.context.collection.objects.link(obj)

print("Imported model")

# Apply all transforms 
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

# Nice metallic material for missile body
metal_mat = bpy.data.materials.new(name="MissileMetal")
metal_mat.use_nodes = True
nodes = metal_mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.75, 0.72, 0.68, 1)  # Light gray
    bsdf.inputs['Metallic'].default_value = 0.3
    bsdf.inputs['Roughness'].default_value = 0.4

for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        obj.data.materials.clear()
        obj.data.materials.append(metal_mat)

# Studio background
world = bpy.data.worlds.new("Studio")
bpy.context.scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
nodes.clear()
bg = nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value = (0.08, 0.08, 0.1, 1)
bg.inputs['Strength'].default_value = 0.5
out = nodes.new('ShaderNodeOutputWorld')
world.node_tree.links.new(bg.outputs['Background'], out.inputs['Surface'])

# Three-point lighting
radius = longest / 2
light_dist = longest * 2

# Key light
key = bpy.data.lights.new("Key", 'AREA')
key.energy = 500
key.size = longest * 0.5
key_obj = bpy.data.objects.new("Key", key)
bpy.context.collection.objects.link(key_obj)
key_obj.location = (center.x + light_dist * 0.7, center.y - light_dist, center.z + light_dist * 0.5)
key_obj.rotation_euler = (math.radians(45), 0, math.radians(30))

# Fill light
fill = bpy.data.lights.new("Fill", 'AREA')
fill.energy = 150
fill.size = longest * 0.4
fill_obj = bpy.data.objects.new("Fill", fill)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = (center.x - light_dist * 0.5, center.y - light_dist * 0.5, center.z + light_dist * 0.3)

# Rim light  
rim = bpy.data.lights.new("Rim", 'AREA')
rim.energy = 300
rim.size = longest * 0.3
rim_obj = bpy.data.objects.new("Rim", rim)
bpy.context.collection.objects.link(rim_obj)
rim_obj.location = (center.x, center.y + light_dist, center.z + light_dist * 0.3)

# Camera
cam = bpy.data.cameras.new('Cam')
cam.lens = 50
cam.clip_start = 0.1
cam.clip_end = longest * 20
cam_obj = bpy.data.objects.new('Cam', cam)
bpy.context.collection.objects.link(cam_obj)

distance = longest * 1.8
angle = math.radians(25)

cam_obj.location = (
    center.x + distance * math.sin(angle),
    center.y - distance * math.cos(angle),
    center.z + distance * 0.25
)

direction = center - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

bpy.context.scene.camera = cam_obj

# Render settings
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 128
scene.cycles.use_denoising = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.film_transparent = False

# Try GPU
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = 'GPU'
except:
    pass

print("Rendering...")
scene.render.filepath = r'C:\Docs\Code\BlenderController\renders\Topol-M\final_hero.png'
bpy.ops.render.render(write_still=True)
print("Done!")

