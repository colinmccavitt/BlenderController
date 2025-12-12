"""
Directory scanner for 3D model files
Handles regular files and inspects archives (ZIP, RAR, 7z)
"""
import os
import zipfile
import tempfile
import shutil
from pathlib import Path
from dataclasses import dataclass, field
from typing import Iterator, Optional
from datetime import datetime

try:
    import rarfile
    HAS_RARFILE = True
except ImportError:
    HAS_RARFILE = False

try:
    import py7zr
    HAS_PY7ZR = True
except ImportError:
    HAS_PY7ZR = False

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import MODEL_EXTENSIONS, ARCHIVE_EXTENSIONS, MAX_FILE_SIZE_MB


@dataclass
class ScannedAsset:
    """Represents a discovered 3D model file"""
    path: str                          # Full path to file
    filename: str                      # Just the filename
    extension: str                     # File extension (lowercase)
    size_bytes: int                    # File size
    modified_time: datetime            # Last modified time
    
    # Archive info (if file is inside an archive)
    archive_path: Optional[str] = None # Path to containing archive
    archive_member: Optional[str] = None  # Path within archive
    
    # Categorization from folder structure
    categories: list = field(default_factory=list)
    
    @property
    def is_archived(self) -> bool:
        return self.archive_path is not None
    
    @property
    def display_path(self) -> str:
        if self.is_archived:
            return f"{self.archive_path} → {self.archive_member}"
        return self.path


def extract_categories(filepath: str, base_path: str) -> list[str]:
    """Extract category tags from folder structure"""
    rel_path = os.path.relpath(filepath, base_path)
    parts = Path(rel_path).parts[:-1]  # Exclude filename
    return list(parts)


def scan_archive_zip(archive_path: str, base_path: str) -> Iterator[ScannedAsset]:
    """Scan inside a ZIP archive for model files"""
    try:
        with zipfile.ZipFile(archive_path, 'r') as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                ext = Path(info.filename).suffix.lower()
                if ext in MODEL_EXTENSIONS:
                    # Get modification time
                    mod_time = datetime(*info.date_time)
                    
                    yield ScannedAsset(
                        path=f"{archive_path}::{info.filename}",
                        filename=Path(info.filename).name,
                        extension=ext,
                        size_bytes=info.file_size,
                        modified_time=mod_time,
                        archive_path=archive_path,
                        archive_member=info.filename,
                        categories=extract_categories(archive_path, base_path)
                    )
    except (zipfile.BadZipFile, Exception) as e:
        print(f"  Warning: Could not read ZIP {archive_path}: {e}")


def scan_archive_rar(archive_path: str, base_path: str) -> Iterator[ScannedAsset]:
    """Scan inside a RAR archive for model files"""
    if not HAS_RARFILE:
        print(f"  Warning: rarfile not installed, skipping {archive_path}")
        return
    
    try:
        with rarfile.RarFile(archive_path, 'r') as rf:
            for info in rf.infolist():
                if info.is_dir():
                    continue
                ext = Path(info.filename).suffix.lower()
                if ext in MODEL_EXTENSIONS:
                    mod_time = info.mtime if info.mtime else datetime.now()
                    
                    yield ScannedAsset(
                        path=f"{archive_path}::{info.filename}",
                        filename=Path(info.filename).name,
                        extension=ext,
                        size_bytes=info.file_size,
                        modified_time=mod_time,
                        archive_path=archive_path,
                        archive_member=info.filename,
                        categories=extract_categories(archive_path, base_path)
                    )
    except Exception as e:
        print(f"  Warning: Could not read RAR {archive_path}: {e}")


def scan_archive_7z(archive_path: str, base_path: str) -> Iterator[ScannedAsset]:
    """Scan inside a 7z archive for model files"""
    if not HAS_PY7ZR:
        print(f"  Warning: py7zr not installed, skipping {archive_path}")
        return
    
    try:
        with py7zr.SevenZipFile(archive_path, 'r') as szf:
            for name, info in szf.archiveinfo().files.items() if hasattr(szf.archiveinfo(), 'files') else []:
                ext = Path(name).suffix.lower()
                if ext in MODEL_EXTENSIONS:
                    yield ScannedAsset(
                        path=f"{archive_path}::{name}",
                        filename=Path(name).name,
                        extension=ext,
                        size_bytes=0,  # 7z doesn't easily expose this
                        modified_time=datetime.now(),
                        archive_path=archive_path,
                        archive_member=name,
                        categories=extract_categories(archive_path, base_path)
                    )
    except Exception as e:
        print(f"  Warning: Could not read 7z {archive_path}: {e}")


def scan_directory(base_path: str, scan_archives: bool = True) -> Iterator[ScannedAsset]:
    """
    Recursively scan a directory for 3D model files.
    
    Args:
        base_path: Root directory to scan
        scan_archives: Whether to look inside ZIP/RAR/7z files
        
    Yields:
        ScannedAsset for each discovered model file
    """
    base_path = str(base_path)
    max_size = MAX_FILE_SIZE_MB * 1024 * 1024
    
    for root, dirs, files in os.walk(base_path):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for filename in files:
            filepath = os.path.join(root, filename)
            ext = Path(filename).suffix.lower()
            
            try:
                stat = os.stat(filepath)
                size = stat.st_size
                mod_time = datetime.fromtimestamp(stat.st_mtime)
            except (OSError, IOError) as e:
                print(f"  Warning: Could not stat {filepath}: {e}")
                continue
            
            # Skip files that are too large
            if size > max_size:
                print(f"  Skipping large file ({size / 1024 / 1024:.1f}MB): {filename}")
                continue
            
            # Check if it's a model file
            if ext in MODEL_EXTENSIONS:
                yield ScannedAsset(
                    path=filepath,
                    filename=filename,
                    extension=ext,
                    size_bytes=size,
                    modified_time=mod_time,
                    categories=extract_categories(filepath, base_path)
                )
            
            # Check if it's an archive to inspect
            elif scan_archives and ext in ARCHIVE_EXTENSIONS:
                if ext == '.zip':
                    yield from scan_archive_zip(filepath, base_path)
                elif ext == '.rar':
                    yield from scan_archive_rar(filepath, base_path)
                elif ext == '.7z':
                    yield from scan_archive_7z(filepath, base_path)


if __name__ == "__main__":
    # Test scanner
    from config import MODELS_SOURCE_PATH
    
    print(f"Scanning: {MODELS_SOURCE_PATH}")
    count = 0
    for asset in scan_directory(MODELS_SOURCE_PATH):
        print(f"  {asset.extension}: {asset.filename}")
        if asset.is_archived:
            print(f"    (in archive: {asset.archive_path})")
        count += 1
        if count >= 20:
            print("  ... (stopping after 20 for test)")
            break
    print(f"\nFound {count}+ assets")



