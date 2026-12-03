# -*- coding: utf-8 -*-
"""
Encryption Utilities for Warehouse Manager
Uses Fernet symmetric encryption (AES-128-CBC)
"""

import logging
import os
import base64
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

_log = logging.getLogger(__name__)

# Key file location (outside of repo, in user's app data)
KEY_DIR = Path(os.environ.get('APPDATA', Path.home())) / '.warehouse_manager'
KEY_FILE = KEY_DIR / '.encryption_key'
SALT_FILE = KEY_DIR / '.salt'


class EncryptionManager:
    """Handles encryption/decryption of sensitive data"""
    
    _instance = None
    _fernet = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize encryption with stored or new key"""
        KEY_DIR.mkdir(parents=True, exist_ok=True)
        
        # Get or create salt
        if SALT_FILE.exists():
            with open(SALT_FILE, 'rb') as f:
                salt = f.read()
        else:
            salt = os.urandom(16)
            with open(SALT_FILE, 'wb') as f:
                f.write(salt)
            # Hide file on Windows
            if os.name == 'nt':
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(str(SALT_FILE), 2)
        
        # Get or create master key
        if KEY_FILE.exists():
            with open(KEY_FILE, 'rb') as f:
                master_key = f.read()
        else:
            master_key = os.urandom(32)
            with open(KEY_FILE, 'wb') as f:
                f.write(master_key)
            # Hide file on Windows
            if os.name == 'nt':
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(str(KEY_FILE), 2)
        
        # Derive Fernet key using PBKDF2
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=480000,  # OWASP recommended minimum
        )
        key = base64.urlsafe_b64encode(kdf.derive(master_key))
        self._fernet = Fernet(key)
        
        _log.info("Encryption initialized")
    
    def encrypt(self, data: str) -> str:
        """Encrypt string data, returns base64 encoded ciphertext"""
        if not data:
            return data
        try:
            encrypted = self._fernet.encrypt(data.encode('utf-8'))
            return base64.urlsafe_b64encode(encrypted).decode('ascii')
        except Exception as e:
            _log.error("Encryption error: %s", e)
            return data  # Fallback to plain text
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt base64 encoded ciphertext, returns original string"""
        if not encrypted_data:
            return encrypted_data
        try:
            # Check if data is encrypted (base64 + Fernet format)
            decoded = base64.urlsafe_b64decode(encrypted_data.encode('ascii'))
            decrypted = self._fernet.decrypt(decoded)
            return decrypted.decode('utf-8')
        except Exception:
            # Data might not be encrypted (legacy), return as-is
            return encrypted_data
    
    def is_encrypted(self, data: str) -> bool:
        """Check if data appears to be encrypted"""
        if not data:
            return False
        try:
            decoded = base64.urlsafe_b64decode(data.encode('ascii'))
            # Fernet tokens start with version byte and have specific structure
            return len(decoded) > 57 and decoded[0] == 0x80
        except Exception:
            return False


# Singleton instance
_encryption_manager = None

def get_encryption_manager() -> EncryptionManager:
    """Get singleton encryption manager"""
    global _encryption_manager
    if _encryption_manager is None:
        _encryption_manager = EncryptionManager()
    return _encryption_manager


def encrypt(data: str) -> str:
    """Convenience function to encrypt data"""
    return get_encryption_manager().encrypt(data)


def decrypt(data: str) -> str:
    """Convenience function to decrypt data"""
    return get_encryption_manager().decrypt(data)


def encrypt_dict_fields(data: dict, fields: list) -> dict:
    """Encrypt specific fields in a dictionary"""
    result = data.copy()
    manager = get_encryption_manager()
    for field in fields:
        if field in result and result[field]:
            result[field] = manager.encrypt(str(result[field]))
    return result


def decrypt_dict_fields(data: dict, fields: list) -> dict:
    """Decrypt specific fields in a dictionary"""
    result = data.copy()
    manager = get_encryption_manager()
    for field in fields:
        if field in result and result[field]:
            result[field] = manager.decrypt(str(result[field]))
    return result
