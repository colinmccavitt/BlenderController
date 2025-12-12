"""
Product Brochure Renderer
Creates professional multi-angle renders of a 3D model

Usage:
    blender --background --python product_renders.py -- <model_path> <output_dir>
    
Or run via the batch file:
    render_product.bat "path\to\model.blend" "output_folder"
"""

import bpy
import math
import os
import sys
from mathutils import Vector, Euler

# =============================================================================
# CONFIGURATION
# =============================================================================

# Render settings
RENDER_ENGINE = 'CYCLES'  # 'CYCLES' or 'BLENDER_EEVEE_NEXT'
RENDER_SAMPLES = 128      # Higher = better quality, slower
RENDER_WIDTH = 1920
RENDER_HEIGHT = 1080
USE_DENOISING = True

# Camera angles to render (name, elevation_deg, azimuth_deg, distance_multiplier)
CAMERA_ANGLES = [
    # Hero shots
    ("hero_front_34", 15, 45, 1.0),
    ("hero_rear_34", 15, 225, 1.0),
    
    # Side views
    ("side_left", 5, 90, 1.0),
    ("side_right", 5, 270, 1.0),
    
    # Front/Back
    ("front", 5, 0, 1.0),
    ("rear", 5, 180, 1.0),
    
    # Top view
    ("top", 85, 0, 1.2),
    
    # Dramatic angles
    ("dramatic_low", -10, 30, 0.8),
    ("dramatic_high", 45, 60, 1.1),
    
    # Detail shots (closer)
    ("detail_cockpit", 10, 15, 0.5),
    ("detail_tail", 10, 150, 0.6),
]

# Background options
BACKGROUND_COLOR = (0.05, 0.05, 0.07, 1.0)  # Dark studio
BACKGROUND_HDRI = None  # Set to HDRI path for environment lighting

# Studio lighting setup
STUDIO_LIGHTS = [
    # (name, type, energy, location, rotation, size, color)
    ("Key Light", "AREA", 1000, (5, -5, 8), (45, 0, 45), 5, (1.0, 0.98, 0.95)),
    ("Fill Light", "AREA", 300, (-6, -3, 4), (60, 0, -30), 4, (0.9, 0.95, 1.0)),
    ("Rim Light", "AREA", 500, (-2, 6, 6), (45, 0, 150), 3, (1.0, 1.0, 1.0)),
    ("Ground Bounce", "AREA", 150, (0, 0, -2), (-90, 0, 0), 10, (1.0, 1.0, 1.0)),
]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def clear_scene():
    """Remove all objects from scene"""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    
    # Clear orphan data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)


def fix_missing_textures():
    """Replace missing textures with solid colors to avoid render errors"""
    fixed_count = 0
    
    for img in bpy.data.images:
        # Skip generated images
        if img.source == 'GENERATED':
            continue
        
        # Check if file exists
        filepath = bpy.path.abspath(img.filepath)
        if filepath and not os.path.exists(filepath):
            print(f"  Missing texture: {img.name}")
            
            # Create a replacement solid color image
            if 'diffuse' in img.name.lower() or 'color' in img.name.lower():
                color = (0.3, 0.3, 0.3, 1.0)  # Gray for diffuse
            elif 'normal' in img.name.lower() or 'bump' in img.name.lower():
                color = (0.5, 0.5, 1.0, 1.0)  # Flat normal
            elif 'rough' in img.name.lower():
                color = (0.5, 0.5, 0.5, 1.0)  # Medium roughness
            elif 'metal' in img.name.lower():
                color = (0.0, 0.0, 0.0, 1.0)  # Non-metallic
            elif 'reflect' in img.name.lower() or 'spec' in img.name.lower():
                color = (0.2, 0.2, 0.2, 1.0)  # Low spec
            else:
                color = (0.5, 0.5, 0.5, 1.0)  # Default gray
            
            # Generate replacement
            img.source = 'GENERATED'
            img.generated_width = 64
            img.generated_height = 64
            img.generated_color = color
            img.generated_type = 'BLANK'
            fixed_count += 1
    
    if fixed_count > 0:
        print(f"  Fixed {fixed_count} missing textures with fallback colors")
    
    return fixed_count


def apply_fallback_materials():
    """Apply clean PBR materials to objects with broken textures"""
    # Military vehicle colors
    COLORS = {
        'body': (0.15, 0.18, 0.12, 1.0),      # Olive drab
        'glass': (0.1, 0.15, 0.2, 0.5),        # Tinted glass
        'metal': (0.25, 0.25, 0.25, 1.0),      # Dark metal
        'interior': (0.1, 0.1, 0.1, 1.0),      # Dark interior
        'propeller': (0.05, 0.05, 0.05, 1.0),  # Black blades
        'default': (0.2, 0.22, 0.18, 1.0),     # General military
    }
    
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        
        # Check if material has missing textures
        has_missing = False
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image:
                if node.image.source == 'GENERATED':
                    has_missing = True
                    break
        
        if has_missing:
            # Determine color based on material name
            name_lower = mat.name.lower()
            if 'glass' in name_lower:
                color = COLORS['glass']
                roughness = 0.1
                metallic = 0.0
            elif 'body' in name_lower or 'fuselage' in name_lower:
                color = COLORS['body']
                roughness = 0.6
                metallic = 0.1
            elif 'propeller' in name_lower or 'blade' in name_lower or 'rotor' in name_lower:
                color = COLORS['propeller']
                roughness = 0.3
                metallic = 0.0
            elif 'metal' in name_lower or 'steel' in name_lower:
                color = COLORS['metal']
                roughness = 0.4
                metallic = 0.8
            elif 'interior' in name_lower or 'seat' in name_lower or 'cloth' in name_lower:
                color = COLORS['interior']
                roughness = 0.8
                metallic = 0.0
            else:
                color = COLORS['default']
                roughness = 0.5
                metallic = 0.1
            
            # Find Principled BSDF and update
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    node.inputs['Base Color'].default_value = color
                    node.inputs['Roughness'].default_value = roughness
                    node.inputs['Metallic'].default_value = metallic
                    break


def import_model(filepath):
    """Import a 3D model based on extension"""
    ext = os.path.splitext(filepath)[1].lower()
    
    if ext == '.blend':
        # Append all objects from the blend file
        with bpy.data.libraries.load(filepath) as (data_from, data_to):
            data_to.objects = data_from.objects
        
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.collection.objects.link(obj)
    
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=filepath)
    
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=filepath)
    
    elif ext in ['.gltf', '.glb']:
        bpy.ops.import_scene.gltf(filepath=filepath)
    
    elif ext == '.stl':
        bpy.ops.wm.stl_import(filepath=filepath)
    
    elif ext == '.dae':
        bpy.ops.wm.collada_import(filepath=filepath)
    
    else:
        raise ValueError(f"Unsupported format: {ext}")


def get_scene_bounds():
    """Calculate bounding box of all mesh objects"""
    min_co = Vector((float('inf'),) * 3)
    max_co = Vector((float('-inf'),) * 3)
    
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            for v in obj.bound_box:
                world_v = obj.matrix_world @ Vector(v)
                min_co.x = min(min_co.x, world_v.x)
                min_co.y = min(min_co.y, world_v.y)
                min_co.z = min(min_co.z, world_v.z)
                max_co.x = max(max_co.x, world_v.x)
                max_co.y = max(max_co.y, world_v.y)
                max_co.z = max(max_co.z, world_v.z)
    
    center = (min_co + max_co) / 2
    size = max_co - min_co
    radius = size.length / 2
    
    return center, size, radius


def setup_render_settings():
    """Configure render engine and settings"""
    scene = bpy.context.scene
    
    # Render engine
    if RENDER_ENGINE == 'CYCLES':
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = RENDER_SAMPLES
        scene.cycles.use_denoising = USE_DENOISING
        
        # Use GPU if available
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'  # or 'OPTIX', 'HIP', 'ONEAPI'
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = 'GPU'
    else:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
        scene.eevee.taa_render_samples = RENDER_SAMPLES
    
    # Resolution
    scene.render.resolution_x = RENDER_WIDTH
    scene.render.resolution_y = RENDER_HEIGHT
    scene.render.resolution_percentage = 100
    
    # Output format
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = False  # Use solid background for visibility


def setup_world():
    """Setup world/background"""
    world = bpy.context.scene.world
    if not world:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    
    # Ensure node tree exists (works in both Blender 5.0 and future versions)
    if not world.node_tree:
        world.use_nodes = True  # This creates the node tree
    
    nodes = world.node_tree.nodes
    nodes.clear()
    
    # Background node
    bg_node = nodes.new('ShaderNodeBackground')
    bg_node.inputs['Color'].default_value = BACKGROUND_COLOR
    bg_node.inputs['Strength'].default_value = 0.5
    
    # Output node
    output = nodes.new('ShaderNodeOutputWorld')
    
    world.node_tree.links.new(bg_node.outputs['Background'], output.inputs['Surface'])


def create_studio_lights(center, radius):
    """Create professional studio lighting"""
    for name, light_type, energy, loc, rot, size, color in STUDIO_LIGHTS:
        # Create light
        light_data = bpy.data.lights.new(name=name, type=light_type)
        light_data.energy = energy * (radius / 5) ** 2  # Scale with model size
        light_data.color = color[:3]
        
        if light_type == 'AREA':
            light_data.size = size * (radius / 5)
        
        # Create object
        light_obj = bpy.data.objects.new(name=name, object_data=light_data)
        bpy.context.collection.objects.link(light_obj)
        
        # Position relative to model center
        scale = radius / 5
        light_obj.location = (
            center.x + loc[0] * scale,
            center.y + loc[1] * scale,
            center.z + loc[2] * scale
        )
        light_obj.rotation_euler = Euler((math.radians(rot[0]), math.radians(rot[1]), math.radians(rot[2])))


def create_ground_plane(center, radius):
    """Create a subtle ground plane/shadow catcher"""
    bpy.ops.mesh.primitive_plane_add(size=radius * 10, location=(center.x, center.y, center.z - radius * 0.1))
    plane = bpy.context.active_object
    plane.name = "Ground"
    
    # Create shadow catcher material
    mat = bpy.data.materials.new(name="GroundMaterial")
    
    # Ensure node tree exists
    if not mat.node_tree:
        mat.use_nodes = True
    
    nodes = mat.node_tree.nodes
    
    # Simple dark material
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.8
        bsdf.inputs['Metallic'].default_value = 0.0
    
    plane.data.materials.append(mat)
    
    # Make it a shadow catcher (Cycles only)
    if RENDER_ENGINE == 'CYCLES':
        plane.is_shadow_catcher = True


def create_camera_at_angle(name, center, radius, elevation_deg, azimuth_deg, distance_mult):
    """Create a camera at specified spherical coordinates"""
    # Convert to radians
    elevation = math.radians(elevation_deg)
    azimuth = math.radians(azimuth_deg)
    
    # Calculate distance (based on FOV and model size)
    distance = radius * 3.0 * distance_mult
    
    # Spherical to Cartesian
    x = center.x + distance * math.cos(elevation) * math.sin(azimuth)
    y = center.y - distance * math.cos(elevation) * math.cos(azimuth)
    z = center.z + distance * math.sin(elevation)
    
    # Create camera
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = 85  # Portrait lens for product shots
    cam_data.clip_end = distance * 10
    
    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    cam_obj.location = (x, y, z)
    
    # Point at center
    direction = center - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    return cam_obj


def render_camera(camera, output_path):
    """Set active camera and render"""
    bpy.context.scene.camera = camera
    bpy.context.scene.render.filepath = output_path
    bpy.ops.render.render(write_still=True)
    print(f"  Rendered: {output_path}")


# =============================================================================
# MAIN
# =============================================================================

def main():
    # Parse arguments
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    
    if len(argv) < 2:
        print("Usage: blender --background --python product_renders.py -- <model_path> <output_dir>")
        print("Example: blender --background --python product_renders.py -- model.fbx ./renders")
        sys.exit(1)
    
    model_path = argv[0]
    output_dir = argv[1]
    
    # Validate inputs
    if not os.path.exists(model_path):
        print(f"Error: Model not found: {model_path}")
        sys.exit(1)
    
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 60)
    print("PRODUCT BROCHURE RENDERER")
    print("=" * 60)
    print(f"Model: {model_path}")
    print(f"Output: {output_dir}")
    print(f"Angles: {len(CAMERA_ANGLES)}")
    print()
    
    # Setup scene
    print("Setting up scene...")
    clear_scene()
    
    print("Importing model...")
    import_model(model_path)
    
    # Fix missing textures
    print("Checking textures...")
    fix_missing_textures()
    apply_fallback_materials()
    
    # Get model bounds
    center, size, radius = get_scene_bounds()
    print(f"Model size: {size.x:.2f} x {size.y:.2f} x {size.z:.2f}")
    print(f"Model center: ({center.x:.2f}, {center.y:.2f}, {center.z:.2f})")
    
    # Setup rendering
    print("Configuring render settings...")
    setup_render_settings()
    setup_world()
    
    print("Creating studio lighting...")
    create_studio_lights(center, radius)
    create_ground_plane(center, radius)
    
    # Create cameras and render
    print()
    print("Rendering views...")
    print("-" * 60)
    
    for i, (name, elev, azim, dist) in enumerate(CAMERA_ANGLES):
        print(f"[{i+1}/{len(CAMERA_ANGLES)}] {name}")
        
        camera = create_camera_at_angle(name, center, radius, elev, azim, dist)
        output_path = os.path.join(output_dir, f"{name}.png")
        render_camera(camera, output_path)
    
    print()
    print("=" * 60)
    print("RENDERING COMPLETE")
    print("=" * 60)
    print(f"Output directory: {output_dir}")
    print(f"Total renders: {len(CAMERA_ANGLES)}")


if __name__ == "__main__":
    main()

