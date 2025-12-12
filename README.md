# BlenderController - Asset Catalog & Indexer

A powerful tool for indexing, searching, and managing 3D model assets with a beautiful web interface.

## Features

- **Directory Scanning**: Recursively scans directories for 3D model files
- **Archive Inspection**: Looks inside ZIP, RAR, and 7z files for models
- **Duplicate Detection**: Computes file hashes to identify duplicate assets
- **Blender Metadata**: Extracts vertex counts, materials, dimensions using Blender
- **Web Interface**: Modern, searchable catalog viewer
- **Incremental Updates**: Only re-index new/changed files

## Supported File Types

| Format | Extension | Notes |
|--------|-----------|-------|
| Blender | `.blend` | Full metadata extraction |
| FBX | `.fbx` | Autodesk format |
| OBJ | `.obj` | Wavefront |
| glTF | `.gltf`, `.glb` | Web-optimized |
| COLLADA | `.dae` | XML-based |
| STL | `.stl` | 3D printing |
| USD | `.usd`, `.usda`, `.usdc`, `.usdz` | Pixar format |
| 3DS Max | `.max`, `.3ds` | Proprietary |
| Cinema 4D | `.c4d` | Proprietary |
| Maya | `.ma`, `.mb` | Proprietary |
| SketchUp | `.skp` | Proprietary |

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure

Edit `config.py` to set:
- `MODELS_SOURCE_PATH`: Path to your 3D models directory
- `BLENDER_PATH`: Path to Blender executable

### 3. Run the Indexer

```bash
# Basic scan (fast)
python run_indexer.py

# Full scan with Blender metadata (slower but more detailed)
python run_indexer.py --blender-metadata

# Force full re-index
python run_indexer.py --full
```

### 4. Start the Web Server

```bash
python run_server.py
```

Open http://127.0.0.1:5000 in your browser.

## Indexer Options

```
python run_indexer.py [options]

Options:
  -s, --source PATH      Source directory to scan (default: from config)
  --no-archives          Skip scanning inside ZIP/RAR archives
  -b, --blender-metadata Extract detailed metadata using Blender
  --no-hashes            Skip computing file hashes
  -f, --full             Full re-index (not incremental)
```

## Blender Metadata Extraction

Extract comprehensive 3D metadata from your assets using Blender:

```bash
# Extract metadata for 50 files at a time (recommended)
python run_metadata_batch.py -n 50

# Extract all files (takes hours for large libraries)
python run_metadata_batch.py -n 0

# Force re-extraction for files that already have metadata
python run_metadata_batch.py -n 50 --force
```

### What Metadata is Extracted

| Category | Data |
|----------|------|
| **Geometry** | Vertex count, edge count, face count |
| **Transforms** | Position (X,Y,Z), Rotation (degrees), Scale |
| **Dimensions** | Bounding box, center point, size in meters |
| **Objects** | All objects with names, types, hierarchy |
| **Materials** | Names, node-based properties, PBR values |
| **Textures** | File paths, image dimensions, colorspaces |
| **Animations** | Action names, frame ranges, F-curve counts |
| **Rigging** | Armatures, bone names, bone hierarchy, lengths |
| **Modifiers** | Subdivision, mirror, array, armature, etc. |
| **UV Maps** | All UV layer names |
| **Shape Keys** | Morph targets with min/max values |
| **Custom Properties** | User-defined object properties |

### Example Extracted Data

```json
{
  "summary": {
    "total_vertices": 53389,
    "total_faces": 53017,
    "mesh_count": 240
  },
  "bounding_box": {
    "dimensions": [45.10, 34.80, 12.16],
    "center": [0.0, 0.0, 6.08]
  },
  "objects": [...],
  "materials": [...],
  "textures": [...],
  "animations": [...]
}
```

## Project Structure

```
BlenderController/
├── config.py              # Configuration settings
├── requirements.txt       # Python dependencies
├── run_indexer.py         # Main indexer script
├── run_server.py          # Web server launcher
├── indexer/
│   ├── __init__.py
│   ├── scanner.py         # Directory & archive scanner
│   ├── hasher.py          # File hashing for duplicates
│   ├── catalog.py         # JSON catalog management
│   └── blender_metadata.py # Blender metadata extraction
├── web/
│   ├── __init__.py
│   ├── app.py             # Flask web application
│   ├── templates/
│   │   └── index.html     # Main page template
│   └── static/
│       ├── style.css      # Styles
│       ├── app.js         # Frontend JavaScript
│       └── placeholder.svg
└── data/                  # Generated data (gitignored)
    ├── catalog.json       # Asset catalog
    └── thumbnails/        # Asset thumbnails
```

## Web Interface

The web interface provides:

- **Browse**: Grid/list view of all assets with search and filters
- **Duplicates**: View and manage duplicate files
- **Statistics**: Overview of your asset library

### Keyboard Shortcuts

- `/` - Focus search
- `Esc` - Close detail panel

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/stats` | GET | Catalog statistics |
| `/api/assets` | GET | List assets (with search, filters, pagination) |
| `/api/asset/<id>` | GET | Single asset details |
| `/api/duplicates` | GET | Duplicate file groups |
| `/api/categories` | GET | All categories |
| `/api/extensions` | GET | All file extensions |
| `/api/reload` | POST | Reload catalog from disk |

## Updating the Catalog

When you add new models to your library:

1. Run `python run_indexer.py` (incremental by default)
2. Click "Reload Catalog" in the web interface

## Rendering Scripts

The `scripts/` directory contains Blender Python scripts for automated rendering:

- `product_renders.py`: Creates professional product brochure shots from multiple angles.
- `hero_icbm.py`: Creates cinematic shots for the Topol-M ICBM.
- `hero_icbm_steam.py`: Adds volumetric steam effects to the ICBM hero shots.
- `final_render.py`: Basic high-quality render setup.

To run a script (e.g., the steam effect render):

```bash
blender --background --python scripts/hero_icbm_steam.py
```

## Future Plans

- Thumbnail generation
- AI-powered natural language scene composition
- Direct Blender control for scene building
- Semantic search with embeddings

