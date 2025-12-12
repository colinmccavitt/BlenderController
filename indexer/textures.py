"""
Texture Scanner and Linker
Scans for texture files and links them relationally to 3D models
"""
import os
import re
import zipfile
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional, Iterator
from datetime import datetime
from collections import defaultdict

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import TEXTURE_EXTENSIONS, ARCHIVE_EXTENSIONS


@dataclass
class TextureFile:
    """Represents a discovered texture file"""
    id: str                            # Unique ID
    path: str                          # Full path to file
    filename: str                      # Just the filename
    extension: str                     # File extension (lowercase)
    size_bytes: int                    # File size
    modified_time: str                 # ISO format
    
    # Archive info (if file is inside an archive)
    archive_path: Optional[str] = None
    archive_member: Optional[str] = None
    
    # Texture classification
    texture_type: Optional[str] = None  # diffuse, normal, roughness, etc.
    
    # Grouping
    asset_group_id: Optional[str] = None  # Links to parent asset group
    
    # Repository tracking
    repository_id: Optional[str] = None
    machine_id: Optional[str] = None
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'TextureFile':
        return cls(**data)
    
    @property
    def is_archived(self) -> bool:
        return self.archive_path is not None


@dataclass 
class AssetGroup:
    """
    Groups related models and textures together.
    A typical asset package has multiple model formats sharing one texture set.
    """
    id: str                              # Unique group ID
    name: str                            # Human-readable name
    base_path: str                       # Common folder path
    
    # Related items (stored as IDs)
    model_ids: list = field(default_factory=list)      # Model asset IDs
    texture_ids: list = field(default_factory=list)    # Texture file IDs
    
    # Metadata
    repository_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AssetGroup':
        return cls(**data)


# Common texture type patterns
TEXTURE_TYPE_PATTERNS = {
    'diffuse': [r'diffuse', r'albedo', r'color', r'base.?color', r'_diff', r'_col', r'_d\.'],
    'normal': [r'normal', r'nrm', r'_n\.', r'_norm'],
    'roughness': [r'roughness', r'rough', r'_r\.', r'_rgh'],
    'metallic': [r'metallic', r'metal', r'_m\.', r'_met'],
    'ao': [r'ambient.?occlusion', r'_ao', r'occlusion'],
    'height': [r'height', r'displacement', r'disp', r'_h\.'],
    'emissive': [r'emissive', r'emission', r'_e\.', r'glow'],
    'opacity': [r'opacity', r'alpha', r'transparency', r'_a\.'],
    'specular': [r'specular', r'spec', r'_s\.'],
}


def classify_texture_type(filename: str) -> Optional[str]:
    """Determine texture type from filename patterns"""
    filename_lower = filename.lower()
    
    for tex_type, patterns in TEXTURE_TYPE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, filename_lower):
                return tex_type
    
    return None


def generate_texture_id(path: str) -> str:
    """Generate unique ID for a texture"""
    import hashlib
    return "tex_" + hashlib.md5(path.encode()).hexdigest()[:10]


def generate_group_id(base_path: str) -> str:
    """Generate unique ID for an asset group"""
    import hashlib
    return "grp_" + hashlib.md5(base_path.encode()).hexdigest()[:10]


def scan_textures_in_archive(archive_path: str) -> Iterator[dict]:
    """Scan for texture files inside a ZIP archive"""
    try:
        with zipfile.ZipFile(archive_path, 'r') as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                ext = Path(info.filename).suffix.lower()
                if ext in TEXTURE_EXTENSIONS:
                    mod_time = datetime(*info.date_time)
                    yield {
                        'path': f"{archive_path}::{info.filename}",
                        'filename': Path(info.filename).name,
                        'extension': ext,
                        'size_bytes': info.file_size,
                        'modified_time': mod_time.isoformat(),
                        'archive_path': archive_path,
                        'archive_member': info.filename,
                    }
    except Exception as e:
        print(f"  Warning: Could not read textures from {archive_path}: {e}")


def scan_textures_in_directory(base_path: str, scan_archives: bool = True) -> Iterator[dict]:
    """
    Scan for texture files in a directory.
    
    Args:
        base_path: Root directory to scan
        scan_archives: Whether to look inside archives
        
    Yields:
        Dict with texture info for each found texture
    """
    base_path = str(base_path)
    
    for root, dirs, files in os.walk(base_path):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for filename in files:
            filepath = os.path.join(root, filename)
            ext = Path(filename).suffix.lower()
            
            try:
                stat = os.stat(filepath)
                size = stat.st_size
                mod_time = datetime.fromtimestamp(stat.st_mtime)
            except (OSError, IOError):
                continue
            
            # Direct texture file
            if ext in TEXTURE_EXTENSIONS:
                yield {
                    'path': filepath,
                    'filename': filename,
                    'extension': ext,
                    'size_bytes': size,
                    'modified_time': mod_time.isoformat(),
                    'archive_path': None,
                    'archive_member': None,
                }
            
            # Texture archive (like _Textures.zip)
            elif scan_archives and ext in ARCHIVE_EXTENSIONS:
                # Check if it's likely a texture archive
                if 'texture' in filename.lower():
                    yield from scan_textures_in_archive(filepath)


def extract_base_name(filename: str) -> str:
    """
    Extract base asset name from filename for grouping.
    
    Examples:
        'uploads_files_4779833_Topol-M+(SS-27+Mod+1)_blend.zip' -> 'Topol-M+(SS-27+Mod+1)'
        'Topol-M (SS-27 Mod 1)_blend.blend' -> 'Topol-M (SS-27 Mod 1)'
    """
    # Remove common suffixes
    name = Path(filename).stem
    
    # Remove format suffixes
    format_suffixes = [
        '_blend', '_fbx', '_obj', '_3ds', '_max', '_dwg', '_dae', '_gltf', '_glb',
        '_PBR_2018_Max', '_V-Ray_2015_Max', '_V-Ray_2018_Max', '_V-Ray_2020_Max',
        '_Textures', '_textures'
    ]
    
    for suffix in format_suffixes:
        if name.endswith(suffix):
            name = name[:-len(suffix)]
            break
    
    # Remove upload prefixes like 'uploads_files_4779833_'
    upload_match = re.match(r'^uploads_files_\d+_(.+)$', name)
    if upload_match:
        name = upload_match.group(1)
    
    return name


def build_asset_groups(models: list, textures: list) -> dict[str, AssetGroup]:
    """
    Build asset groups by matching models and textures based on naming/folder patterns.
    
    Args:
        models: List of AssetEntry objects
        textures: List of TextureFile objects
    
    Returns:
        Dict mapping group_id to AssetGroup
    """
    groups = {}
    
    # Group by folder path first
    folder_to_models = defaultdict(list)
    folder_to_textures = defaultdict(list)
    
    for model in models:
        # Get the parent folder
        if model.archive_path:
            folder = str(Path(model.archive_path).parent)
        else:
            folder = str(Path(model.path).parent)
        folder_to_models[folder].append(model)
    
    for texture in textures:
        if texture.archive_path:
            folder = str(Path(texture.archive_path).parent)
        else:
            folder = str(Path(texture.path).parent)
        folder_to_textures[folder].append(texture)
    
    # Create groups for each folder that has models
    for folder, folder_models in folder_to_models.items():
        group_id = generate_group_id(folder)
        
        # Try to extract a nice name from the folder or files
        if folder_models:
            base_name = extract_base_name(folder_models[0].filename)
        else:
            base_name = Path(folder).name
        
        group = AssetGroup(
            id=group_id,
            name=base_name,
            base_path=folder,
            model_ids=[m.id for m in folder_models],
            texture_ids=[t.id for t in folder_to_textures.get(folder, [])],
            repository_id=folder_models[0].repository_id if folder_models else None
        )
        
        groups[group_id] = group
        
        # Update models and textures with group reference
        for model in folder_models:
            model.asset_group_id = group_id
        for texture in folder_to_textures.get(folder, []):
            texture.asset_group_id = group_id
    
    return groups


if __name__ == "__main__":
    # Test texture scanning
    test_path = r"C:\Docs\SolidModels"
    
    print(f"Scanning for textures in: {test_path}")
    count = 0
    for tex_info in scan_textures_in_directory(test_path):
        tex_type = classify_texture_type(tex_info['filename'])
        print(f"  {tex_info['extension']:5} [{tex_type or 'unknown':10}] {tex_info['filename']}")
        count += 1
        if count >= 20:
            print("  ... (stopping after 20)")
            break
    
    print(f"\nFound {count}+ textures")

