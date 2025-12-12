"""
Batch Blender Metadata Extraction

Extracts metadata for assets that don't have it yet.
Can be run incrementally - only processes files without metadata.
Supports limiting batch size for manageable runs.
"""
import argparse
import json
import time
from pathlib import Path

from tqdm import tqdm

from config import DATA_DIR, CATALOG_FILE
from indexer.catalog import AssetCatalog
from indexer.blender_metadata import extract_metadata_blender

# File extensions that Blender can import
BLENDER_COMPATIBLE = {
    '.blend', '.fbx', '.obj', '.gltf', '.glb', '.dae', '.stl', 
    '.ply', '.abc', '.usd', '.usda', '.usdc', '.usdz'
}


def run_metadata_extraction(
    batch_size: int = 50,
    timeout: int = 120,
    skip_archived: bool = True,
    force: bool = False
):
    """
    Extract Blender metadata for assets that don't have it yet.
    
    Args:
        batch_size: Maximum number of files to process (0 = all)
        timeout: Seconds to wait for each Blender process
        skip_archived: Skip files inside ZIP/RAR archives
        force: Re-extract even if metadata exists
    """
    print("=" * 60)
    print("Blender Metadata Extraction")
    print("=" * 60)
    
    # Load catalog
    catalog = AssetCatalog()
    if not catalog.load():
        print("Error: No catalog found. Run run_indexer.py first.")
        return
    
    print(f"Loaded catalog with {len(catalog.assets)} assets")
    
    # Find assets needing metadata
    to_process = []
    for asset in catalog.assets.values():
        # Skip if already has metadata (unless forcing)
        if asset.blender_metadata and not force:
            continue
        
        # Skip non-compatible formats
        if asset.extension.lower() not in BLENDER_COMPATIBLE:
            continue
        
        # Skip archived files (can't access directly)
        if skip_archived and asset.archive_path:
            continue
        
        to_process.append(asset)
    
    if not to_process:
        print("All compatible assets already have metadata!")
        return
    
    # Limit batch size
    if batch_size > 0:
        to_process = to_process[:batch_size]
    
    print(f"Processing {len(to_process)} assets...")
    print(f"Timeout per file: {timeout}s")
    print()
    
    # Process
    success_count = 0
    fail_count = 0
    
    for asset in tqdm(to_process, desc="Extracting metadata"):
        try:
            metadata = extract_metadata_blender(asset.path, timeout=timeout)
            
            if metadata and metadata.get('success'):
                asset.blender_metadata = metadata
                success_count += 1
            else:
                fail_count += 1
                error = metadata.get('error', 'Unknown error') if metadata else 'No output'
                tqdm.write(f"  Failed: {asset.filename} - {error[:50]}")
        
        except Exception as e:
            fail_count += 1
            tqdm.write(f"  Error: {asset.filename} - {str(e)[:50]}")
    
    # Save catalog
    catalog.save()
    
    # Summary
    print()
    print("=" * 60)
    print("EXTRACTION COMPLETE")
    print("=" * 60)
    print(f"Successful: {success_count}")
    print(f"Failed: {fail_count}")
    print(f"Catalog updated: {CATALOG_FILE}")


def main():
    parser = argparse.ArgumentParser(description="Extract Blender metadata for assets")
    parser.add_argument("-n", "--batch-size", type=int, default=50, 
                        help="Max files to process (0=all)")
    parser.add_argument("-t", "--timeout", type=int, default=120,
                        help="Timeout per file in seconds")
    parser.add_argument("--include-archived", action="store_true",
                        help="Include files inside archives (usually fails)")
    parser.add_argument("-f", "--force", action="store_true",
                        help="Re-extract even if metadata exists")
    
    args = parser.parse_args()
    
    run_metadata_extraction(
        batch_size=args.batch_size,
        timeout=args.timeout,
        skip_archived=not args.include_archived,
        force=args.force
    )


if __name__ == "__main__":
    main()



