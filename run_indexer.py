"""
Main indexer script - scans the model directory and builds the catalog
"""
import argparse
import time
from pathlib import Path
from datetime import datetime

from tqdm import tqdm

from config import MODELS_SOURCE_PATH, DATA_DIR, THUMBNAILS_DIR, HASH_WORKERS, GENERATE_THUMBNAILS
from indexer.scanner import scan_directory, ScannedAsset
from indexer.hasher import compute_file_hash
from indexer.catalog import AssetCatalog, AssetEntry, generate_asset_id
from indexer.blender_metadata import extract_metadata_blender


def index_assets(
    source_path: str = MODELS_SOURCE_PATH,
    scan_archives: bool = True,
    extract_blender_metadata: bool = False,
    compute_hashes: bool = True,
    incremental: bool = True
):
    """
    Index all 3D model assets in the source directory.
    
    Args:
        source_path: Root directory to scan
        scan_archives: Whether to look inside ZIP/RAR files
        extract_blender_metadata: Whether to run Blender to get detailed metadata
        compute_hashes: Whether to compute file hashes for duplicate detection
        incremental: Whether to skip already-indexed files
    """
    print("=" * 60)
    print("BlenderController Asset Indexer")
    print("=" * 60)
    print(f"Source: {source_path}")
    print(f"Scan archives: {scan_archives}")
    print(f"Extract Blender metadata: {extract_blender_metadata}")
    print(f"Compute hashes: {compute_hashes}")
    print(f"Incremental: {incremental}")
    print("=" * 60)
    
    # Ensure directories exist
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Load existing catalog if incremental
    catalog = AssetCatalog()
    if incremental and catalog.load():
        print(f"Loaded existing catalog with {len(catalog.assets)} assets")
        existing_paths = {a.path for a in catalog.assets.values()}
    else:
        print("Starting fresh catalog")
        existing_paths = set()
    
    catalog.metadata["source_path"] = source_path
    
    # Phase 1: Scan for assets
    print("\n[Phase 1] Scanning for 3D model files...")
    start_time = time.time()
    
    assets_to_process = []
    skipped = 0
    
    for asset in scan_directory(source_path, scan_archives=scan_archives):
        if incremental and asset.path in existing_paths:
            skipped += 1
            continue
        assets_to_process.append(asset)
    
    scan_time = time.time() - start_time
    print(f"  Found {len(assets_to_process)} new assets ({skipped} already indexed)")
    print(f"  Scan completed in {scan_time:.1f}s")
    
    if not assets_to_process:
        print("\nNo new assets to process. Catalog is up to date.")
        catalog.save()
        return catalog
    
    # Phase 2: Compute hashes
    if compute_hashes:
        print("\n[Phase 2] Computing file hashes...")
        start_time = time.time()
        
        for asset in tqdm(assets_to_process, desc="Hashing"):
            file_hash = compute_file_hash(
                asset.archive_path or asset.path,
                asset.archive_member
            )
            asset._hash = file_hash
        
        hash_time = time.time() - start_time
        print(f"  Hashing completed in {hash_time:.1f}s")
    
    # Phase 3: Extract Blender metadata (optional, slow)
    blender_metadata_map = {}
    if extract_blender_metadata:
        print("\n[Phase 3] Extracting Blender metadata...")
        start_time = time.time()
        
        # Only extract for files Blender can open directly (not archived)
        blender_compatible = ['.blend', '.fbx', '.obj', '.gltf', '.glb', '.dae', '.stl', '.ply', '.abc', '.usd', '.usda', '.usdc']
        eligible = [a for a in assets_to_process if a.extension in blender_compatible and not a.is_archived]
        
        print(f"  {len(eligible)} files eligible for Blender metadata extraction")
        
        for asset in tqdm(eligible, desc="Blender"):
            metadata = extract_metadata_blender(asset.path, timeout=30)
            if metadata and metadata.get("success"):
                blender_metadata_map[asset.path] = metadata
        
        metadata_time = time.time() - start_time
        print(f"  Metadata extraction completed in {metadata_time:.1f}s")
    
    # Phase 4: Build catalog entries
    print("\n[Phase 4] Building catalog entries...")
    
    for asset in tqdm(assets_to_process, desc="Cataloging"):
        entry = AssetEntry(
            id=generate_asset_id(asset.path),
            path=asset.path,
            filename=asset.filename,
            extension=asset.extension,
            size_bytes=asset.size_bytes,
            modified_time=asset.modified_time.isoformat(),
            file_hash=getattr(asset, '_hash', None),
            archive_path=asset.archive_path,
            archive_member=asset.archive_member,
            categories=asset.categories,
            blender_metadata=blender_metadata_map.get(asset.path)
        )
        catalog.add_asset(entry)
    
    # Save catalog
    catalog.save()
    
    # Print summary
    print("\n" + "=" * 60)
    print("INDEXING COMPLETE")
    print("=" * 60)
    stats = catalog.get_statistics()
    print(f"Total assets: {stats['total_assets']}")
    print(f"By extension:")
    for ext, count in sorted(stats['by_extension'].items(), key=lambda x: -x[1])[:10]:
        print(f"  {ext}: {count}")
    print(f"Duplicates found: {len(catalog.find_duplicates())}")
    
    return catalog


def main():
    parser = argparse.ArgumentParser(description="Index 3D model assets")
    parser.add_argument("--source", "-s", default=MODELS_SOURCE_PATH, help="Source directory to scan")
    parser.add_argument("--no-archives", action="store_true", help="Skip scanning inside archives")
    parser.add_argument("--blender-metadata", "-b", action="store_true", help="Extract detailed metadata using Blender")
    parser.add_argument("--no-hashes", action="store_true", help="Skip computing file hashes")
    parser.add_argument("--full", "-f", action="store_true", help="Full re-index (not incremental)")
    
    args = parser.parse_args()
    
    index_assets(
        source_path=args.source,
        scan_archives=not args.no_archives,
        extract_blender_metadata=args.blender_metadata,
        compute_hashes=not args.no_hashes,
        incremental=not args.full
    )


if __name__ == "__main__":
    main()



