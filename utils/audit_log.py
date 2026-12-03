# -*- coding: utf-8 -*-
"""
Warehouse Manager - Audit Log System (ENCRYPTED)
Tracks all user actions for security and accountability
Sensitive fields are encrypted at rest
"""

import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List, Dict
import json

_log = logging.getLogger(__name__)

DB_PATH = "warehouse.db"

# Import encryption
try:
    from utils.encryption import encrypt, decrypt
    ENCRYPTION_AVAILABLE = True
except ImportError:
    ENCRYPTION_AVAILABLE = False
    def encrypt(data): return data
    def decrypt(data): return data

# Sensitive fields to encrypt
SENSITIVE_AUDIT_FIELDS = ['entity_name', 'details', 'ip_address']


def init_audit_table():
    """Create audit log table if not exists"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            user_id INTEGER,
            username TEXT,
            action TEXT NOT NULL,
            entity_type TEXT,
            entity_id INTEGER,
            entity_name TEXT,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create indexes for fast queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_user_id ON audit_log(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity_type, entity_id)")
    
    conn.commit()
    conn.close()
    print("[OK] Audit log table initialized")


def log_action(
    action: str,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    entity_name: Optional[str] = None,
    details: Optional[Dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None
):
    """
    Log an action to the audit log (ENCRYPTED)
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Encrypt sensitive fields
        enc_entity_name = encrypt(entity_name) if entity_name and ENCRYPTION_AVAILABLE else entity_name
        enc_details = encrypt(json.dumps(details)) if details and ENCRYPTION_AVAILABLE else (json.dumps(details) if details else None)
        enc_ip = encrypt(ip_address) if ip_address and ENCRYPTION_AVAILABLE else ip_address
        
        cursor.execute("""
            INSERT INTO audit_log (
                timestamp, user_id, username, action,
                entity_type, entity_id, entity_name,
                details, ip_address, user_agent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            user_id,
            username,
            action,
            entity_type,
            entity_id,
            enc_entity_name,
            enc_details,
            enc_ip,
            user_agent
        ))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        _log.error("[AUDIT] Error logging action: %s", e)
        return False


def _decrypt_log(log: Dict) -> Dict:
    """Decrypt sensitive fields in a log entry"""
    if not ENCRYPTION_AVAILABLE:
        return log
    
    result = log.copy()
    
    # Decrypt entity_name
    if result.get('entity_name'):
        result['entity_name'] = decrypt(result['entity_name'])
    
    # Decrypt and parse details
    if result.get('details'):
        try:
            decrypted = decrypt(result['details'])
            result['details'] = json.loads(decrypted)
        except:
            # Might already be JSON or decryption failed
            try:
                result['details'] = json.loads(result['details'])
            except:
                pass
    
    # Decrypt ip_address
    if result.get('ip_address'):
        result['ip_address'] = decrypt(result['ip_address'])
    
    return result


def get_audit_logs(
    limit: int = 100,
    offset: int = 0,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None
) -> List[Dict]:
    """Get audit logs with filters (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    query = "SELECT * FROM audit_log WHERE 1=1"
    params = []
    
    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    
    if action:
        query += " AND action = ?"
        params.append(action)
    
    if entity_type:
        query += " AND entity_type = ?"
        params.append(entity_type)
    
    if entity_id:
        query += " AND entity_id = ?"
        params.append(entity_id)
    
    if from_date:
        query += " AND timestamp >= ?"
        params.append(from_date)
    
    if to_date:
        query += " AND timestamp <= ?"
        params.append(to_date)
    
    query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    cursor.execute(query, params)
    
    # Decrypt each log entry
    logs = []
    for row in cursor.fetchall():
        log = _decrypt_log(dict(row))
        logs.append(log)
    
    conn.close()
    return logs


def get_user_activity(user_id: int, days: int = 30) -> Dict:
    """Get activity summary for a user"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    from_date = (datetime.now() - timedelta(days=days)).isoformat()
    
    # Count actions by type
    cursor.execute("""
        SELECT action, COUNT(*) as count
        FROM audit_log
        WHERE user_id = ? AND timestamp >= ?
        GROUP BY action
    """, (user_id, from_date))
    
    action_counts = {row['action']: row['count'] for row in cursor.fetchall()}
    
    # Last login
    cursor.execute("""
        SELECT timestamp FROM audit_log
        WHERE user_id = ? AND action = 'login'
        ORDER BY timestamp DESC LIMIT 1
    """, (user_id,))
    
    last_login_row = cursor.fetchone()
    last_login = last_login_row['timestamp'] if last_login_row else None
    
    # Recent activity (decrypted)
    cursor.execute("""
        SELECT * FROM audit_log
        WHERE user_id = ?
        ORDER BY timestamp DESC LIMIT 10
    """, (user_id,))
    
    recent = [_decrypt_log(dict(row)) for row in cursor.fetchall()]
    
    conn.close()
    
    return {
        'user_id': user_id,
        'period_days': days,
        'action_counts': action_counts,
        'total_actions': sum(action_counts.values()),
        'last_login': last_login,
        'recent_activity': recent
    }


def get_entity_history(entity_type: str, entity_id: int) -> List[Dict]:
    """Get all changes made to an entity (DECRYPTED)"""
    return get_audit_logs(
        entity_type=entity_type,
        entity_id=entity_id,
        limit=100
    )


def cleanup_old_logs(days: int = 90):
    """Delete audit logs older than X days"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    
    cursor.execute("DELETE FROM audit_log WHERE timestamp < ?", (cutoff,))
    deleted = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    print(f"[AUDIT] Cleaned up {deleted} old log entries")
    return deleted


# Initialize table on import
init_audit_table()
