"""
Main indexer script - scans model directories and builds the catalog
Supports multiple repositories across different machines and locations
"""
import argparse
import time
import os
from pathlib import Path
from datetime import datetime

from tqdm import tqdm

from config import MODELS_SOURCE_PATH, DATA_DIR, THUMBNAILS_DIR, HASH_WORKERS, GENERATE_THUMBNAILS
from indexer.scanner import scan_directory, ScannedAsset
from indexer.hasher import compute_file_hash
from indexer.catalog import AssetCatalog, AssetEntry, generate_asset_id
from indexer.blender_metadata import extract_metadata_blender
from indexer.repository import RepositoryManager, Repository
from indexer.textures import (
    scan_textures_in_directory, classify_texture_type, 
    generate_texture_id, generate_group_id, extract_base_name
)


def index_repository(
    repo: Repository,
    catalog: AssetCatalog,
    machine_id: str,
    scan_archives: bool = True,
    extract_blender_metadata: bool = False,
    compute_hashes: bool = True,
    incremental: bool = True,
    scan_textures: bool = True
) -> dict:
    """
    Index a single repository into the catalog.
    
    Args:
        repo: Repository to index
        catalog: Catalog to add assets to
        machine_id: Current machine identifier
        scan_archives: Whether to look inside ZIP/RAR files
        extract_blender_metadata: Whether to run Blender to get detailed metadata
        compute_hashes: Whether to compute file hashes for duplicate detection
        incremental: Whether to skip already-indexed files
        scan_textures: Whether to scan for texture files and build asset groups
    
    Returns:
        Dict with counts: {'models': N, 'textures': N, 'groups': N}
    """
    print(f"\n  Repository: {repo.name}")
    print(f"  Path: {repo.path}")
    print(f"  Type: {repo.type}")
    
    # Get existing paths for this repository
    if incremental:
        existing_paths = {a.path for a in catalog.assets.values() if a.repository_id == repo.id}
    else:
        # Clear existing assets from this repository
        removed = catalog.remove_repository_assets(repo.id)
        if removed > 0:
            print(f"  Cleared {removed} existing assets from this repository")
        existing_paths = set()
    
    # Phase 1: Scan for assets
    print("  Scanning for 3D model files...")
    start_time = time.time()
    
    assets_to_process = []
    skipped = 0
    
    for asset in scan_directory(repo.path, scan_archives=scan_archives):
        if incremental and asset.path in existing_paths:
            skipped += 1
            continue
        # Store repository info on the asset
        asset._repository_id = repo.id
        asset._machine_id = machine_id
        asset._relative_path = os.path.relpath(asset.path, repo.path) if not asset.is_archived else None
        assets_to_process.append(asset)
    
    scan_time = time.time() - start_time
    print(f"  Found {len(assets_to_process)} new assets ({skipped} already indexed) in {scan_time:.1f}s")
    
    if not assets_to_process:
        return 0
    
    # Phase 2: Compute hashes
    if compute_hashes:
        print("  Computing file hashes...")
        start_time = time.time()
        
        for asset in tqdm(assets_to_process, desc=f"  Hashing [{repo.id}]", leave=False):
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
        print("  Extracting Blender metadata...")
        start_time = time.time()
        
        blender_compatible = ['.blend', '.fbx', '.obj', '.gltf', '.glb', '.dae', '.stl', '.ply', '.abc', '.usd', '.usda', '.usdc']
        eligible = [a for a in assets_to_process if a.extension in blender_compatible and not a.is_archived]
        
        print(f"  {len(eligible)} files eligible for Blender metadata extraction")
        
        for asset in tqdm(eligible, desc=f"  Blender [{repo.id}]", leave=False):
            metadata = extract_metadata_blender(asset.path, timeout=30)
            if metadata and metadata.get("success"):
                blender_metadata_map[asset.path] = metadata
        
        metadata_time = time.time() - start_time
        print(f"  Metadata extraction completed in {metadata_time:.1f}s")
    
    # Phase 4: Scan textures (optional)
    textures_found = []
    if scan_textures:
        print("  Scanning for texture files...")
        start_time = time.time()
        
        existing_tex_paths = set()
        if incremental:
            existing_tex_paths = {t['path'] for t in catalog.textures.values() if t.get('repository_id') == repo.id}
        
        for tex_info in scan_textures_in_directory(repo.path, scan_archives=scan_archives):
            if tex_info['path'] in existing_tex_paths:
                continue
            
            tex_id = generate_texture_id(tex_info['path'])
            texture = {
                'id': tex_id,
                'path': tex_info['path'],
                'filename': tex_info['filename'],
                'extension': tex_info['extension'],
                'size_bytes': tex_info['size_bytes'],
                'modified_time': tex_info['modified_time'],
                'archive_path': tex_info['archive_path'],
                'archive_member': tex_info['archive_member'],
                'texture_type': classify_texture_type(tex_info['filename']),
                'repository_id': repo.id,
                'machine_id': machine_id,
            }
            textures_found.append(texture)
            catalog.add_texture(texture)
        
        tex_time = time.time() - start_time
        print(f"  Found {len(textures_found)} new textures in {tex_time:.1f}s")
    
    # Phase 5: Build catalog entries for models
    model_entries = []
    for asset in assets_to_process:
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
            blender_metadata=blender_metadata_map.get(asset.path),
            repository_id=getattr(asset, '_repository_id', None),
            machine_id=getattr(asset, '_machine_id', None),
            relative_path=getattr(asset, '_relative_path', None)
        )
        catalog.add_asset(entry)
        model_entries.append(entry)
    
    # Phase 6: Build asset groups (link models to textures)
    groups_created = 0
    if scan_textures and (model_entries or textures_found):
        print("  Building asset groups...")
        
        # Group by parent folder
        from collections import defaultdict
        folder_models = defaultdict(list)
        folder_textures = defaultdict(list)
        
        for entry in model_entries:
            if entry.archive_path:
                folder = str(Path(entry.archive_path).parent)
            else:
                folder = str(Path(entry.path).parent)
            folder_models[folder].append(entry)
        
        for tex in textures_found:
            if tex['archive_path']:
                folder = str(Path(tex['archive_path']).parent)
            else:
                folder = str(Path(tex['path']).parent)
            folder_textures[folder].append(tex)
        
        # Create groups for folders that have both models and textures, or just models
        all_folders = set(folder_models.keys()) | set(folder_textures.keys())
        for folder in all_folders:
            models_in_folder = folder_models.get(folder, [])
            textures_in_folder = folder_textures.get(folder, [])
            
            if not models_in_folder:
                continue  # Only create groups for folders with models
            
            group_id = generate_group_id(folder)
            
            # Try to get a nice name from the first model
            if models_in_folder:
                group_name = extract_base_name(models_in_folder[0].filename)
            else:
                group_name = Path(folder).name
            
            group = {
                'id': group_id,
                'name': group_name,
                'base_path': folder,
                'model_ids': [m.id for m in models_in_folder],
                'texture_ids': [t['id'] for t in textures_in_folder],
                'repository_id': repo.id,
                'created_at': datetime.now().isoformat()
            }
            catalog.add_asset_group(group)
            groups_created += 1
            
            # Update model entries with group ID
            for model in models_in_folder:
                model.asset_group_id = group_id
                catalog.add_asset(model)  # Re-add to update
            
            # Update textures with group ID
            for tex in textures_in_folder:
                tex['asset_group_id'] = group_id
                catalog.add_texture(tex)  # Re-add to update
        
        print(f"  Created {groups_created} asset groups")
    
    return {'models': len(assets_to_process), 'textures': len(textures_found), 'groups': groups_created}


def index_assets(
    source_path: str = None,
    repository_ids: list = None,
    scan_archives: bool = True,
    extract_blender_metadata: bool = False,
    compute_hashes: bool = True,
    incremental: bool = True,
    available_only: bool = True,
    scan_textures: bool = True
):
    """
    Index 3D model assets from configured repositories.
    
    Args:
        source_path: Legacy single path to scan (creates temp repository)
        repository_ids: List of specific repository IDs to index (None = all enabled)
        scan_archives: Whether to look inside ZIP/RAR files
        extract_blender_metadata: Whether to run Blender to get detailed metadata
        compute_hashes: Whether to compute file hashes for duplicate detection
        incremental: Whether to skip already-indexed files
        available_only: Only index repositories that are currently accessible
        scan_textures: Whether to scan for texture files and build asset groups
    """
    print("=" * 60)
    print("BlenderController Asset Indexer")
    print("=" * 60)
    
    # Ensure directories exist
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Load repository manager
    repo_manager = RepositoryManager()
    if not repo_manager.load():
        print("No repository configuration found. Creating default...")
        from indexer.repository import create_default_config
        create_default_config()
        repo_manager.load()
    
    machine_id = repo_manager.machine_id
    print(f"Machine: {machine_id}")
    
    # Determine which repositories to index
    if source_path:
        # Legacy mode: single path specified
        print(f"\nUsing legacy single-path mode: {source_path}")
        repos_to_index = [Repository(
            id="adhoc",
            name="Ad-hoc Path",
            path=source_path,
            type="local" if not source_path.startswith("\\\\") else "server",
            priority=0
        )]
        repos_to_index[0].is_available = True
    elif repository_ids:
        # Specific repositories requested
        repos_to_index = [repo_manager.get_repository(rid) for rid in repository_ids]
        repos_to_index = [r for r in repos_to_index if r is not None]
    else:
        # All enabled repositories
        repos_to_index = repo_manager.get_enabled_repositories()
    
    if not repos_to_index:
        print("No repositories configured or specified!")
        return None
    
    # Check availability
    print(f"\nChecking {len(repos_to_index)} repositories...")
    for repo in repos_to_index:
        available = repo_manager.check_availability(repo)
        status = "Available" if available else "Unavailable"
        print(f"  [{repo.id}] {repo.name}: {status}")
    
    if available_only:
        repos_to_index = [r for r in repos_to_index if r.is_available]
    
    if not repos_to_index:
        print("\nNo repositories are currently available!")
        return None
    
    print(f"\nIndexing {len(repos_to_index)} repositories:")
    print(f"  Scan archives: {scan_archives}")
    print(f"  Scan textures: {scan_textures}")
    print(f"  Extract Blender metadata: {extract_blender_metadata}")
    print(f"  Compute hashes: {compute_hashes}")
    print(f"  Incremental: {incremental}")
    print("=" * 60)
    
    # Load existing catalog
    catalog = AssetCatalog()
    if catalog.load():
        print(f"\nLoaded existing catalog with {len(catalog.assets)} assets, {len(catalog.textures)} textures")
    else:
        print("\nStarting fresh catalog")
    
    # Index each repository
    totals = {'models': 0, 'textures': 0, 'groups': 0}
    for repo in repos_to_index:
        try:
            result = index_repository(
                repo=repo,
                catalog=catalog,
                machine_id=machine_id,
                scan_archives=scan_archives,
                extract_blender_metadata=extract_blender_metadata,
                compute_hashes=compute_hashes,
                incremental=incremental,
                scan_textures=scan_textures
            )
            totals['models'] += result['models']
            totals['textures'] += result['textures']
            totals['groups'] += result['groups']
        except Exception as e:
            print(f"\n  ERROR indexing {repo.name}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    # Save catalog
    catalog.save()
    
    # Print summary
    print("\n" + "=" * 60)
    print("INDEXING COMPLETE")
    print("=" * 60)
    stats = catalog.get_statistics()
    print(f"Total models: {stats['total_assets']}")
    print(f"Total textures: {stats.get('total_textures', len(catalog.textures))}")
    print(f"Total asset groups: {stats.get('total_groups', len(catalog.asset_groups))}")
    print(f"\nNew this run: {totals['models']} models, {totals['textures']} textures, {totals['groups']} groups")
    print(f"\nBy extension:")
    for ext, count in sorted(stats['by_extension'].items(), key=lambda x: -x[1])[:10]:
        print(f"  {ext}: {count}")
    
    # Repository breakdown
    print(f"\nBy repository:")
    repo_stats = catalog.get_repository_statistics()
    for repo_id, rstats in repo_stats.items():
        print(f"  [{repo_id}]: {rstats['count']} models (machines: {', '.join(rstats['machines'])})")
    
    print(f"\nDuplicates found: {len(catalog.find_duplicates())}")
    
    return catalog


def cmd_index(args):
    """Index command handler"""
    index_assets(
        source_path=args.source if hasattr(args, 'source') and args.source else None,
        repository_ids=args.repos.split(',') if hasattr(args, 'repos') and args.repos else None,
        scan_archives=not args.no_archives,
        extract_blender_metadata=args.blender_metadata,
        compute_hashes=not args.no_hashes,
        incremental=not args.full,
        available_only=not args.force_unavailable,
        scan_textures=not args.no_textures
    )


def cmd_repos(args):
    """Repository management command handler"""
    repo_manager = RepositoryManager()
    repo_manager.load()
    
    if args.action == "list":
        print("Checking repository availability...\n")
        for repo in repo_manager.repositories.values():
            repo_manager.check_availability(repo)
        repo_manager.print_status()
    
    elif args.action == "add":
        if not args.path:
            print("Error: --path is required for adding a repository")
            return
        
        repo_id = args.id or args.path.replace("\\", "_").replace(":", "").replace(" ", "_")[:20]
        is_unc = args.path.startswith("\\\\")
        
        new_repo = Repository(
            id=repo_id,
            name=args.name or f"Repository {repo_id}",
            path=args.path,
            type="server" if is_unc else "local",
            priority=args.priority or 50,
            enabled=True,
            description=args.description or ""
        )
        
        if repo_manager.add_repository(new_repo):
            print(f"Added repository: {repo_id}")
            print(f"  Path: {args.path}")
            print(f"  Type: {new_repo.type}")
        else:
            print(f"Failed to add repository (ID may already exist)")
    
    elif args.action == "remove":
        if not args.id:
            print("Error: --id is required for removing a repository")
            return
        
        if repo_manager.remove_repository(args.id):
            print(f"Removed repository: {args.id}")
        else:
            print(f"Repository not found: {args.id}")
    
    elif args.action == "enable":
        if not args.id:
            print("Error: --id is required")
            return
        repo = repo_manager.get_repository(args.id)
        if repo:
            repo.enabled = True
            repo_manager.save()
            print(f"Enabled repository: {args.id}")
        else:
            print(f"Repository not found: {args.id}")
    
    elif args.action == "disable":
        if not args.id:
            print("Error: --id is required")
            return
        repo = repo_manager.get_repository(args.id)
        if repo:
            repo.enabled = False
            repo_manager.save()
            print(f"Disabled repository: {args.id}")
        else:
            print(f"Repository not found: {args.id}")


def cmd_status(args):
    """Show catalog and repository status"""
    from indexer.catalog import AssetCatalog
    
    repo_manager = RepositoryManager()
    repo_manager.load()
    
    print("=" * 60)
    print("BlenderController Status")
    print("=" * 60)
    print(f"Machine: {repo_manager.machine_id}")
    
    # Check repositories
    print("\nRepositories:")
    for repo in repo_manager.repositories.values():
        repo_manager.check_availability(repo)
        status = "[OK]" if repo.is_available else "[--]"
        enabled = "" if repo.enabled else " (disabled)"
        print(f"  {status} [{repo.id}] {repo.name}{enabled}")
        print(f"      {repo.path}")
    
    # Load catalog
    catalog = AssetCatalog()
    if catalog.load():
        print(f"\nCatalog:")
        print(f"  Models: {len(catalog.assets)}")
        print(f"  Textures: {len(catalog.textures)}")
        print(f"  Asset Groups: {len(catalog.asset_groups)}")
        
        repo_stats = catalog.get_repository_statistics()
        if repo_stats:
            print("\nModels by repository:")
            for repo_id, stats in repo_stats.items():
                machines = ', '.join(stats['machines']) if stats['machines'] else 'unknown'
                print(f"  [{repo_id}]: {stats['count']} models (indexed on: {machines})")
        
        # Show asset group summary
        if catalog.asset_groups:
            print(f"\nAsset Groups (models + textures linked):")
            groups_with_textures = sum(1 for g in catalog.asset_groups.values() if g.get('texture_ids'))
            print(f"  {groups_with_textures} groups have textures linked")
    else:
        print("\nCatalog: Not yet created")


def main():
    parser = argparse.ArgumentParser(
        description="BlenderController Asset Indexer - Multi-repository support",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_indexer.py                     # Index all enabled repositories
  python run_indexer.py --repos local-dev   # Index specific repository
  python run_indexer.py repos list          # List all repositories
  python run_indexer.py repos add --path C:\\Models --name "Local Models"
  python run_indexer.py status              # Show current status
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Index command (default)
    index_parser = subparsers.add_parser("index", help="Index assets from repositories")
    index_parser.add_argument("--source", "-s", help="Legacy: single source directory to scan")
    index_parser.add_argument("--repos", "-r", help="Comma-separated list of repository IDs to index")
    index_parser.add_argument("--no-archives", action="store_true", help="Skip scanning inside archives")
    index_parser.add_argument("--no-textures", action="store_true", help="Skip scanning for texture files")
    index_parser.add_argument("--blender-metadata", "-b", action="store_true", help="Extract detailed metadata using Blender")
    index_parser.add_argument("--no-hashes", action="store_true", help="Skip computing file hashes")
    index_parser.add_argument("--full", "-f", action="store_true", help="Full re-index (not incremental)")
    index_parser.add_argument("--force-unavailable", action="store_true", help="Try to index even unavailable repos")
    index_parser.set_defaults(func=cmd_index)
    
    # Repository management command
    repos_parser = subparsers.add_parser("repos", help="Manage repositories")
    repos_parser.add_argument("action", choices=["list", "add", "remove", "enable", "disable"], 
                              help="Repository action")
    repos_parser.add_argument("--id", help="Repository ID")
    repos_parser.add_argument("--path", help="Repository path (for add)")
    repos_parser.add_argument("--name", help="Repository display name (for add)")
    repos_parser.add_argument("--priority", type=int, help="Priority (higher = preferred)")
    repos_parser.add_argument("--description", help="Repository description")
    repos_parser.set_defaults(func=cmd_repos)
    
    # Status command
    status_parser = subparsers.add_parser("status", help="Show status of repositories and catalog")
    status_parser.set_defaults(func=cmd_status)
    
    args = parser.parse_args()
    
    # Default to index command if no subcommand specified
    if args.command is None:
        # Add default values for index command
        args.source = None
        args.repos = None
        args.no_archives = False
        args.no_textures = False
        args.blender_metadata = False
        args.no_hashes = False
        args.full = False
        args.force_unavailable = False
        cmd_index(args)
    else:
        args.func(args)


if __name__ == "__main__":
    main()



