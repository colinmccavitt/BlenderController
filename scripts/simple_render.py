"""
Simple diagnostic render with validation
Imports, analyzes, fixes issues, and renders
"""
import bpy
import math
import os
import sys
import json
from mathutils import Vector

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def clear_scene():
    """Remove all objects from scene"""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def import_blend(filepath):
    """Append all objects from a blend file"""
    with bpy.data.libraries.load(filepath) as (data_from, data_to):
        data_to.objects = data_from.objects
    
    for obj in data_to.objects:
        if obj is not None:
            bpy.context.collection.objects.link(obj)
    
    return len(data_to.objects)


def analyze_scene():
    """Analyze scene and return metadata dict"""
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    
    # Calculate bounds
    min_co = Vector((float('inf'),) * 3)
    max_co = Vector((float('-inf'),) * 3)
    
    total_verts = 0
    total_faces = 0
    
    for obj in mesh_objects:
        total_verts += len(obj.data.vertices)
        total_faces += len(obj.data.polygons)
        
        for v in obj.bound_box:
            world_v = obj.matrix_world @ Vector(v)
            min_co.x = min(min_co.x, world_v.x)
            min_co.y = min(min_co.y, world_v.y)
            min_co.z = min(min_co.z, world_v.z)
            max_co.x = max(max_co.x, world_v.x)
            max_co.y = max(max_co.y, world_v.y)
            max_co.z = max(max_co.z, world_v.z)
    
    if min_co.x == float('inf'):
        min_co = Vector((0, 0, 0))
        max_co = Vector((0, 0, 0))
    
    center = (min_co + max_co) / 2
    size = max_co - min_co
    radius = size.length / 2
    
    # Check textures
    textures_found = 0
    textures_missing = 0
    missing_list = []
    
    for img in bpy.data.images:
        if img.source == 'GENERATED':
            continue
        filepath = bpy.path.abspath(img.filepath)
        if filepath and os.path.exists(filepath):
            textures_found += 1
        else:
            textures_missing += 1
            missing_list.append(img.name)
    
    return {
        'mesh_count': len(mesh_objects),
        'total_verts': total_verts,
        'total_faces': total_faces,
        'size': (size.x, size.y, size.z),
        'center': (center.x, center.y, center.z),
        'radius': radius,
        'textures_found': textures_found,
        'textures_missing': textures_missing,
        'missing_textures': missing_list,
        'material_count': len(bpy.data.materials),
    }


def apply_clay_materials():
    """Replace all materials with simple clay for visibility"""
    fixed = 0
    
    # Create a single clay material
    clay_mat = bpy.data.materials.new(name="ClayMaterial")
    clay_mat.use_nodes = True
    nodes = clay_mat.node_tree.nodes
    
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.7, 0.65, 0.6, 1.0)  # Warm clay
        bsdf.inputs['Roughness'].default_value = 0.6
        bsdf.inputs['Metallic'].default_value = 0.0
    
    # Apply to all mesh objects
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            obj.data.materials.clear()
            obj.data.materials.append(clay_mat)
            fixed += 1
    
    return fixed


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    
    if len(argv) < 2:
        print("Usage: blender --background --python simple_render.py -- <model.blend> <output.png>")
        sys.exit(1)
    
    model_path = argv[0]
    output_path = argv[1]
    
    print("=" * 70)
    print("VALIDATED RENDER")
    print("=" * 70)
    
    # Clear and import
    clear_scene()
    print(f"\n[1] IMPORTING: {os.path.basename(model_path)}")
    obj_count = import_blend(model_path)
    print(f"    Imported {obj_count} objects")
    
    # Analyze
    print(f"\n[2] ANALYZING MODEL")
    metadata = analyze_scene()
    
    print(f"    Meshes: {metadata['mesh_count']}")
    print(f"    Vertices: {metadata['total_verts']:,}")
    print(f"    Faces: {metadata['total_faces']:,}")
    print(f"    Size: {metadata['size'][0]:.1f} x {metadata['size'][1]:.1f} x {metadata['size'][2]:.1f}")
    print(f"    Bounding radius: {metadata['radius']:.1f}")
    print(f"    Textures found: {metadata['textures_found']}")
    print(f"    Textures MISSING: {metadata['textures_missing']}")
    
    if metadata['missing_textures']:
        print(f"    Missing: {', '.join(metadata['missing_textures'][:5])}")
        if len(metadata['missing_textures']) > 5:
            print(f"             ... and {len(metadata['missing_textures'])-5} more")
    
    # Validation
    print(f"\n[3] VALIDATION")
    errors = []
    warnings = []
    
    if metadata['mesh_count'] == 0:
        errors.append("No mesh objects found!")
    
    if metadata['textures_missing'] > 0:
        warnings.append(f"{metadata['textures_missing']} missing textures - using clay material")
    
    if metadata['radius'] > 1000:
        warnings.append(f"Very large model - adjusting lighting")
    
    if errors:
        print(f"    ERRORS: {errors}")
        print("    Cannot render - aborting")
        sys.exit(1)
    
    if warnings:
        for w in warnings:
            print(f"    WARNING: {w}")
    else:
        print("    All checks passed")
    
    # Fix materials if needed
    if metadata['textures_missing'] > 0:
        print(f"\n[4] APPLYING CLAY MATERIALS")
        fixed = apply_clay_materials()
        print(f"    Applied clay material to {fixed} objects")
    
    # Setup render
    print(f"\n[5] SETTING UP RENDER")
    scene = bpy.context.scene
    
    # Use Cycles for better quality
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64  # Fast preview
    scene.cycles.use_denoising = True
    
    # Try GPU
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'
        for device in prefs.devices:
            device.use = True
        scene.cycles.device = 'GPU'
        print("    Using GPU (CUDA)")
    except:
        print("    Using CPU")
    
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.film_transparent = False
    
    # World
    world = bpy.data.worlds.new("RenderWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    nodes.clear()
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.15, 0.15, 0.18, 1.0)  # Dark studio
    bg.inputs['Strength'].default_value = 0.5
    out = nodes.new('ShaderNodeOutputWorld')
    world.node_tree.links.new(bg.outputs['Background'], out.inputs['Surface'])
    
    # Lighting - scale with model size
    radius = metadata['radius']
    center = Vector(metadata['center'])
    
    light_scale = max(1.0, radius / 10.0)
    
    # Key light
    key_data = bpy.data.lights.new(name="Key", type='AREA')
    key_data.energy = 1000 * light_scale
    key_data.size = 5 * light_scale
    key_obj = bpy.data.objects.new(name="Key", object_data=key_data)
    bpy.context.collection.objects.link(key_obj)
    key_obj.location = (center.x + radius, center.y - radius, center.z + radius * 1.5)
    key_obj.rotation_euler = (math.radians(45), 0, math.radians(45))
    
    # Fill light
    fill_data = bpy.data.lights.new(name="Fill", type='AREA')
    fill_data.energy = 300 * light_scale
    fill_data.size = 4 * light_scale
    fill_obj = bpy.data.objects.new(name="Fill", object_data=fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = (center.x - radius, center.y - radius * 0.5, center.z + radius * 0.5)
    
    # Rim light
    rim_data = bpy.data.lights.new(name="Rim", type='AREA')
    rim_data.energy = 500 * light_scale
    rim_data.size = 3 * light_scale
    rim_obj = bpy.data.objects.new(name="Rim", object_data=rim_data)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.location = (center.x, center.y + radius, center.z + radius)
    
    print(f"    Light energy scale: {light_scale:.1f}x")
    
    # Camera
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens = 50  # Standard lens
    cam_data.clip_end = radius * 100
    cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
    bpy.context.collection.objects.link(cam_obj)
    
    distance = radius * 3.0
    cam_obj.location = (
        center.x + distance * 0.7,
        center.y - distance,
        center.z + distance * 0.4
    )
    
    direction = center - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    scene.camera = cam_obj
    print(f"    Camera distance: {distance:.1f}")
    print(f"    Camera clip end: {cam_data.clip_end:.1f}")
    
    # Render
    print(f"\n[6] RENDERING")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    scene.render.filepath = output_path
    bpy.ops.render.render(write_still=True)
    
    print(f"    Saved: {output_path}")
    
    # Save metadata
    metadata_path = output_path.replace('.png', '_metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    print(f"    Metadata: {metadata_path}")
    
    print("\n" + "=" * 70)
    print("RENDER COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
