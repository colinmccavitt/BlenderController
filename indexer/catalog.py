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
    
    # Indexing info
    indexed_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AssetEntry':
        return cls(**data)


class AssetCatalog:
    """
    Manages the asset catalog JSON database.
    Supports incremental updates and searching.
    """
    
    def __init__(self, catalog_path: Optional[Path] = None):
        self.catalog_path = catalog_path or CATALOG_FILE
        self.assets: dict[str, AssetEntry] = {}
        self.metadata = {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "source_path": "",
            "total_assets": 0,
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
            return True
        except Exception as e:
            print(f"Error loading catalog: {e}")
            return False
    
    def save(self):
        """Save catalog to disk"""
        self.metadata["updated_at"] = datetime.now().isoformat()
        self.metadata["total_assets"] = len(self.assets)
        self._update_statistics()
        
        data = {
            "metadata": self.metadata,
            "assets": {k: v.to_dict() for k, v in self.assets.items()}
        }
        
        # Write to temp file first, then rename (atomic)
        temp_path = self.catalog_path.with_suffix('.tmp')
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, default=str)
        
        temp_path.replace(self.catalog_path)
        print(f"Saved catalog with {len(self.assets)} assets to {self.catalog_path}")
    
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



