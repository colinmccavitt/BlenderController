"""
File hashing utilities for duplicate detection
Uses xxhash for speed with fallback to SHA256
"""
import hashlib
import os
import zipfile
from pathlib import Path
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import xxhash
    HAS_XXHASH = True
except ImportError:
    HAS_XXHASH = False

try:
    import rarfile
    HAS_RARFILE = True
except ImportError:
    HAS_RARFILE = False


# Buffer size for reading files (64KB)
BUFFER_SIZE = 65536


def compute_file_hash(filepath: str, archive_member: Optional[str] = None) -> Optional[str]:
    """
    Compute a hash of a file for duplicate detection.
    
    Args:
        filepath: Path to the file (or archive if archive_member is set)
        archive_member: If set, extract and hash this member from the archive
        
    Returns:
        Hex string of the hash, or None if file couldn't be read
    """
    try:
        if archive_member:
            return _hash_archive_member(filepath, archive_member)
        else:
            return _hash_regular_file(filepath)
    except Exception as e:
        print(f"  Warning: Could not hash {filepath}: {e}")
        return None


def _hash_regular_file(filepath: str) -> Optional[str]:
    """Hash a regular file on disk"""
    if HAS_XXHASH:
        hasher = xxhash.xxh64()
    else:
        hasher = hashlib.sha256()
    
    with open(filepath, 'rb') as f:
        while True:
            data = f.read(BUFFER_SIZE)
            if not data:
                break
            hasher.update(data)
    
    return hasher.hexdigest()


def _hash_archive_member(archive_path: str, member: str) -> Optional[str]:
    """Hash a file inside an archive"""
    ext = Path(archive_path).suffix.lower()
    
    if HAS_XXHASH:
        hasher = xxhash.xxh64()
    else:
        hasher = hashlib.sha256()
    
    if ext == '.zip':
        with zipfile.ZipFile(archive_path, 'r') as zf:
            with zf.open(member) as f:
                while True:
                    data = f.read(BUFFER_SIZE)
                    if not data:
                        break
                    hasher.update(data)
    
    elif ext == '.rar' and HAS_RARFILE:
        with rarfile.RarFile(archive_path, 'r') as rf:
            with rf.open(member) as f:
                while True:
                    data = f.read(BUFFER_SIZE)
                    if not data:
                        break
                    hasher.update(data)
    
    else:
        return None
    
    return hasher.hexdigest()


def compute_hashes_parallel(assets: list, num_workers: int = 4) -> dict:
    """
    Compute hashes for multiple assets in parallel.
    
    Args:
        assets: List of ScannedAsset objects
        num_workers: Number of parallel workers
        
    Returns:
        Dict mapping asset path to hash
    """
    results = {}
    
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = {}
        for asset in assets:
            future = executor.submit(
                compute_file_hash,
                asset.archive_path or asset.path,
                asset.archive_member
            )
            futures[future] = asset.path
        
        for future in as_completed(futures):
            path = futures[future]
            try:
                results[path] = future.result()
            except Exception as e:
                print(f"  Hash failed for {path}: {e}")
                results[path] = None
    
    return results


def find_duplicates(hash_dict: dict) -> dict:
    """
    Find duplicate files based on their hashes.
    
    Args:
        hash_dict: Dict mapping path to hash
        
    Returns:
        Dict mapping hash to list of paths with that hash (only includes duplicates)
    """
    # Group by hash
    by_hash = {}
    for path, file_hash in hash_dict.items():
        if file_hash is None:
            continue
        if file_hash not in by_hash:
            by_hash[file_hash] = []
        by_hash[file_hash].append(path)
    
    # Filter to only duplicates
    return {h: paths for h, paths in by_hash.items() if len(paths) > 1}


if __name__ == "__main__":
    # Test hashing
    import sys
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        print(f"Hashing: {filepath}")
        result = compute_file_hash(filepath)
        print(f"Hash: {result}")
    else:
        print("Usage: python hasher.py <filepath>")



