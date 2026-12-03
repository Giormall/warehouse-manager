# auth_manager.py
"""
Desktop Authentication Manager
Handles login, sessions, permissions with encrypted storage
"""

import os
import json
import hashlib
import sqlite3
from utils.db import get_conn
from datetime import datetime
from typing import Optional, Dict, Any
from cryptography.fernet import Fernet
from pathlib import Path
import secrets


class AuthManager:
    """
    Manages user authentication and session persistence with encryption.
    
    Features:
    - Encrypted session storage
    - Role-based permissions
    - Persistent login (stays logged in until manual logout)
    """
    
    # Role definitions with Greek labels
    ROLES = {
        'admin': 'Διαχειριστής',
        'manager': 'Manager', 
        'apothikarios': 'Αποθηκάριος',
        'technician': 'Τεχνικός',
        'kls': 'ΚΛΣ'
    }
    
    # Role hierarchy (higher = more permissions)
    ROLE_HIERARCHY = {
        'admin': 5,
        'manager': 4,
        'apothikarios': 3,
        'technician': 2,
        'kls': 1
    }
    
    # Permissions matrix
    PERMISSIONS = {
        # Dashboard
        'dashboard.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        
        # Warehouse/Products
        'warehouse.view': ['admin', 'manager', 'apothikarios', 'technician'],
        'warehouse.create': ['admin', 'manager', 'apothikarios'],
        'warehouse.edit': ['admin', 'manager', 'apothikarios'],
        'warehouse.delete': ['admin', 'manager', 'apothikarios'],
        
        # Serials
        'serials.view': ['admin', 'manager', 'apothikarios', 'technician'],
        'serials.create': ['admin', 'manager', 'apothikarios', 'technician'],
        'serials.edit': ['admin', 'manager', 'apothikarios', 'technician'],
        'serials.delete': ['admin', 'manager', 'apothikarios'],
        
        # Customers
        'customers.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        'customers.create': ['admin', 'manager', 'apothikarios'],
        'customers.edit': ['admin', 'manager', 'apothikarios'],
        'customers.delete': ['admin', 'manager', 'apothikarios'],
        'customers.history': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        
        # Suppliers
        'suppliers.view': ['admin', 'manager', 'apothikarios'],
        'suppliers.create': ['admin', 'manager', 'apothikarios'],
        'suppliers.edit': ['admin', 'manager', 'apothikarios'],
        'suppliers.delete': ['admin', 'manager', 'apothikarios'],
        
        # Quotations
        'quotations.view': ['admin', 'manager', 'apothikarios', 'kls'],
        'quotations.view_all': ['admin', 'manager', 'apothikarios'],  # KLS sees only kls_visible
        'quotations.create': ['admin', 'manager', 'apothikarios'],
        'quotations.edit': ['admin', 'manager', 'apothikarios'],
        'quotations.delete': ['admin', 'manager', 'apothikarios'],
        'quotations.set_kls': ['admin', 'manager', 'apothikarios'],  # Set KLS visibility
        
        # Reports
        'reports.view': ['admin', 'manager', 'apothikarios'],
        'reports.export': ['admin', 'manager', 'apothikarios'],

        # Audit Logs
        'audit.view': ['admin', 'manager'],

        # User Management
        'users.view': ['admin', 'manager'],
        'users.create': ['admin', 'manager'],
        'users.edit': ['admin', 'manager'],
        'users.delete': ['admin', 'manager'],
        
        # Settings
        'settings.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        'settings.edit': ['admin', 'manager'],
    }
    
    def __init__(self, db_path: str = "warehouse.db"):
        """Initialize AuthManager with database path"""
        self.db_path = db_path
        self.current_user: Optional[Dict[str, Any]] = None
        
        # Session file location (in app directory)
        self.app_data_dir = Path(os.path.dirname(os.path.abspath(__file__))).parent.parent
        self.session_file = self.app_data_dir / ".session.enc"
        self.key_file = self.app_data_dir / ".session.key"
        
        # Initialize encryption
        self._init_encryption()
        
    def _init_encryption(self):
        """Initialize Fernet encryption key"""
        if self.key_file.exists():
            # Load existing key
            with open(self.key_file, 'rb') as f:
                self.encryption_key = f.read()
        else:
            # Generate new key
            self.encryption_key = Fernet.generate_key()
            with open(self.key_file, 'wb') as f:
                f.write(self.encryption_key)
            # Hide the key file (Windows)
            try:
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(str(self.key_file), 2)  # Hidden
            except:
                pass
                
        self.cipher = Fernet(self.encryption_key)
    
    def _hash_password(self, password: str) -> str:
        """Hash password using PBKDF2-HMAC-SHA256 with a random salt.
        Format: pbkdf2:<salt_hex>:<hash_hex>
        """
        salt = secrets.token_bytes(32)
        key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 260_000)
        return f"pbkdf2:{salt.hex()}:{key.hex()}"

    def _verify_password(self, password: str, stored_hash: str) -> bool:
        """Verify password against stored hash.
        Supports both legacy SHA-256 (plain hex) and new PBKDF2 format.
        """
        if stored_hash.startswith('pbkdf2:'):
            _, salt_hex, key_hex = stored_hash.split(':', 2)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(key_hex)
            actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 260_000)
            return secrets.compare_digest(actual, expected)
        # Legacy: plain SHA-256 hex (no salt)
        return secrets.compare_digest(
            hashlib.sha256(password.encode('utf-8')).hexdigest(),
            stored_hash
        )
    
    def _get_db_connection(self) -> sqlite3.Connection:
        """Get database connection"""
        conn = get_conn(self.db_path)
        return conn
    
    # =========================================================================
    # SESSION MANAGEMENT
    # =========================================================================
    
    def save_session(self, user_data: Dict[str, Any]) -> bool:
        """Save encrypted session to file"""
        try:
            session = {
                'user_id': user_data['id'],
                'username': user_data['username'],
                'full_name': user_data['full_name'],
                'role': user_data['role'],
                'login_time': datetime.now().isoformat(),
                'last_active': datetime.now().isoformat()
            }
            
            # Encrypt and save
            encrypted_data = self.cipher.encrypt(json.dumps(session).encode())
            with open(self.session_file, 'wb') as f:
                f.write(encrypted_data)
            
            # Hide session file (Windows)
            try:
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(str(self.session_file), 2)
            except:
                pass
                
            return True
        except Exception as e:
            print(f"Error saving session: {e}")
            return False
    
    def load_session(self) -> Optional[Dict[str, Any]]:
        """Load and decrypt session from file"""
        try:
            if not self.session_file.exists():
                return None
                
            with open(self.session_file, 'rb') as f:
                encrypted_data = f.read()
            
            decrypted_data = self.cipher.decrypt(encrypted_data)
            session = json.loads(decrypted_data.decode())
            
            # Verify user still exists in database
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, username, full_name, role FROM users WHERE id = ?",
                (session['user_id'],)
            )
            user = cursor.fetchone()
            conn.close()
            
            if not user:
                # User was deleted, clear session
                self.clear_session()
                return None
            
            # Update session with current user data (in case role changed)
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            
            return session
            
        except Exception as e:
            print(f"Error loading session: {e}")
            self.clear_session()
            return None
    
    def clear_session(self):
        """Clear session file"""
        try:
            if self.session_file.exists():
                os.remove(self.session_file)
        except Exception as e:
            print(f"Error clearing session: {e}")
        self.current_user = None
    
    # =========================================================================
    # AUTHENTICATION
    # =========================================================================
    
    def login(self, username: str, password: str) -> tuple[bool, str]:
        """
        Attempt login with username and password
        
        Returns:
            tuple: (success: bool, message: str)
        """
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Find user
            cursor.execute(
                "SELECT id, username, full_name, password_hash, role FROM users WHERE username = ?",
                (username,)
            )
            user = cursor.fetchone()
            conn.close()
            
            if not user:
                return False, "Λάθος username ή κωδικός"

            if not self._verify_password(password, user['password_hash']):
                return False, "Λάθος username ή κωδικός"

            # Upgrade legacy SHA-256 hash to PBKDF2 transparently on login
            if not user['password_hash'].startswith('pbkdf2:'):
                new_hash = self._hash_password(password)
                conn2 = self._get_db_connection()
                conn2.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (new_hash, datetime.now().isoformat(), user['id'])
                )
                conn2.commit()
                conn2.close()

            # Create user dict
            user_data = {
                'id': user['id'],
                'username': user['username'],
                'full_name': user['full_name'],
                'role': user['role']
            }
            
            # Save session
            self.save_session(user_data)
            self.current_user = user_data
            
            return True, f"Καλωσήρθες, {user['full_name']}!"
            
        except Exception as e:
            return False, f"Σφάλμα σύνδεσης: {str(e)}"
    
    def logout(self):
        """Logout current user"""
        self.clear_session()
        self.current_user = None
    
    def auto_login(self) -> bool:
        """
        Attempt auto-login from saved session
        
        Returns:
            bool: True if auto-login successful
        """
        session = self.load_session()
        if session:
            self.current_user = {
                'id': session['user_id'],
                'username': session['username'],
                'full_name': session['full_name'],
                'role': session['role']
            }
            return True
        return False
    
    def is_logged_in(self) -> bool:
        """Check if user is logged in"""
        return self.current_user is not None
    
    def get_current_user(self) -> Optional[Dict[str, Any]]:
        """Get current logged in user"""
        return self.current_user
    
    # =========================================================================
    # PERMISSIONS
    # =========================================================================
    
    def has_permission(self, permission: str) -> bool:
        """Check if current user has a specific permission"""
        if not self.current_user:
            return False
        
        role = self.current_user.get('role')
        if not role:
            return False
        
        allowed_roles = self.PERMISSIONS.get(permission, [])
        return role in allowed_roles
    
    def get_role_label(self, role: str = None) -> str:
        """Get Greek label for role"""
        if role is None:
            role = self.current_user.get('role') if self.current_user else None
        return self.ROLES.get(role, role or 'Άγνωστος')
    
    def can_manage_role(self, target_role: str) -> bool:
        """Check if current user can manage users with target_role"""
        if not self.current_user:
            return False
        
        current_role = self.current_user.get('role')
        
        if current_role == 'admin':
            return True
        elif current_role == 'manager':
            # Manager can manage everyone except admin and manager
            return target_role not in ['admin', 'manager']
        else:
            return False
    
    def get_manageable_roles(self) -> list:
        """Get list of roles that current user can assign"""
        if not self.current_user:
            return []
        
        current_role = self.current_user.get('role')
        
        if current_role == 'admin':
            return list(self.ROLES.keys())
        elif current_role == 'manager':
            return ['apothikarios', 'technician', 'kls']
        else:
            return []
    
    # =========================================================================
    # USER MANAGEMENT
    # =========================================================================
    
    def get_all_users(self) -> list:
        """Get all users (for admin/manager)"""
        if not self.has_permission('users.view'):
            return []
        
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, full_name, role, created_at, updated_at 
                FROM users ORDER BY created_at DESC
            """)
            users = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return users
        except Exception as e:
            print(f"Error getting users: {e}")
            return []
    
    def create_user(self, username: str, full_name: str, password: str, role: str) -> tuple[bool, str]:
        """Create new user"""
        if not self.has_permission('users.create'):
            return False, "Δεν έχετε δικαίωμα δημιουργίας χρηστών"
        
        if not self.can_manage_role(role):
            return False, f"Δεν μπορείτε να δημιουργήσετε χρήστη με ρόλο '{self.get_role_label(role)}'"
        
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Check if username exists
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            if cursor.fetchone():
                conn.close()
                return False, "Το username υπάρχει ήδη"
            
            # Create user
            now = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO users (username, full_name, password_hash, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (username, full_name, self._hash_password(password), role, now, now))
            
            conn.commit()
            conn.close()
            
            return True, "Ο χρήστης δημιουργήθηκε επιτυχώς"
            
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"
    
    def update_user(self, user_id: int, full_name: str = None, password: str = None, role: str = None) -> tuple[bool, str]:
        """Update existing user"""
        if not self.has_permission('users.edit'):
            return False, "Δεν έχετε δικαίωμα επεξεργασίας χρηστών"
        
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Get current user data
            cursor.execute("SELECT role FROM users WHERE id = ?", (user_id,))
            user = cursor.fetchone()
            if not user:
                conn.close()
                return False, "Ο χρήστης δεν βρέθηκε"
            
            # Check permission to manage this user's role
            if not self.can_manage_role(user['role']):
                conn.close()
                return False, "Δεν έχετε δικαίωμα επεξεργασίας αυτού του χρήστη"
            
            # If changing role, check permission
            if role and not self.can_manage_role(role):
                conn.close()
                return False, f"Δεν μπορείτε να αναθέσετε τον ρόλο '{self.get_role_label(role)}'"
            
            # Build update
            updates = []
            values = []
            
            if full_name:
                updates.append("full_name = ?")
                values.append(full_name)
            if password:
                updates.append("password_hash = ?")
                values.append(self._hash_password(password))
            if role:
                updates.append("role = ?")
                values.append(role)
            
            if not updates:
                conn.close()
                return True, "Δεν υπάρχουν αλλαγές"
            
            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(user_id)
            
            cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", values)
            conn.commit()
            conn.close()
            
            return True, "Ο χρήστης ενημερώθηκε επιτυχώς"
            
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"
    
    def delete_user(self, user_id: int) -> tuple[bool, str]:
        """Delete user"""
        if not self.has_permission('users.delete'):
            return False, "Δεν έχετε δικαίωμα διαγραφής χρηστών"
        
        # Can't delete self
        if self.current_user and self.current_user['id'] == user_id:
            return False, "Δεν μπορείτε να διαγράψετε τον εαυτό σας"
        
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Get user role
            cursor.execute("SELECT role FROM users WHERE id = ?", (user_id,))
            user = cursor.fetchone()
            if not user:
                conn.close()
                return False, "Ο χρήστης δεν βρέθηκε"
            
            # Check permission
            if not self.can_manage_role(user['role']):
                conn.close()
                return False, "Δεν έχετε δικαίωμα διαγραφής αυτού του χρήστη"
            
            cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
            conn.close()
            
            return True, "Ο χρήστης διαγράφηκε επιτυχώς"
            
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"
    
    def change_own_password(self, old_password: str, new_password: str) -> tuple[bool, str]:
        """Change current user's password"""
        if not self.current_user:
            return False, "Δεν είστε συνδεδεμένος"
        
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Verify old password
            cursor.execute(
                "SELECT password_hash FROM users WHERE id = ?",
                (self.current_user['id'],)
            )
            user = cursor.fetchone()
            
            if not user or self._hash_password(old_password) != user['password_hash']:
                conn.close()
                return False, "Ο τρέχων κωδικός είναι λάθος"
            
            # Update password
            cursor.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (self._hash_password(new_password), datetime.now().isoformat(), self.current_user['id'])
            )
            conn.commit()
            conn.close()
            
            return True, "Ο κωδικός άλλαξε επιτυχώς"
            
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"


# Global instance (singleton pattern)
_auth_manager: Optional[AuthManager] = None

def get_auth_manager(db_path: str = "warehouse.db") -> AuthManager:
    """Get or create AuthManager singleton"""
    global _auth_manager
    if _auth_manager is None:
        _auth_manager = AuthManager(db_path)
    return _auth_manager
