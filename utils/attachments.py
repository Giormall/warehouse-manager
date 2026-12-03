# -*- coding: utf-8 -*-
"""
Warehouse Manager - Attachments Manager (ENCRYPTED)
Handles photo uploads with encryption at rest
"""

import os
import base64
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
import sqlite3

DB_PATH = "warehouse.db"
UPLOADS_DIR = Path(__file__).parent.parent / "assets" / "uploads"

# Ensure uploads directory exists
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Import encryption
try:
    from utils.encryption import encrypt, decrypt
    ENCRYPTION_AVAILABLE = True
except ImportError:
    ENCRYPTION_AVAILABLE = False
    def encrypt(data): return data
    def decrypt(data): return data


def init_attachments_table():
    """Create attachments table if not exists"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            original_name TEXT,
            file_path TEXT NOT NULL,
            file_size INTEGER,
            mime_type TEXT,
            description TEXT,
            uploaded_by INTEGER,
            uploaded_by_name TEXT,
            gps_latitude TEXT,
            gps_longitude TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_attach_entity ON attachments(entity_type, entity_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_attach_uploaded_by ON attachments(uploaded_by)")
    
    conn.commit()
    conn.close()
    print("[OK] Attachments table initialized")


def save_attachment(
    entity_type: str,
    entity_id: int,
    file_data: str,  # Base64 encoded
    original_name: str,
    mime_type: str = "image/jpeg",
    description: Optional[str] = None,
    uploaded_by: Optional[int] = None,
    uploaded_by_name: Optional[str] = None,
    gps_latitude: Optional[float] = None,
    gps_longitude: Optional[float] = None
) -> Dict:
    """
    Save an attachment with encryption
    
    Args:
        entity_type: 'customer', 'serial', 'product', 'quotation'
        entity_id: ID of the entity
        file_data: Base64 encoded file content
        original_name: Original filename
        mime_type: MIME type of file
        description: Optional description
        uploaded_by: User ID who uploaded
        gps_latitude: GPS latitude (optional)
        gps_longitude: GPS longitude (optional)
    
    Returns:
        Dict with attachment info
    """
    try:
        # Generate unique filename
        ext = Path(original_name).suffix.lower() or '.jpg'
        unique_name = f"{uuid.uuid4().hex}{ext}"
        
        # Decode base64
        file_bytes = base64.b64decode(file_data)
        file_size = len(file_bytes)
        
        # Encrypt file content if available
        if ENCRYPTION_AVAILABLE:
            encrypted_data = encrypt(base64.b64encode(file_bytes).decode('utf-8'))
            file_path = UPLOADS_DIR / f"{unique_name}.enc"
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(encrypted_data)
        else:
            file_path = UPLOADS_DIR / unique_name
            with open(file_path, 'wb') as f:
                f.write(file_bytes)
        
        # Encrypt GPS coordinates
        enc_lat = encrypt(str(gps_latitude)) if gps_latitude and ENCRYPTION_AVAILABLE else str(gps_latitude) if gps_latitude else None
        enc_lng = encrypt(str(gps_longitude)) if gps_longitude and ENCRYPTION_AVAILABLE else str(gps_longitude) if gps_longitude else None
        enc_desc = encrypt(description) if description and ENCRYPTION_AVAILABLE else description
        
        # Save to database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO attachments (
                entity_type, entity_id, filename, original_name,
                file_path, file_size, mime_type, description,
                uploaded_by, uploaded_by_name, gps_latitude, gps_longitude, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            entity_type, entity_id, unique_name, original_name,
            str(file_path), file_size, mime_type, enc_desc,
            uploaded_by, uploaded_by_name, enc_lat, enc_lng,
            datetime.now().isoformat()
        ))
        
        attachment_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "id": attachment_id,
            "filename": unique_name,
            "size": file_size
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_attachment(attachment_id: int) -> Optional[Dict]:
    """Get attachment metadata (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM attachments WHERE id = ?", (attachment_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    result = dict(row)
    
    # Decrypt fields
    if ENCRYPTION_AVAILABLE:
        if result.get('description'):
            result['description'] = decrypt(result['description'])
        if result.get('gps_latitude'):
            result['gps_latitude'] = float(decrypt(result['gps_latitude']))
        if result.get('gps_longitude'):
            result['gps_longitude'] = float(decrypt(result['gps_longitude']))
    
    return result


def get_attachment_file(attachment_id: int) -> Optional[bytes]:
    """Get decrypted file content"""
    attachment = get_attachment(attachment_id)
    if not attachment:
        return None
    
    file_path = Path(attachment['file_path'])
    
    if not file_path.exists():
        return None
    
    try:
        if file_path.suffix == '.enc' and ENCRYPTION_AVAILABLE:
            # Decrypt file
            with open(file_path, 'r', encoding='utf-8') as f:
                encrypted_data = f.read()
            decrypted_b64 = decrypt(encrypted_data)
            return base64.b64decode(decrypted_b64)
        else:
            # Plain file
            with open(file_path, 'rb') as f:
                return f.read()
    except Exception as e:
        print(f"[ATTACH] Error reading file: {e}")
        return None


def get_entity_attachments(entity_type: str, entity_id: int) -> List[Dict]:
    """Get all attachments for an entity (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT * FROM attachments 
        WHERE entity_type = ? AND entity_id = ?
        ORDER BY created_at DESC
    """, (entity_type, entity_id))
    
    attachments = []
    for row in cursor.fetchall():
        att = dict(row)
        # Decrypt fields
        if ENCRYPTION_AVAILABLE:
            if att.get('description'):
                att['description'] = decrypt(att['description'])
            if att.get('gps_latitude'):
                try:
                    att['gps_latitude'] = float(decrypt(att['gps_latitude']))
                except:
                    pass
            if att.get('gps_longitude'):
                try:
                    att['gps_longitude'] = float(decrypt(att['gps_longitude']))
                except:
                    pass
        attachments.append(att)
    
    conn.close()
    return attachments


def delete_attachment(attachment_id: int) -> bool:
    """Delete attachment (file + database)"""
    attachment = get_attachment(attachment_id)
    if not attachment:
        return False
    
    try:
        # Delete file
        file_path = Path(attachment['file_path'])
        if file_path.exists():
            file_path.unlink()
        
        # Delete from database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM attachments WHERE id = ?", (attachment_id,))
        conn.commit()
        conn.close()
        
        return True
    except Exception as e:
        print(f"[ATTACH] Error deleting: {e}")
        return False


# Initialize table on import
init_attachments_table()
