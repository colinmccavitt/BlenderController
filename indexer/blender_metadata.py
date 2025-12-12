"""
Blender Metadata Extractor - Comprehensive Version

Extracts ALL available metadata from 3D files using Blender:
- Geometry (vertices, edges, faces, normals)
- Dimensions and bounding box
- Object hierarchy and transforms (position, rotation, scale)
- Materials and textures
- Armatures, bones, and rigging
- Animations and keyframes
- Modifiers
- UV maps
- Vertex groups
- Shape keys
- Custom properties
"""
import subprocess
import json
import tempfile
import os
from pathlib import Path
from typing import Optional

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BLENDER_PATH


# Comprehensive Blender Python script to extract ALL metadata
BLENDER_EXTRACT_SCRIPT = '''
import bpy
import json
import sys
import math
from mathutils import Vector, Euler, Quaternion

def euler_to_degrees(euler):
    """Convert euler radians to degrees"""
    return [math.degrees(euler.x), math.degrees(euler.y), math.degrees(euler.z)]

def vector_to_list(vec):
    """Convert vector to list"""
    return [round(v, 6) for v in vec]

def matrix_to_list(mat):
    """Convert matrix to nested list"""
    return [[round(v, 6) for v in row] for row in mat]

def get_material_info(material):
    """Extract detailed material information"""
    if not material:
        return None
    
    mat_info = {
        "name": material.name,
        "use_nodes": material.use_nodes,
        "blend_method": material.blend_method if hasattr(material, 'blend_method') else None,
        "shadow_method": material.shadow_method if hasattr(material, 'shadow_method') else None,
        "use_backface_culling": material.use_backface_culling,
        "textures": [],
        "colors": {}
    }
    
    # Extract node-based material info
    if material.use_nodes and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image:
                tex_info = {
                    "name": node.image.name,
                    "filepath": node.image.filepath,
                    "size": [node.image.size[0], node.image.size[1]] if node.image.size else None,
                    "colorspace": node.image.colorspace_settings.name if node.image.colorspace_settings else None
                }
                mat_info["textures"].append(tex_info)
            
            elif node.type == 'BSDF_PRINCIPLED':
                # Extract PBR values
                for input in node.inputs:
                    if input.type == 'RGBA' and hasattr(input, 'default_value'):
                        mat_info["colors"][input.name] = list(input.default_value)
                    elif input.type == 'VALUE' and hasattr(input, 'default_value'):
                        mat_info["colors"][input.name] = input.default_value
    
    return mat_info

def get_mesh_info(mesh):
    """Extract detailed mesh information"""
    mesh_info = {
        "name": mesh.name,
        "vertices": len(mesh.vertices),
        "edges": len(mesh.edges),
        "polygons": len(mesh.polygons),
        "loops": len(mesh.loops),
        "has_custom_normals": mesh.has_custom_normals,
        "uv_layers": [uv.name for uv in mesh.uv_layers],
        "vertex_colors": [vc.name for vc in mesh.color_attributes] if hasattr(mesh, 'color_attributes') else [],
        "shape_keys": [],
        "vertex_groups": []
    }
    
    # Shape keys (morph targets)
    if mesh.shape_keys:
        for key in mesh.shape_keys.key_blocks:
            mesh_info["shape_keys"].append({
                "name": key.name,
                "value": key.value,
                "min": key.slider_min,
                "max": key.slider_max
            })
    
    return mesh_info

def get_armature_info(armature):
    """Extract detailed armature/skeleton information"""
    arm_info = {
        "name": armature.name,
        "bones": []
    }
    
    for bone in armature.bones:
        bone_info = {
            "name": bone.name,
            "parent": bone.parent.name if bone.parent else None,
            "head": vector_to_list(bone.head_local),
            "tail": vector_to_list(bone.tail_local),
            "length": round(bone.length, 6),
            "connected": bone.use_connect,
            "children": [child.name for child in bone.children]
        }
        arm_info["bones"].append(bone_info)
    
    return arm_info

def get_animation_info(action):
    """Extract animation/action information"""
    action_info = {
        "name": action.name,
        "frame_start": int(action.frame_range[0]),
        "frame_end": int(action.frame_range[1]),
        "frame_count": int(action.frame_range[1] - action.frame_range[0]),
        "fcurves": []
    }
    
    for fcurve in action.fcurves:
        curve_info = {
            "data_path": fcurve.data_path,
            "array_index": fcurve.array_index,
            "keyframe_count": len(fcurve.keyframe_points),
            "extrapolation": fcurve.extrapolation
        }
        action_info["fcurves"].append(curve_info)
    
    return action_info

def get_modifier_info(modifier):
    """Extract modifier information"""
    mod_info = {
        "name": modifier.name,
        "type": modifier.type,
        "show_viewport": modifier.show_viewport,
        "show_render": modifier.show_render
    }
    
    # Type-specific properties
    if modifier.type == 'SUBSURF':
        mod_info["levels"] = modifier.levels
        mod_info["render_levels"] = modifier.render_levels
    elif modifier.type == 'MIRROR':
        mod_info["use_axis"] = [modifier.use_axis[0], modifier.use_axis[1], modifier.use_axis[2]]
    elif modifier.type == 'ARMATURE':
        mod_info["armature"] = modifier.object.name if modifier.object else None
    elif modifier.type == 'ARRAY':
        mod_info["count"] = modifier.count
    
    return mod_info

def get_object_info(obj):
    """Extract comprehensive object information"""
    obj_info = {
        "name": obj.name,
        "type": obj.type,
        "visible": obj.visible_get(),
        
        # Transforms
        "location": vector_to_list(obj.location),
        "rotation_euler": euler_to_degrees(obj.rotation_euler),
        "rotation_mode": obj.rotation_mode,
        "scale": vector_to_list(obj.scale),
        "dimensions": vector_to_list(obj.dimensions),
        
        # World space transforms
        "matrix_world": matrix_to_list(obj.matrix_world),
        
        # Hierarchy
        "parent": obj.parent.name if obj.parent else None,
        "children": [child.name for child in obj.children],
        
        # Custom properties
        "custom_properties": {}
    }
    
    # Extract custom properties
    for key in obj.keys():
        if key not in ['_RNA_UI', 'cycles']:
            try:
                val = obj[key]
                if isinstance(val, (int, float, str, bool)):
                    obj_info["custom_properties"][key] = val
                elif hasattr(val, 'to_list'):
                    obj_info["custom_properties"][key] = val.to_list()
            except:
                pass
    
    # Type-specific data
    if obj.type == 'MESH' and obj.data:
        obj_info["mesh"] = get_mesh_info(obj.data)
        obj_info["materials"] = []
        for slot in obj.material_slots:
            if slot.material:
                obj_info["materials"].append(get_material_info(slot.material))
        
        # Vertex groups
        obj_info["vertex_groups"] = [vg.name for vg in obj.vertex_groups]
        
        # Modifiers
        obj_info["modifiers"] = [get_modifier_info(mod) for mod in obj.modifiers]
    
    elif obj.type == 'ARMATURE' and obj.data:
        obj_info["armature"] = get_armature_info(obj.data)
    
    elif obj.type == 'CAMERA' and obj.data:
        cam = obj.data
        obj_info["camera"] = {
            "type": cam.type,
            "lens": cam.lens if cam.type == 'PERSP' else None,
            "ortho_scale": cam.ortho_scale if cam.type == 'ORTHO' else None,
            "clip_start": cam.clip_start,
            "clip_end": cam.clip_end,
            "sensor_width": cam.sensor_width,
            "sensor_height": cam.sensor_height
        }
    
    elif obj.type == 'LIGHT' and obj.data:
        light = obj.data
        obj_info["light"] = {
            "type": light.type,
            "color": list(light.color),
            "energy": light.energy,
            "shadow_soft_size": light.shadow_soft_size if hasattr(light, 'shadow_soft_size') else None
        }
    
    elif obj.type == 'EMPTY':
        obj_info["empty_display_type"] = obj.empty_display_type
        obj_info["empty_display_size"] = obj.empty_display_size
    
    return obj_info

def get_scene_metadata():
    """Extract comprehensive metadata from the current Blender scene"""
    
    metadata = {
        "success": True,
        "blender_version": ".".join(str(v) for v in bpy.app.version),
        
        # Scene info
        "scene": {
            "name": bpy.context.scene.name,
            "frame_start": bpy.context.scene.frame_start,
            "frame_end": bpy.context.scene.frame_end,
            "frame_current": bpy.context.scene.frame_current,
            "fps": bpy.context.scene.render.fps,
            "unit_system": bpy.context.scene.unit_settings.system,
            "unit_scale": bpy.context.scene.unit_settings.scale_length
        },
        
        # Objects
        "objects": [],
        "object_count": len(bpy.data.objects),
        
        # Summary stats
        "summary": {
            "total_vertices": 0,
            "total_edges": 0,
            "total_faces": 0,
            "mesh_count": 0,
            "armature_count": 0,
            "camera_count": 0,
            "light_count": 0,
            "empty_count": 0,
            "other_count": 0
        },
        
        # Bounding box for entire scene
        "bounding_box": {
            "min": [float('inf'), float('inf'), float('inf')],
            "max": [float('-inf'), float('-inf'), float('-inf')],
            "center": [0, 0, 0],
            "dimensions": [0, 0, 0]
        },
        
        # Collections
        "collections": [],
        
        # All materials in scene
        "materials": [],
        
        # All textures/images
        "textures": [],
        
        # All animations
        "animations": [],
        
        # World settings
        "world": None
    }
    
    # Process all objects
    has_geometry = False
    for obj in bpy.data.objects:
        obj_info = get_object_info(obj)
        metadata["objects"].append(obj_info)
        
        # Update summary
        if obj.type == 'MESH':
            metadata["summary"]["mesh_count"] += 1
            if obj.data:
                metadata["summary"]["total_vertices"] += len(obj.data.vertices)
                metadata["summary"]["total_edges"] += len(obj.data.edges)
                metadata["summary"]["total_faces"] += len(obj.data.polygons)
                
                # Update bounding box
                if obj.data.vertices:
                    has_geometry = True
                    for v in obj.data.vertices:
                        world_co = obj.matrix_world @ v.co
                        for i in range(3):
                            metadata["bounding_box"]["min"][i] = min(metadata["bounding_box"]["min"][i], world_co[i])
                            metadata["bounding_box"]["max"][i] = max(metadata["bounding_box"]["max"][i], world_co[i])
        
        elif obj.type == 'ARMATURE':
            metadata["summary"]["armature_count"] += 1
        elif obj.type == 'CAMERA':
            metadata["summary"]["camera_count"] += 1
        elif obj.type == 'LIGHT':
            metadata["summary"]["light_count"] += 1
        elif obj.type == 'EMPTY':
            metadata["summary"]["empty_count"] += 1
        else:
            metadata["summary"]["other_count"] += 1
    
    # Calculate bounding box center and dimensions
    if has_geometry:
        bb = metadata["bounding_box"]
        bb["center"] = [
            round((bb["min"][0] + bb["max"][0]) / 2, 6),
            round((bb["min"][1] + bb["max"][1]) / 2, 6),
            round((bb["min"][2] + bb["max"][2]) / 2, 6)
        ]
        bb["dimensions"] = [
            round(bb["max"][0] - bb["min"][0], 6),
            round(bb["max"][1] - bb["min"][1], 6),
            round(bb["max"][2] - bb["min"][2], 6)
        ]
        bb["min"] = [round(v, 6) for v in bb["min"]]
        bb["max"] = [round(v, 6) for v in bb["max"]]
    else:
        metadata["bounding_box"] = None
    
    # Get all collections
    for coll in bpy.data.collections:
        metadata["collections"].append({
            "name": coll.name,
            "objects": [obj.name for obj in coll.objects]
        })
    
    # Get all materials
    all_materials = set()
    for mat in bpy.data.materials:
        mat_info = get_material_info(mat)
        if mat_info:
            metadata["materials"].append(mat_info)
            all_materials.add(mat.name)
    
    # Get all textures/images
    for img in bpy.data.images:
        if img.name != 'Render Result' and img.name != 'Viewer Node':
            metadata["textures"].append({
                "name": img.name,
                "filepath": img.filepath,
                "size": [img.size[0], img.size[1]] if img.size[0] > 0 else None,
                "colorspace": img.colorspace_settings.name,
                "is_dirty": img.is_dirty,
                "packed": img.packed_file is not None
            })
    
    # Get all animations/actions
    for action in bpy.data.actions:
        metadata["animations"].append(get_animation_info(action))
    
    # World settings
    if bpy.context.scene.world:
        world = bpy.context.scene.world
        metadata["world"] = {
            "name": world.name,
            "use_nodes": world.use_nodes
        }
        if world.use_nodes and world.node_tree:
            for node in world.node_tree.nodes:
                if node.type == 'BACKGROUND':
                    if hasattr(node.inputs['Color'], 'default_value'):
                        metadata["world"]["background_color"] = list(node.inputs['Color'].default_value)
                    if hasattr(node.inputs['Strength'], 'default_value'):
                        metadata["world"]["background_strength"] = node.inputs['Strength'].default_value
    
    return metadata


def main():
    output_file = sys.argv[-1]  # Last argument is output file
    
    try:
        metadata = get_scene_metadata()
    except Exception as e:
        import traceback
        metadata = {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, default=str)


if __name__ == "__main__":
    main()
'''


def extract_metadata_blender(filepath: str, timeout: int = 120) -> Optional[dict]:
    """
    Extract comprehensive metadata from a 3D file using Blender.
    
    Args:
        filepath: Path to the 3D file (.blend, .fbx, .obj, .gltf, etc.)
        timeout: Maximum seconds to wait for Blender
        
    Returns:
        Dict with metadata, or None if extraction failed
    """
    if not os.path.exists(BLENDER_PATH):
        print(f"Blender not found at: {BLENDER_PATH}")
        return None
    
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return None
    
    ext = Path(filepath).suffix.lower()
    
    # Create temp files for script and output
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as script_file:
        script_file.write(BLENDER_EXTRACT_SCRIPT)
        script_path = script_file.name
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as output_file:
        output_path = output_file.name
    
    import_script_path = None
    
    try:
        # Build Blender command
        if ext == '.blend':
            # Open .blend file directly
            cmd = [
                BLENDER_PATH,
                filepath,
                '--background',
                '--python', script_path,
                '--', output_path
            ]
        else:
            # Import the file into a fresh scene
            import_script = _get_import_script(filepath, ext, output_path)
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as import_file:
                import_file.write(import_script)
                import_script_path = import_file.name
            
            cmd = [
                BLENDER_PATH,
                '--background',
                '--python', import_script_path
            ]
        
        # Run Blender
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        # Read output
        if os.path.exists(output_path):
            with open(output_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            return metadata
        else:
            print(f"Blender did not produce output for: {filepath}")
            if result.stderr:
                print(f"Stderr: {result.stderr[:500]}")
            return None
    
    except subprocess.TimeoutExpired:
        print(f"Blender timed out processing: {filepath}")
        return None
    except Exception as e:
        print(f"Error extracting metadata from {filepath}: {e}")
        return None
    finally:
        # Cleanup temp files
        for path in [script_path, output_path]:
            try:
                if path and os.path.exists(path):
                    os.unlink(path)
            except:
                pass
        if import_script_path:
            try:
                os.unlink(import_script_path)
            except:
                pass


def _get_import_script(filepath: str, ext: str, output_path: str) -> str:
    """Generate Blender script to import a file and extract metadata"""
    
    # Escape backslashes for Windows paths
    filepath_escaped = filepath.replace('\\', '\\\\')
    output_escaped = output_path.replace('\\', '\\\\')
    
    import_commands = {
        '.fbx': f'bpy.ops.import_scene.fbx(filepath="{filepath_escaped}")',
        '.obj': f'bpy.ops.wm.obj_import(filepath="{filepath_escaped}")',
        '.gltf': f'bpy.ops.import_scene.gltf(filepath="{filepath_escaped}")',
        '.glb': f'bpy.ops.import_scene.gltf(filepath="{filepath_escaped}")',
        '.dae': f'bpy.ops.wm.collada_import(filepath="{filepath_escaped}")',
        '.stl': f'bpy.ops.wm.stl_import(filepath="{filepath_escaped}")',
        '.ply': f'bpy.ops.wm.ply_import(filepath="{filepath_escaped}")',
        '.abc': f'bpy.ops.wm.alembic_import(filepath="{filepath_escaped}")',
        '.usd': f'bpy.ops.wm.usd_import(filepath="{filepath_escaped}")',
        '.usda': f'bpy.ops.wm.usd_import(filepath="{filepath_escaped}")',
        '.usdc': f'bpy.ops.wm.usd_import(filepath="{filepath_escaped}")',
        '.usdz': f'bpy.ops.wm.usd_import(filepath="{filepath_escaped}")',
        '.x3d': f'bpy.ops.import_scene.x3d(filepath="{filepath_escaped}")',
        '.wrl': f'bpy.ops.import_scene.x3d(filepath="{filepath_escaped}")',
        '.svg': f'bpy.ops.import_curve.svg(filepath="{filepath_escaped}")',
    }
    
    import_cmd = import_commands.get(ext)
    if not import_cmd:
        return f'''
import json
with open("{output_escaped}", 'w') as f:
    json.dump({{"success": False, "error": "Unsupported format: {ext}"}}, f)
'''
    
    # Build the full script with the extraction code embedded
    return f'''
import bpy
import json
import math
from mathutils import Vector, Euler, Quaternion

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Import file
import_success = True
import_error = ""
try:
    {import_cmd}
except Exception as e:
    import_success = False
    import_error = str(e)

if import_success:
    # Extraction functions
    def euler_to_degrees(euler):
        return [math.degrees(euler.x), math.degrees(euler.y), math.degrees(euler.z)]

    def vector_to_list(vec):
        return [round(v, 6) for v in vec]

    def matrix_to_list(mat):
        return [[round(v, 6) for v in row] for row in mat]

    def get_material_info(material):
        if not material:
            return None
        mat_info = {{
            "name": material.name,
            "use_nodes": material.use_nodes,
            "textures": []
        }}
        if material.use_nodes and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image:
                    mat_info["textures"].append({{
                        "name": node.image.name,
                        "filepath": node.image.filepath,
                        "size": [node.image.size[0], node.image.size[1]] if node.image.size else None
                    }})
        return mat_info

    def get_mesh_info(mesh):
        return {{
            "name": mesh.name,
            "vertices": len(mesh.vertices),
            "edges": len(mesh.edges),
            "polygons": len(mesh.polygons),
            "uv_layers": [uv.name for uv in mesh.uv_layers],
            "shape_keys": [key.name for key in mesh.shape_keys.key_blocks] if mesh.shape_keys else []
        }}

    def get_armature_info(armature):
        return {{
            "name": armature.name,
            "bone_count": len(armature.bones),
            "bones": [{{
                "name": b.name,
                "parent": b.parent.name if b.parent else None,
                "length": round(b.length, 6)
            }} for b in armature.bones]
        }}

    def get_object_info(obj):
        obj_info = {{
            "name": obj.name,
            "type": obj.type,
            "location": vector_to_list(obj.location),
            "rotation_euler": euler_to_degrees(obj.rotation_euler),
            "scale": vector_to_list(obj.scale),
            "dimensions": vector_to_list(obj.dimensions),
            "parent": obj.parent.name if obj.parent else None,
            "children": [c.name for c in obj.children]
        }}
        if obj.type == 'MESH' and obj.data:
            obj_info["mesh"] = get_mesh_info(obj.data)
            obj_info["materials"] = [get_material_info(s.material) for s in obj.material_slots if s.material]
            obj_info["modifiers"] = [{{"name": m.name, "type": m.type}} for m in obj.modifiers]
        elif obj.type == 'ARMATURE' and obj.data:
            obj_info["armature"] = get_armature_info(obj.data)
        return obj_info

    # Build metadata
    metadata = {{
        "success": True,
        "blender_version": ".".join(str(v) for v in bpy.app.version),
        "objects": [],
        "summary": {{
            "total_vertices": 0,
            "total_edges": 0,
            "total_faces": 0,
            "mesh_count": 0,
            "armature_count": 0
        }},
        "bounding_box": None,
        "materials": [],
        "textures": [],
        "animations": []
    }}

    bb_min = [float('inf')] * 3
    bb_max = [float('-inf')] * 3
    has_geo = False

    for obj in bpy.data.objects:
        metadata["objects"].append(get_object_info(obj))
        if obj.type == 'MESH' and obj.data:
            metadata["summary"]["mesh_count"] += 1
            metadata["summary"]["total_vertices"] += len(obj.data.vertices)
            metadata["summary"]["total_edges"] += len(obj.data.edges)
            metadata["summary"]["total_faces"] += len(obj.data.polygons)
            if obj.data.vertices:
                has_geo = True
                for v in obj.data.vertices:
                    wc = obj.matrix_world @ v.co
                    for i in range(3):
                        bb_min[i] = min(bb_min[i], wc[i])
                        bb_max[i] = max(bb_max[i], wc[i])
        elif obj.type == 'ARMATURE':
            metadata["summary"]["armature_count"] += 1

    if has_geo:
        metadata["bounding_box"] = {{
            "min": [round(v, 6) for v in bb_min],
            "max": [round(v, 6) for v in bb_max],
            "dimensions": [round(bb_max[i] - bb_min[i], 6) for i in range(3)],
            "center": [round((bb_min[i] + bb_max[i]) / 2, 6) for i in range(3)]
        }}

    for mat in bpy.data.materials:
        mi = get_material_info(mat)
        if mi:
            metadata["materials"].append(mi)

    for img in bpy.data.images:
        if img.name not in ['Render Result', 'Viewer Node']:
            metadata["textures"].append({{
                "name": img.name,
                "filepath": img.filepath,
                "size": [img.size[0], img.size[1]] if img.size[0] > 0 else None
            }})

    for action in bpy.data.actions:
        metadata["animations"].append({{
            "name": action.name,
            "frame_start": int(action.frame_range[0]),
            "frame_end": int(action.frame_range[1]),
            "fcurve_count": len(action.fcurves)
        }})

else:
    metadata = {{"success": False, "error": import_error}}

with open("{output_escaped}", 'w', encoding='utf-8') as f:
    json.dump(metadata, f, indent=2, default=str)
'''


if __name__ == "__main__":
    # Test metadata extraction
    import sys
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        print(f"Extracting metadata from: {filepath}")
        metadata = extract_metadata_blender(filepath)
        if metadata:
            print(json.dumps(metadata, indent=2))
        else:
            print("Failed to extract metadata")
    else:
        print("Usage: python blender_metadata.py <filepath>")
