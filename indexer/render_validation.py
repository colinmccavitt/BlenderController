"""
Render Validation and Metadata Collection
Pre-validates assets before rendering and collects render metadata
"""
import os
import json
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


@dataclass
class TextureStatus:
    """Status of a texture reference in the model"""
    name: str
    filepath: str
    exists: bool
    size_bytes: Optional[int] = None
    resolution: Optional[tuple] = None  # (width, height)
    

@dataclass
class ModelMetadata:
    """Metadata collected from a 3D model before/during render"""
    # File info
    source_path: str
    filename: str
    file_size_bytes: int
    
    # Geometry
    object_count: int
    mesh_count: int
    total_vertices: int
    total_faces: int
    
    # Bounds
    size_x: float
    size_y: float
    size_z: float
    center_x: float
    center_y: float
    center_z: float
    bounding_radius: float
    
    # Orientation (detected primary axis)
    primary_axis: str  # 'X', 'Y', 'Z' - longest dimension
    up_axis: str       # Detected up direction
    
    # Scale classification
    scale_class: str   # 'tiny', 'small', 'medium', 'large', 'huge'
    
    # Materials
    material_count: int
    materials: list = field(default_factory=list)
    
    # Textures
    texture_count: int
    textures_found: int
    textures_missing: int
    texture_status: list = field(default_factory=list)
    
    # Validation
    is_valid: bool = True
    validation_errors: list = field(default_factory=list)
    validation_warnings: list = field(default_factory=list)
    
    # Timestamps
    analyzed_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ModelMetadata':
        return cls(**data)


@dataclass
class RenderResult:
    """Result of a render operation"""
    success: bool
    output_path: str
    render_time_seconds: float
    
    # Settings used
    engine: str
    samples: int
    resolution: tuple
    
    # Camera
    camera_angle: str
    camera_position: tuple
    camera_distance: float
    
    # Issues
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    
    # Model metadata reference
    model_metadata: Optional[dict] = None
    
    rendered_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)


def classify_scale(radius: float) -> str:
    """Classify model scale for render settings"""
    if radius < 0.1:
        return 'tiny'      # Jewelry, small parts
    elif radius < 1:
        return 'small'     # Hand-held objects
    elif radius < 10:
        return 'medium'    # Furniture, equipment
    elif radius < 100:
        return 'large'     # Vehicles, rooms
    else:
        return 'huge'      # Buildings, missiles, landscapes


def detect_orientation(size_x: float, size_y: float, size_z: float) -> tuple:
    """Detect primary axis and up direction"""
    sizes = {'X': size_x, 'Y': size_y, 'Z': size_z}
    primary = max(sizes, key=sizes.get)
    
    # Assume Z-up for most models (Blender convention)
    up = 'Z'
    
    return primary, up


def get_recommended_settings(metadata: ModelMetadata) -> dict:
    """Get recommended render settings based on model analysis"""
    settings = {
        'camera_distance_multiplier': 1.0,
        'light_energy_multiplier': 1.0,
        'samples': 128,
        'use_ground_plane': True,
    }
    
    # Adjust based on scale
    if metadata.scale_class == 'tiny':
        settings['camera_distance_multiplier'] = 0.5
        settings['light_energy_multiplier'] = 0.1
        settings['samples'] = 256  # More samples for small details
    elif metadata.scale_class == 'huge':
        settings['camera_distance_multiplier'] = 1.5
        settings['light_energy_multiplier'] = 10.0
        settings['use_ground_plane'] = False  # Ground plane causes issues at this scale
    
    # Adjust for missing textures
    if metadata.textures_missing > 0:
        settings['use_fallback_materials'] = True
        settings['fallback_material_style'] = 'clay'  # Neutral clay render
    
    return settings


# ============================================================================
# Blender-specific functions (only work inside Blender)
# ============================================================================

def analyze_model_in_blender() -> ModelMetadata:
    """
    Analyze the current scene in Blender and collect metadata.
    Must be called from within Blender.
    """
    import bpy
    from mathutils import Vector
    
    scene = bpy.context.scene
    
    # Count objects
    mesh_objects = [obj for obj in scene.objects if obj.type == 'MESH']
    object_count = len(scene.objects)
    mesh_count = len(mesh_objects)
    
    # Count geometry
    total_verts = sum(len(obj.data.vertices) for obj in mesh_objects)
    total_faces = sum(len(obj.data.polygons) for obj in mesh_objects)
    
    # Calculate bounds
    min_co = Vector((float('inf'),) * 3)
    max_co = Vector((float('-inf'),) * 3)
    
    for obj in mesh_objects:
        for v in obj.bound_box:
            world_v = obj.matrix_world @ Vector(v)
            min_co.x = min(min_co.x, world_v.x)
            min_co.y = min(min_co.y, world_v.y)
            min_co.z = min(min_co.z, world_v.z)
            max_co.x = max(max_co.x, world_v.x)
            max_co.y = max(max_co.y, world_v.y)
            max_co.z = max(max_co.z, world_v.z)
    
    if min_co.x == float('inf'):
        # No mesh objects
        min_co = Vector((0, 0, 0))
        max_co = Vector((0, 0, 0))
    
    center = (min_co + max_co) / 2
    size = max_co - min_co
    radius = size.length / 2
    
    # Detect orientation
    primary_axis, up_axis = detect_orientation(size.x, size.y, size.z)
    scale_class = classify_scale(radius)
    
    # Analyze materials
    materials = []
    for mat in bpy.data.materials:
        materials.append({
            'name': mat.name,
            'use_nodes': mat.use_nodes if hasattr(mat, 'use_nodes') else False,
        })
    
    # Analyze textures
    texture_status = []
    textures_found = 0
    textures_missing = 0
    
    for img in bpy.data.images:
        if img.source == 'GENERATED':
            continue
        
        filepath = bpy.path.abspath(img.filepath)
        exists = os.path.exists(filepath) if filepath else False
        
        status = TextureStatus(
            name=img.name,
            filepath=filepath,
            exists=exists,
            resolution=(img.size[0], img.size[1]) if img.size[0] > 0 else None
        )
        
        if exists:
            try:
                status.size_bytes = os.path.getsize(filepath)
                textures_found += 1
            except:
                pass
        else:
            textures_missing += 1
        
        texture_status.append(asdict(status))
    
    # Validation
    validation_errors = []
    validation_warnings = []
    
    if mesh_count == 0:
        validation_errors.append("No mesh objects found in scene")
    
    if textures_missing > 0:
        validation_warnings.append(f"{textures_missing} textures missing - will use fallback materials")
    
    if radius > 1000:
        validation_warnings.append(f"Very large model (radius={radius:.1f}) - may need adjusted lighting")
    
    if radius < 0.01:
        validation_warnings.append(f"Very small model (radius={radius:.4f}) - may need adjusted camera")
    
    is_valid = len(validation_errors) == 0
    
    return ModelMetadata(
        source_path="",  # Set by caller
        filename="",     # Set by caller
        file_size_bytes=0,  # Set by caller
        object_count=object_count,
        mesh_count=mesh_count,
        total_vertices=total_verts,
        total_faces=total_faces,
        size_x=size.x,
        size_y=size.y,
        size_z=size.z,
        center_x=center.x,
        center_y=center.y,
        center_z=center.z,
        bounding_radius=radius,
        primary_axis=primary_axis,
        up_axis=up_axis,
        scale_class=scale_class,
        material_count=len(materials),
        materials=materials,
        texture_count=len(texture_status),
        textures_found=textures_found,
        textures_missing=textures_missing,
        texture_status=texture_status,
        is_valid=is_valid,
        validation_errors=validation_errors,
        validation_warnings=validation_warnings
    )


def fix_missing_textures_with_fallback(style: str = 'clay') -> int:
    """
    Replace missing textures with fallback materials.
    
    Styles:
        'clay' - Neutral gray clay-like material
        'military' - Olive drab military colors
        'metal' - Metallic materials
    
    Returns number of materials fixed.
    """
    import bpy
    
    STYLES = {
        'clay': {
            'base_color': (0.6, 0.55, 0.5, 1.0),
            'roughness': 0.7,
            'metallic': 0.0,
        },
        'military': {
            'base_color': (0.15, 0.18, 0.12, 1.0),
            'roughness': 0.6,
            'metallic': 0.1,
        },
        'metal': {
            'base_color': (0.7, 0.7, 0.72, 1.0),
            'roughness': 0.3,
            'metallic': 0.9,
        },
    }
    
    style_settings = STYLES.get(style, STYLES['clay'])
    fixed_count = 0
    
    # First, mark missing images as generated
    for img in bpy.data.images:
        if img.source == 'GENERATED':
            continue
        
        filepath = bpy.path.abspath(img.filepath)
        if not filepath or not os.path.exists(filepath):
            img.source = 'GENERATED'
            img.generated_width = 64
            img.generated_height = 64
            img.generated_color = (0.5, 0.5, 0.5, 1.0)
            img.generated_type = 'BLANK'
    
    # Then update materials with missing textures
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        
        has_missing = False
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image:
                if node.image.source == 'GENERATED':
                    has_missing = True
                    break
        
        if has_missing:
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    node.inputs['Base Color'].default_value = style_settings['base_color']
                    node.inputs['Roughness'].default_value = style_settings['roughness']
                    node.inputs['Metallic'].default_value = style_settings['metallic']
                    fixed_count += 1
                    break
    
    return fixed_count


def save_render_metadata(metadata: ModelMetadata, output_dir: str):
    """Save model metadata alongside renders"""
    metadata_path = os.path.join(output_dir, 'render_metadata.json')
    
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata.to_dict(), f, indent=2, default=str)
    
    return metadata_path

