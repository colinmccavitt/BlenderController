"""
Configuration for the BlenderController Asset Indexer
"""
from pathlib import Path

# ============================================================================
# PATHS
# ============================================================================

# Source directory containing all 3D models
MODELS_SOURCE_PATH = r"\\lendrum_server\private\Solid Models"

# Local data directory for index, thumbnails, etc.
DATA_DIR = Path(__file__).parent / "data"
CATALOG_FILE = DATA_DIR / "catalog.json"
THUMBNAILS_DIR = DATA_DIR / "thumbnails"

# Blender executable path
BLENDER_PATH = r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"

# ============================================================================
# FILE TYPES
# ============================================================================

# 3D model file extensions (lowercase)
MODEL_EXTENSIONS = {
    # Native Blender
    '.blend',
    
    # Common interchange formats
    '.fbx', '.obj', '.gltf', '.glb', '.dae', '.stl', '.ply', '.abc',
    
    # USD formats
    '.usd', '.usda', '.usdc', '.usdz',
    
    # CAD formats
    '.step', '.stp', '.iges', '.igs',
    
    # Proprietary formats (may need conversion)
    '.max', '.3ds',           # 3DS Max
    '.c4d',                   # Cinema 4D
    '.ma', '.mb',             # Maya
    '.skp',                   # SketchUp
    '.dwg', '.dxf',           # AutoCAD
}

# Archive extensions to inspect for models
ARCHIVE_EXTENSIONS = {'.zip', '.rar', '.7z'}

# Image extensions for textures (for reference)
TEXTURE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.tga', '.tif', '.tiff', '.exr', '.hdr', '.bmp'}

# ============================================================================
# INDEXER SETTINGS
# ============================================================================

# Maximum file size to process (skip very large files for initial scan)
MAX_FILE_SIZE_MB = 500

# Number of parallel workers for hashing
HASH_WORKERS = 4

# Generate thumbnails during indexing
GENERATE_THUMBNAILS = True
THUMBNAIL_SIZE = (256, 256)

# ============================================================================
# WEB SERVER SETTINGS
# ============================================================================

WEB_HOST = "127.0.0.1"
WEB_PORT = 5000



