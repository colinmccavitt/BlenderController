"""
Repository Manager - handles multiple model repositories across machines and locations
Supports local and server-based repositories with availability checking
"""
import json
import os
import socket
import platform
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime


@dataclass
class Repository:
    """Represents a model repository location"""
    id: str                      # Unique identifier
    name: str                    # Human-readable name
    path: str                    # File path (local or UNC)
    type: str                    # 'local' or 'server'
    priority: int = 50           # Higher = preferred when duplicates exist
    enabled: bool = True         # Whether to include in indexing
    description: str = ""        # Optional description
    
    # Runtime state (not persisted)
    is_available: bool = field(default=False, repr=False)
    last_checked: Optional[datetime] = field(default=None, repr=False)
    
    def to_dict(self) -> dict:
        """Convert to dict for JSON serialization (excludes runtime state)"""
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "type": self.type,
            "priority": self.priority,
            "enabled": self.enabled,
            "description": self.description
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Repository':
        return cls(
            id=data["id"],
            name=data["name"],
            path=data["path"],
            type=data.get("type", "local"),
            priority=data.get("priority", 50),
            enabled=data.get("enabled", True),
            description=data.get("description", "")
        )


class RepositoryManager:
    """
    Manages multiple model repositories across different machines and locations.
    Handles availability checking for server-based repositories.
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        from config import DATA_DIR
        
        self.config_path = config_path or (DATA_DIR / "repositories.json")
        self.repositories: dict[str, Repository] = {}
        self.settings = {
            "prefer_local_when_available": True,
            "check_server_timeout_seconds": 5,
            "sync_on_startup": False
        }
        self._machine_id = self._get_machine_id()
    
    @staticmethod
    def _get_machine_id() -> str:
        """Get a unique identifier for the current machine"""
        return socket.gethostname().lower()
    
    @property
    def machine_id(self) -> str:
        """Current machine identifier"""
        return self._machine_id
    
    def load(self) -> bool:
        """Load repository configuration from disk"""
        if not self.config_path.exists():
            return False
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.settings = data.get("settings", self.settings)
            self.repositories = {
                r["id"]: Repository.from_dict(r)
                for r in data.get("repositories", [])
            }
            return True
        except Exception as e:
            print(f"Error loading repository config: {e}")
            return False
    
    def save(self):
        """Save repository configuration to disk"""
        data = {
            "version": "1.0",
            "repositories": [r.to_dict() for r in self.repositories.values()],
            "settings": self.settings
        }
        
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    def add_repository(self, repo: Repository) -> bool:
        """Add a new repository"""
        if repo.id in self.repositories:
            print(f"Repository '{repo.id}' already exists")
            return False
        
        self.repositories[repo.id] = repo
        self.save()
        return True
    
    def remove_repository(self, repo_id: str) -> bool:
        """Remove a repository by ID"""
        if repo_id in self.repositories:
            del self.repositories[repo_id]
            self.save()
            return True
        return False
    
    def get_repository(self, repo_id: str) -> Optional[Repository]:
        """Get a repository by ID"""
        return self.repositories.get(repo_id)
    
    def check_availability(self, repo: Repository, timeout: Optional[int] = None) -> bool:
        """
        Check if a repository is currently accessible.
        
        For local paths, checks if the directory exists.
        For UNC paths, attempts to connect with timeout.
        """
        timeout = timeout or self.settings.get("check_server_timeout_seconds", 5)
        path = Path(repo.path)
        
        try:
            if repo.type == "local":
                # Local path - just check existence
                available = path.exists() and path.is_dir()
            else:
                # Server/UNC path - check with timeout
                available = self._check_unc_path(repo.path, timeout)
            
            repo.is_available = available
            repo.last_checked = datetime.now()
            return available
            
        except Exception as e:
            print(f"Error checking availability for '{repo.name}': {e}")
            repo.is_available = False
            repo.last_checked = datetime.now()
            return False
    
    def _check_unc_path(self, unc_path: str, timeout: int) -> bool:
        """Check if a UNC path is accessible"""
        # Extract server name from UNC path
        # Format: \\server\share\path
        if not unc_path.startswith("\\\\"):
            # Not a UNC path, treat as local
            return Path(unc_path).exists()
        
        parts = unc_path.replace("\\\\", "").split("\\")
        if not parts:
            return False
        
        server = parts[0]
        
        # First, try to ping/connect to the server
        try:
            # Try to resolve and connect
            socket.setdefaulttimeout(timeout)
            socket.gethostbyname(server)
            
            # Then check if the path actually exists
            return Path(unc_path).exists()
            
        except (socket.timeout, socket.gaierror, OSError):
            return False
        finally:
            socket.setdefaulttimeout(None)
    
    def get_available_repositories(self, check_now: bool = True) -> list[Repository]:
        """
        Get list of repositories that are currently available.
        
        Args:
            check_now: If True, re-check availability; if False, use cached state
        """
        available = []
        
        for repo in self.repositories.values():
            if not repo.enabled:
                continue
            
            if check_now:
                self.check_availability(repo)
            
            if repo.is_available:
                available.append(repo)
        
        # Sort by priority (higher first)
        available.sort(key=lambda r: r.priority, reverse=True)
        return available
    
    def get_enabled_repositories(self) -> list[Repository]:
        """Get all enabled repositories (regardless of availability)"""
        repos = [r for r in self.repositories.values() if r.enabled]
        repos.sort(key=lambda r: r.priority, reverse=True)
        return repos
    
    def print_status(self):
        """Print status of all repositories"""
        print(f"\nMachine ID: {self.machine_id}")
        print(f"Platform: {platform.system()} {platform.release()}")
        print("\nRepositories:")
        print("-" * 70)
        
        for repo in self.repositories.values():
            status = "Available" if repo.is_available else "Unavailable"
            enabled = "enabled" if repo.enabled else "disabled"
            print(f"  [{repo.id}] {repo.name}")
            print(f"      Path: {repo.path}")
            print(f"      Type: {repo.type}, Priority: {repo.priority}, {enabled}")
            print(f"      Status: {status}")
            if repo.last_checked:
                print(f"      Last checked: {repo.last_checked.strftime('%Y-%m-%d %H:%M:%S')}")
            print()


def create_default_config():
    """Create a default repositories.json if none exists"""
    from config import DATA_DIR, MODELS_SOURCE_PATH
    
    config_path = DATA_DIR / "repositories.json"
    if config_path.exists():
        print("Repository config already exists")
        return
    
    # Determine if current source is local or server
    is_unc = MODELS_SOURCE_PATH.startswith("\\\\")
    
    default_repos = [
        {
            "id": "primary",
            "name": "Primary Models Repository",
            "path": MODELS_SOURCE_PATH,
            "type": "server" if is_unc else "local",
            "priority": 100,
            "enabled": True,
            "description": "Migrated from original config"
        }
    ]
    
    config = {
        "version": "1.0",
        "repositories": default_repos,
        "settings": {
            "prefer_local_when_available": True,
            "check_server_timeout_seconds": 5,
            "sync_on_startup": False
        }
    }
    
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)
    
    print(f"Created default repository config at {config_path}")


if __name__ == "__main__":
    # Test repository manager
    manager = RepositoryManager()
    
    if not manager.load():
        print("No repository config found, creating default...")
        create_default_config()
        manager.load()
    
    print("Checking repository availability...")
    for repo in manager.repositories.values():
        print(f"  Checking {repo.name}...", end=" ")
        available = manager.check_availability(repo)
        print("Available" if available else "Not available")
    
    manager.print_status()

