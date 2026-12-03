# -*- coding: utf-8 -*-
"""
Warehouse Manager - Auto Backup System
Automated encrypted backups with scheduling
"""

import logging
import os
import shutil
import sqlite3
import json
import gzip
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict

_log = logging.getLogger(__name__)
import threading
import time

# Paths
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "warehouse.db"
BACKUP_DIR = BASE_DIR / "backups"
BACKUP_DIR.mkdir(exist_ok=True)

# Import encryption
try:
    from utils.encryption import encrypt, decrypt
    ENCRYPTION_AVAILABLE = True
except ImportError:
    ENCRYPTION_AVAILABLE = False


class BackupManager:
    MAX_BACKUPS = 5

    def __init__(self, db_path: str = None):
        self.backup_dir = BACKUP_DIR
        self.db_path = Path(db_path) if db_path else DB_PATH
        self.config_file = BACKUP_DIR / "backup_config.json"
        self.scheduler_thread = None
        self.running = False
        self.load_config()
    
    def load_config(self):
        """Load backup configuration"""
        default_config = {
            "enabled": True,
            "interval_hours": 24,
            "keep_days": 30,
            "compress": True,
            "encrypt": True,
            "last_backup": None,
            "backup_count": 0
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    self.config = {**default_config, **json.load(f)}
            except Exception as e:
                _log.warning("Could not load backup config, using defaults: %s", e)
                self.config = default_config
        else:
            self.config = default_config
            self.save_config()
    
    def save_config(self):
        """Save backup configuration"""
        with open(self.config_file, 'w') as f:
            json.dump(self.config, f, indent=2)
    
    def create_backup(self, manual: bool = False) -> Dict:
        """Create a new backup"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"backup_{timestamp}"
            
            # Create backup directory
            backup_path = self.backup_dir / backup_name
            backup_path.mkdir(exist_ok=True)
            
            # Copy database
            db_backup = backup_path / "warehouse.db"
            shutil.copy2(self.db_path, db_backup)
            
            # Get database stats
            conn = sqlite3.connect(str(db_backup))
            cursor = conn.cursor()
            
            stats = {}
            for table in ['customers', 'products', 'serials', 'quotations', 'users', 'messages']:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    stats[table] = cursor.fetchone()[0]
                except Exception as e:
                    _log.warning("backup stats: could not count %s: %s", table, e)
                    stats[table] = 0
            
            conn.close()
            
            # Create metadata
            metadata = {
                "timestamp": timestamp,
                "created_at": datetime.now().isoformat(),
                "manual": manual,
                "stats": stats,
                "size_bytes": db_backup.stat().st_size,
                "compressed": False,
                "encrypted": False
            }
            
            # Compress if enabled
            if self.config.get("compress", True):
                compressed_path = backup_path / "warehouse.db.gz"
                with open(db_backup, 'rb') as f_in:
                    with gzip.open(compressed_path, 'wb') as f_out:
                        f_out.writelines(f_in)
                db_backup.unlink()  # Remove uncompressed
                metadata["compressed"] = True
                metadata["size_bytes"] = compressed_path.stat().st_size
            
            # Encrypt if enabled and available
            if self.config.get("encrypt", True) and ENCRYPTION_AVAILABLE:
                file_to_encrypt = backup_path / ("warehouse.db.gz" if metadata["compressed"] else "warehouse.db")
                encrypted_path = backup_path / "warehouse.db.enc"
                
                with open(file_to_encrypt, 'rb') as f:
                    data = f.read()
                
                # Encrypt (base64 encode first for encryption function)
                import base64
                encrypted = encrypt(base64.b64encode(data).decode('utf-8'))
                
                with open(encrypted_path, 'w', encoding='utf-8') as f:
                    f.write(encrypted)
                
                file_to_encrypt.unlink()
                metadata["encrypted"] = True
                metadata["size_bytes"] = encrypted_path.stat().st_size
            
            # Calculate checksum
            final_file = list(backup_path.glob("warehouse.db*"))[0]
            metadata["checksum"] = self._calculate_checksum(final_file)
            
            # Save metadata
            with open(backup_path / "metadata.json", 'w') as f:
                json.dump(metadata, f, indent=2)
            
            # Update config
            self.config["last_backup"] = datetime.now().isoformat()
            self.config["backup_count"] += 1
            self.save_config()
            
            # Cleanup old backups
            self.cleanup_old_backups()
            
            print(f"[BACKUP] Created: {backup_name} ({metadata['size_bytes']} bytes)")
            return str(backup_path)

        except Exception as e:
            print(f"[BACKUP] Error: {e}")
            raise
    
    def restore_backup(self, backup_name: str) -> Dict:
        """Restore from a backup"""
        try:
            backup_path = self.backup_dir / backup_name
            
            if not backup_path.exists():
                return {"success": False, "error": "Backup not found"}
            
            # Load metadata
            metadata_file = backup_path / "metadata.json"
            if metadata_file.exists():
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
            else:
                metadata = {}
            
            # Find backup file
            backup_file = None
            for ext in ['.enc', '.gz', '']:
                test_file = backup_path / f"warehouse.db{ext}"
                if test_file.exists():
                    backup_file = test_file
                    break
            
            if not backup_file:
                return {"success": False, "error": "Backup file not found"}
            
            # Decrypt if needed
            if backup_file.suffix == '.enc' and ENCRYPTION_AVAILABLE:
                with open(backup_file, 'r', encoding='utf-8') as f:
                    encrypted = f.read()
                
                import base64
                decrypted = decrypt(encrypted)
                data = base64.b64decode(decrypted)
                
                # Check if it's compressed
                if metadata.get("compressed"):
                    import io
                    with gzip.open(io.BytesIO(data), 'rb') as f:
                        data = f.read()
                
            elif backup_file.suffix == '.gz':
                with gzip.open(backup_file, 'rb') as f:
                    data = f.read()
            else:
                with open(backup_file, 'rb') as f:
                    data = f.read()
            
            # Create backup of current database
            current_backup = self.db_path.with_suffix('.db.pre_restore')
            shutil.copy2(self.db_path, current_backup)
            
            # Restore
            with open(self.db_path, 'wb') as f:
                f.write(data)
            
            print(f"[BACKUP] Restored: {backup_name}")
            
            return {
                "success": True,
                "backup_name": backup_name,
                "previous_backup": str(current_backup)
            }
            
        except Exception as e:
            print(f"[BACKUP] Restore error: {e}")
            return {"success": False, "error": str(e)}
    
    def list_backups(self) -> List[Dict]:
        """List all available backups"""
        backups = []
        
        for backup_dir in sorted(self.backup_dir.iterdir(), reverse=True):
            if backup_dir.is_dir() and backup_dir.name.startswith("backup_"):
                metadata_file = backup_dir / "metadata.json"
                
                if metadata_file.exists():
                    with open(metadata_file, 'r') as f:
                        metadata = json.load(f)
                else:
                    metadata = {"timestamp": backup_dir.name.replace("backup_", "")}
                
                backups.append({
                    "name": backup_dir.name,
                    **metadata
                })
        
        return backups
    
    def delete_backup(self, backup_name: str) -> bool:
        """Delete a backup"""
        backup_path = self.backup_dir / backup_name
        if backup_path.exists():
            shutil.rmtree(backup_path)
            return True
        return False
    
    def cleanup_old_backups(self):
        """Keep only the last MAX_BACKUPS, deleting the oldest when exceeded."""
        all_backups = self.list_backups()  # already sorted newest-first
        for backup in all_backups[self.MAX_BACKUPS:]:
            self.delete_backup(backup["name"])
            print(f"[BACKUP] Removed oldest backup: {backup['name']}")
    
    def _calculate_checksum(self, file_path: Path) -> str:
        """Calculate SHA256 checksum"""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                sha256.update(chunk)
        return sha256.hexdigest()
    
    def start_scheduler(self):
        """Start background backup scheduler"""
        if self.scheduler_thread and self.scheduler_thread.is_alive():
            return
        
        self.running = True
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        print("[BACKUP] Scheduler started")
    
    def stop_scheduler(self):
        """Stop backup scheduler"""
        self.running = False
        print("[BACKUP] Scheduler stopped")
    
    def _scheduler_loop(self):
        """Background scheduler loop"""
        while self.running:
            if self.config.get("enabled", True):
                interval_hours = self.config.get("interval_hours", 24)
                last_backup = self.config.get("last_backup")
                
                should_backup = False
                
                if not last_backup:
                    should_backup = True
                else:
                    try:
                        last_dt = datetime.fromisoformat(last_backup)
                        if datetime.now() - last_dt > timedelta(hours=interval_hours):
                            should_backup = True
                    except Exception as e:
                        _log.warning("Could not parse last_backup timestamp: %s", e)
                        should_backup = True
                
                if should_backup:
                    self.create_backup(manual=False)
            
            # Sleep for 1 hour before checking again
            for _ in range(3600):
                if not self.running:
                    break
                time.sleep(1)


# Singleton instance
backup_manager = BackupManager()


def init_backup_scheduler():
    """Initialize and start the backup scheduler"""
    backup_manager.start_scheduler()


if __name__ == "__main__":
    # Test backup
    print("Testing backup system...")
    result = backup_manager.create_backup(manual=True)
    print(f"Result: {result}")
    
    print("\nListing backups:")
    for b in backup_manager.list_backups():
        print(f"  - {b['name']}: {b.get('size_bytes', 0)} bytes")
