"""Cinematic ICBM shot - dramatic low angle like in a silo"""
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

# Rotate missile to stand vertically (currently lying on X axis)
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        obj.rotation_euler = (0, math.radians(90), 0)  # Rotate to stand up (90 deg to fix upside down)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Recalculate bounds after rotation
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
height = size.z

print(f"Missile height: {height:.1f} units")

# Weathered military metal material
body_mat = bpy.data.materials.new(name="WeatheredMetal")
body_mat.use_nodes = True
nodes = body_mat.node_tree.nodes
links = body_mat.node_tree.links

bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.35, 0.38, 0.32, 1)  # Weathered olive
    bsdf.inputs['Metallic'].default_value = 0.4
    bsdf.inputs['Roughness'].default_value = 0.55

# Dark nose cone
nose_mat = bpy.data.materials.new(name="NoseCone")
nose_mat.use_nodes = True
bsdf = nose_mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.08, 0.08, 0.08, 1)  # Almost black
    bsdf.inputs['Metallic'].default_value = 0.2
    bsdf.inputs['Roughness'].default_value = 0.4

# Stage separator bands
band_mat = bpy.data.materials.new(name="StageBands")
band_mat.use_nodes = True
bsdf = band_mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.5, 0.48, 0.42, 1)
    bsdf.inputs['Metallic'].default_value = 0.7
    bsdf.inputs['Roughness'].default_value = 0.35

# Apply materials
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        obj.data.materials.clear()
        if 'Metal-1' in obj.name:  # Top section
            obj.data.materials.append(nose_mat)
        elif 'Metal' in obj.name:
            obj.data.materials.append(band_mat)
        else:
            obj.data.materials.append(body_mat)

# Dark atmospheric background with slight blue
world = bpy.data.worlds.new("SiloAtmosphere")
bpy.context.scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
nodes.clear()

bg = nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value = (0.02, 0.025, 0.04, 1)  # Very dark blue
bg.inputs['Strength'].default_value = 0.3
out = nodes.new('ShaderNodeOutputWorld')
world.node_tree.links.new(bg.outputs['Background'], out.inputs['Surface'])

# Volumetrics handled by Cycles naturally

# Dramatic lighting from above (like silo opening)
# Main sunlight from above
sun = bpy.data.lights.new("SiloLight", 'SUN')
sun.energy = 3
sun.color = (1.0, 0.98, 0.95)
sun.angle = math.radians(5)  # Sharp shadows
sun_obj = bpy.data.objects.new("SiloLight", sun)
bpy.context.collection.objects.link(sun_obj)
sun_obj.location = (center.x, center.y, center.z + height * 2)
sun_obj.rotation_euler = (math.radians(15), 0, math.radians(20))

# Soft fill from the side (ambient silo light)
fill = bpy.data.lights.new("AmbientFill", 'AREA')
fill.energy = 80
fill.color = (0.7, 0.75, 0.85)  # Cool blue ambient
fill.size = height * 2
fill_obj = bpy.data.objects.new("AmbientFill", fill)
bpy.context.collection.objects.link(fill_obj)
fill_obj.location = (center.x + height * 0.3, center.y - height * 0.5, center.z + height * 0.3)

# Rim light from behind/above for edge definition
rim = bpy.data.lights.new("RimLight", 'SPOT')
rim.energy = 500
rim.color = (1.0, 0.95, 0.9)
rim.spot_size = math.radians(60)
rim.spot_blend = 0.5
rim_obj = bpy.data.objects.new("RimLight", rim)
bpy.context.collection.objects.link(rim_obj)
rim_obj.location = (center.x - height * 0.2, center.y + height * 0.3, center.z + height * 1.5)
# Point down at missile
direction = Vector((center.x, center.y, center.z + height * 0.3)) - rim_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
rim_obj.rotation_euler = rot_quat.to_euler()

# =============================================================================
# CAMERA & RENDERING SETUP
# =============================================================================

# Common render settings
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 512
scene.cycles.use_denoising = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.film_transparent = False
scene.view_settings.look = 'AgX - High Contrast'

# GPU Setup
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'CUDA'
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = 'GPU'
except:
    pass

# Define views to render
# (name, lens, location_func, target_func, focus_target_func, fstop)
nose_z = max_co.z
bottom_z = min_co.z
mid_z = (nose_z + bottom_z) / 2

views = [
    (
        "hero_nose_down", 
        20, # Even wider angle for more perspective distortion
        # Camera Loc: Very close to the nose, slightly above
        lambda: (center.x + height * 0.05, center.y + height * 0.05, nose_z + height * 0.02),
        # Look At: Down towards the middle
        lambda: Vector((center.x, center.y, bottom_z + height * 0.3)),
        # Focus: On the nose cone (VERY close)
        lambda: Vector((center.x, center.y, nose_z - height * 0.02)),
        1.8 # Slightly deeper DOF because we are so close, to keep nose sharp
    ),
    (
        "hero_base_up", 
        24, 
        # Camera Loc: Low at base
        lambda: (center.x + height * 0.08, center.y - height * 0.15, bottom_z + height * 0.05),
        # Look At: Up towards the nose
        lambda: Vector((center.x, center.y, nose_z - height * 0.1)),
        # Focus: On the base/mid section (approx)
        lambda: Vector((center.x, center.y, bottom_z + height * 0.2)),
        2.8 # Moderate DOF
    ),
    (
        "hero_silo_top", 
        35, 
        # Camera Loc: Straight down from high up
        lambda: (center.x, center.y, nose_z + height * 0.5),
        # Look At: Straight down
        lambda: Vector((center.x, center.y, bottom_z)),
        # Focus: On the nose
        lambda: Vector((center.x, center.y, nose_z)),
        4.0 # Deeper DOF
    ),
     (
        "hero_mid_dramatic", 
        50, 
        # Camera Loc: Mid height, side view
        lambda: (center.x - height * 0.3, center.y - height * 0.3, mid_z),
        # Look At: Center
        lambda: Vector((center.x, center.y, mid_z)),
        # Focus: Center
        lambda: Vector((center.x, center.y, mid_z)),
        1.8 # Shallow DOF
    ),
    (
        "hero_side_wide_dramatic",
        16, # Ultra wide angle
        # Camera Loc: Low to the ground, far to the side
        lambda: (center.x + height * 0.4, center.y + height * 0.4, bottom_z + height * 0.1),
        # Look At: Slightly up at the center of the missile
        lambda: Vector((center.x, center.y, mid_z)),
        # Focus: On the body, roughly 1/3 up
        lambda: Vector((center.x, center.y, bottom_z + height * 0.3)),
        5.6 # Deeper DOF to keep more of the massive shape in focus
    )
]

for name, lens, loc_func, target_func, focus_func, fstop in views:
    print(f"Setting up view: {name}")
    
    # Create distinct camera for this view
    cam = bpy.data.cameras.new(name)
    cam.dof.use_dof = True
    cam_obj = bpy.data.objects.new(name, cam)
    bpy.context.collection.objects.link(cam_obj)
    
    # Setup Camera
    cam.lens = lens
    cam.dof.aperture_fstop = fstop
    
    # Position
    cam_obj.location = loc_func()
    
    # Rotation (Track To)
    direction = target_func() - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    # Focus
    focus_point = focus_func()
    cam.dof.focus_distance = (focus_point - cam_obj.location).length
    
    # Set as active for render
    scene.camera = cam_obj
    
    # Render
    scene.render.filepath = rf'C:\Docs\Code\BlenderController\renders\Topol-M\{name}.png'
    bpy.ops.render.render(write_still=True)

# Save the blend file so the user can inspect it
output_blend = r'C:\Docs\Code\BlenderController\renders\Topol-M\cinematic_setup.blend'
bpy.ops.wm.save_as_mainfile(filepath=output_blend)
print(f"Saved scene to {output_blend}")
print("All cinematic shots setup complete!")
