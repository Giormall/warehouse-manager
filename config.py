# -*- coding: utf-8 -*-
"""
Warehouse Manager - Unified Configuration
Single source of truth for all settings
"""

import os
from pathlib import Path

# ============================================================================
# PATHS
# ============================================================================

BASE_DIR = Path(__file__).parent.absolute()
DB_PATH = BASE_DIR / "warehouse.db"
CERTS_DIR = BASE_DIR / "certs"
ASSETS_DIR = BASE_DIR / "assets"
EXPORTS_DIR = BASE_DIR / "exports"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
EXPORTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
(EXPORTS_DIR / "quotations").mkdir(exist_ok=True)

# ============================================================================
# SERVER
# ============================================================================

SERVER_HOST = "0.0.0.0"
SERVER_PORT = 8443  # HTTPS
API_VERSION = "1.0.0"

# SSL
SSL_CERT = CERTS_DIR / "server.crt"
SSL_KEY = CERTS_DIR / "server.key"

# ============================================================================
# DATABASE
# ============================================================================

DB_POOL_SIZE = 5
DB_CACHE_SIZE = 10000  # 10MB
DB_MMAP_SIZE = 268435456  # 256MB

# ============================================================================
# SECURITY
# ============================================================================

# Encryption key location
ENCRYPTION_KEY_DIR = Path(os.environ.get('APPDATA', Path.home())) / '.warehouse_manager'

# Session settings
SESSION_TIMEOUT = 3600 * 8  # 8 hours
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = 300  # 5 minutes

# Sensitive fields to encrypt
SENSITIVE_FIELDS = {
    'customers': ['phone', 'mobile', 'email', 'address', 'notes', 'afm', 'contact_person'],
    'serials': ['notes', 'location', 'installation_address'],
    'quotations': ['notes'],
    'messages': ['content', 'subject'],
}

# ============================================================================
# PERFORMANCE
# ============================================================================

# Response caching TTL (seconds)
CACHE_TTL = {
    'products': 60,
    'customers': 30,
    'serials': 30,
    'quotations': 30,
}

# GZip compression threshold
GZIP_MIN_SIZE = 500  # bytes

# ============================================================================
# LOGGING
# ============================================================================

LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_FILE = LOGS_DIR / "warehouse_manager.log"
LOG_MAX_BYTES = 10 * 1024 * 1024  # 10MB
LOG_BACKUP_COUNT = 5

# ============================================================================
# MUTEX (Single Instance)
# ============================================================================

MUTEX_FILE = BASE_DIR / ".wms.lock"

# ============================================================================
# AUDIT LOG
# ============================================================================

AUDIT_ENABLED = True
AUDIT_RETENTION_DAYS = 90

# Actions to log
AUDIT_ACTIONS = [
    'login', 'logout', 'login_failed',
    'create', 'update', 'delete',
    'view_sensitive', 'export',
]

# ============================================================================
# COMPANY INFO (for PDFs, etc)
# ============================================================================

COMPANY = {
    'name': 'My Company',
    'address': '',
    'phone': '',
    'email': '',
    'website': '',
    'afm': '',
}

# ============================================================================
# FEATURE FLAGS
# ============================================================================

FEATURES = {
    'encryption': True,
    'audit_log': True,
    'auto_backup': True,
    'gzip_compression': True,
    'response_cache': True,
}


def get_config():
    """Return config as dictionary"""
    return {
        'base_dir': str(BASE_DIR),
        'db_path': str(DB_PATH),
        'server_port': SERVER_PORT,
        'api_version': API_VERSION,
        'features': FEATURES,
    }


def validate_config():
    """Validate configuration settings"""
    errors = []
    
    # Check if base directory exists
    if not BASE_DIR.exists():
        errors.append(f"Base directory not found: {BASE_DIR}")
    
    # Check if certs directory exists (create if not)
    if not CERTS_DIR.exists():
        try:
            CERTS_DIR.mkdir(exist_ok=True)
        except Exception as e:
            errors.append(f"Cannot create certs directory: {e}")
    
    # Check if assets directory exists
    if not ASSETS_DIR.exists():
        try:
            ASSETS_DIR.mkdir(exist_ok=True)
        except Exception as e:
            errors.append(f"Cannot create assets directory: {e}")
    
    # Validate port numbers
    if not (1024 <= SERVER_PORT <= 65535):
        errors.append(f"Invalid server port: {SERVER_PORT}")
    
    if errors:
        print("Configuration errors:")
        for error in errors:
            print(f"  - {error}")
        return False
    
    return True


if __name__ == "__main__":
    print("Warehouse Manager Configuration")
    print("=" * 40)
    for key, value in get_config().items():
        print(f"{key}: {value}")
