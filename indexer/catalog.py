"""
Asset Catalog - JSON database for indexed 3D models
"""
import json
import os
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional
from collections import defaultdict

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import DATA_DIR, CATALOG_FILE


@dataclass
class AssetEntry:
    """Complete entry for an indexed asset"""
    # Identity
    id: str                            # Unique ID (hash of path)
    path: str                          # Full path to file
    filename: str                      # Just the filename
    extension: str                     # File extension
    
    # File info
    size_bytes: int
    modified_time: str                 # ISO format
    file_hash: Optional[str] = None    # Content hash for duplicates
    
    # Archive info
    archive_path: Optional[str] = None
    archive_member: Optional[str] = None
    
    # Categorization
    categories: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    
    # Blender-extracted metadata
    blender_metadata: Optional[dict] = None
    
    # Thumbnail
    thumbnail_path: Optional[str] = None
    
    # Repository tracking
    repository_id: Optional[str] = None    # Which repository this came from
    machine_id: Optional[str] = None       # Machine where it was indexed
    relative_path: Optional[str] = None    # Path relative to repository root
    
    # Asset grouping (links to textures)
    asset_group_id: Optional[str] = None   # Group with related textures
    
    # Indexing info
    indexed_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AssetEntry':
        # Handle missing fields for backward compatibility
        if 'asset_group_id' not in data:
            data['asset_group_id'] = None
        return cls(**data)


class AssetCatalog:
    """
    Manages the asset catalog JSON database.
    Supports incremental updates, searching, and texture relationships.
    """
    
    def __init__(self, catalog_path: Optional[Path] = None):
        self.catalog_path = catalog_path or CATALOG_FILE
        self.assets: dict[str, AssetEntry] = {}
        self.textures: dict[str, dict] = {}         # Texture files
        self.asset_groups: dict[str, dict] = {}     # Model + texture groups
        self.metadata = {
            "version": "1.1",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "source_path": "",
            "total_assets": 0,
            "total_textures": 0,
            "total_groups": 0,
            "by_extension": {},
            "by_category": {},
            "duplicates_count": 0
        }
        
        # Ensure data directory exists
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    def load(self) -> bool:
        """Load catalog from disk. Returns True if loaded successfully."""
        if not self.catalog_path.exists():
            return False
        
        try:
            with open(self.catalog_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.metadata = data.get("metadata", self.metadata)
            self.assets = {
                k: AssetEntry.from_dict(v) 
                for k, v in data.get("assets", {}).items()
            }
            self.textures = data.get("textures", {})
            self.asset_groups = data.get("asset_groups", {})
            return True
        except Exception as e:
            print(f"Error loading catalog: {e}")
            return False
    
    def save(self):
        """Save catalog to disk"""
        self.metadata["updated_at"] = datetime.now().isoformat()
        self.metadata["total_assets"] = len(self.assets)
        self.metadata["total_textures"] = len(self.textures)
        self.metadata["total_groups"] = len(self.asset_groups)
        self._update_statistics()
        
        data = {
            "metadata": self.metadata,
            "assets": {k: v.to_dict() for k, v in self.assets.items()},
            "textures": self.textures,
            "asset_groups": self.asset_groups
        }
        
        # Write to temp file first, then rename (atomic)
        temp_path = self.catalog_path.with_suffix('.tmp')
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, default=str)
        
        temp_path.replace(self.catalog_path)
        print(f"Saved catalog with {len(self.assets)} assets, {len(self.textures)} textures, {len(self.asset_groups)} groups")
    
    def _update_statistics(self):
        """Update metadata statistics"""
        by_ext = defaultdict(int)
        by_cat = defaultdict(int)
        
        for asset in self.assets.values():
            by_ext[asset.extension] += 1
            for cat in asset.categories:
                by_cat[cat] += 1
        
        self.metadata["by_extension"] = dict(by_ext)
        self.metadata["by_category"] = dict(by_cat)
    
    def add_asset(self, entry: AssetEntry):
        """Add or update an asset entry"""
        self.assets[entry.id] = entry
    
    def get_asset(self, asset_id: str) -> Optional[AssetEntry]:
        """Get an asset by ID"""
        return self.assets.get(asset_id)
    
    def remove_asset(self, asset_id: str) -> bool:
        """Remove an asset. Returns True if it existed."""
        if asset_id in self.assets:
            del self.assets[asset_id]
            return True
        return False
    
    def search(self, query: str, filters: Optional[dict] = None) -> list[AssetEntry]:
        """
        Search assets by query string.
        
        Args:
            query: Search string (matched against filename, path, categories)
            filters: Optional dict with keys like 'extension', 'category', 'min_size', 'max_size'
        
        Returns:
            List of matching AssetEntry objects
        """
        query_lower = query.lower()
        results = []
        
        for asset in self.assets.values():
            # Text search
            if query_lower:
                searchable = f"{asset.filename} {asset.path} {' '.join(asset.categories)} {' '.join(asset.tags)}".lower()
                if query_lower not in searchable:
                    continue
            
            # Apply filters
            if filters:
                if 'extension' in filters and asset.extension != filters['extension']:
                    continue
                if 'category' in filters and filters['category'] not in asset.categories:
                    continue
                if 'min_size' in filters and asset.size_bytes < filters['min_size']:
                    continue
                if 'max_size' in filters and asset.size_bytes > filters['max_size']:
                    continue
            
            results.append(asset)
        
        return results
    
    def find_duplicates(self) -> dict[str, list[AssetEntry]]:
        """
        Find duplicate assets based on file hash.
        
        Returns:
            Dict mapping hash to list of duplicate AssetEntry objects
        """
        by_hash = defaultdict(list)
        
        for asset in self.assets.values():
            if asset.file_hash:
                by_hash[asset.file_hash].append(asset)
        
        return {h: assets for h, assets in by_hash.items() if len(assets) > 1}
    
    def get_all_categories(self) -> list[str]:
        """Get list of all unique categories"""
        categories = set()
        for asset in self.assets.values():
            categories.update(asset.categories)
        return sorted(categories)
    
    def get_all_extensions(self) -> list[str]:
        """Get list of all unique extensions"""
        extensions = set()
        for asset in self.assets.values():
            extensions.add(asset.extension)
        return sorted(extensions)
    
    def get_statistics(self) -> dict:
        """Get catalog statistics"""
        return {
            **self.metadata,
            "duplicates": len(self.find_duplicates())
        }
    
    def get_assets_by_repository(self, repository_id: str) -> list[AssetEntry]:
        """Get all assets from a specific repository"""
        return [a for a in self.assets.values() if a.repository_id == repository_id]
    
    def get_assets_by_machine(self, machine_id: str) -> list[AssetEntry]:
        """Get all assets indexed from a specific machine"""
        return [a for a in self.assets.values() if a.machine_id == machine_id]
    
    def remove_repository_assets(self, repository_id: str) -> int:
        """Remove all assets from a specific repository. Returns count removed."""
        to_remove = [aid for aid, a in self.assets.items() if a.repository_id == repository_id]
        for aid in to_remove:
            del self.assets[aid]
        return len(to_remove)
    
    def get_repository_statistics(self) -> dict:
        """Get statistics grouped by repository"""
        by_repo = {}
        for asset in self.assets.values():
            repo_id = asset.repository_id or "unknown"
            if repo_id not in by_repo:
                by_repo[repo_id] = {"count": 0, "by_extension": {}, "machines": set()}
            by_repo[repo_id]["count"] += 1
            ext = asset.extension
            by_repo[repo_id]["by_extension"][ext] = by_repo[repo_id]["by_extension"].get(ext, 0) + 1
            if asset.machine_id:
                by_repo[repo_id]["machines"].add(asset.machine_id)
        
        # Convert sets to lists for JSON serialization
        for repo_id in by_repo:
            by_repo[repo_id]["machines"] = list(by_repo[repo_id]["machines"])
        
        return by_repo
    
    # =========================================================================
    # Texture and Asset Group Methods
    # =========================================================================
    
    def add_texture(self, texture: dict):
        """Add or update a texture entry"""
        self.textures[texture['id']] = texture
    
    def get_texture(self, texture_id: str) -> Optional[dict]:
        """Get a texture by ID"""
        return self.textures.get(texture_id)
    
    def add_asset_group(self, group: dict):
        """Add or update an asset group"""
        self.asset_groups[group['id']] = group
    
    def get_asset_group(self, group_id: str) -> Optional[dict]:
        """Get an asset group by ID"""
        return self.asset_groups.get(group_id)
    
    def get_model_with_textures(self, asset_id: str) -> dict:
        """
        Get a model along with its related textures.
        
        Returns:
            Dict with 'model', 'textures', and 'group' keys
        """
        model = self.get_asset(asset_id)
        if not model:
            return {'model': None, 'textures': [], 'group': None}
        
        group = None
        textures = []
        
        if model.asset_group_id:
            group = self.get_asset_group(model.asset_group_id)
            if group:
                textures = [
                    self.get_texture(tid) 
                    for tid in group.get('texture_ids', [])
                    if self.get_texture(tid)
                ]
        
        return {
            'model': model,
            'textures': textures,
            'group': group
        }
    
    def get_group_contents(self, group_id: str) -> dict:
        """
        Get all models and textures in an asset group.
        
        Returns:
            Dict with 'group', 'models', and 'textures' keys
        """
        group = self.get_asset_group(group_id)
        if not group:
            return {'group': None, 'models': [], 'textures': []}
        
        models = [
            self.get_asset(mid) 
            for mid in group.get('model_ids', [])
            if self.get_asset(mid)
        ]
        
        textures = [
            self.get_texture(tid) 
            for tid in group.get('texture_ids', [])
            if self.get_texture(tid)
        ]
        
        return {
            'group': group,
            'models': models,
            'textures': textures
        }
    
    def get_textures_by_type(self, texture_type: str) -> list[dict]:
        """Get all textures of a specific type (diffuse, normal, etc.)"""
        return [t for t in self.textures.values() if t.get('texture_type') == texture_type]
    
    def remove_repository_textures(self, repository_id: str) -> int:
        """Remove all textures from a specific repository. Returns count removed."""
        to_remove = [tid for tid, t in self.textures.items() if t.get('repository_id') == repository_id]
        for tid in to_remove:
            del self.textures[tid]
        return len(to_remove)
    
    def remove_repository_groups(self, repository_id: str) -> int:
        """Remove all asset groups from a specific repository. Returns count removed."""
        to_remove = [gid for gid, g in self.asset_groups.items() if g.get('repository_id') == repository_id]
        for gid in to_remove:
            del self.asset_groups[gid]
        return len(to_remove)


def generate_asset_id(path: str) -> str:
    """Generate a unique ID for an asset based on its path"""
    import hashlib
    return hashlib.md5(path.encode()).hexdigest()[:12]


if __name__ == "__main__":
    # Test catalog
    catalog = AssetCatalog()
    
    if catalog.load():
        print(f"Loaded {len(catalog.assets)} assets")
        print(f"Statistics: {catalog.get_statistics()}")
    else:
        print("No existing catalog found")



