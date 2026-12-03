# -*- coding: utf-8 -*-
"""
Warehouse Manager - GPS Tracking (ENCRYPTED)
Tracks technician locations for field service management
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List, Dict

DB_PATH = "warehouse.db"

# Import encryption
try:
    from utils.encryption import encrypt, decrypt
    ENCRYPTION_AVAILABLE = True
except ImportError:
    ENCRYPTION_AVAILABLE = False
    def encrypt(data): return data
    def decrypt(data): return data


def init_gps_table():
    """Create GPS tracking table if not exists"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gps_locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            latitude TEXT NOT NULL,
            longitude TEXT NOT NULL,
            accuracy REAL,
            altitude REAL,
            speed REAL,
            heading REAL,
            address TEXT,
            note TEXT,
            battery_level INTEGER,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Current location view (latest per user)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gps_current (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            latitude TEXT NOT NULL,
            longitude TEXT NOT NULL,
            accuracy REAL,
            address TEXT,
            battery_level INTEGER,
            last_update TEXT,
            status TEXT DEFAULT 'active',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Create indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_gps_user ON gps_locations(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_gps_timestamp ON gps_locations(timestamp)")
    
    conn.commit()
    conn.close()
    print("[OK] GPS tracking tables initialized")


def update_location(
    user_id: int,
    latitude: float,
    longitude: float,
    username: Optional[str] = None,
    accuracy: Optional[float] = None,
    altitude: Optional[float] = None,
    speed: Optional[float] = None,
    heading: Optional[float] = None,
    address: Optional[str] = None,
    note: Optional[str] = None,
    battery_level: Optional[int] = None
) -> Dict:
    """
    Update user's GPS location (ENCRYPTED)
    
    Returns:
        Dict with success status
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        
        # Encrypt sensitive location data
        enc_lat = encrypt(str(latitude)) if ENCRYPTION_AVAILABLE else str(latitude)
        enc_lng = encrypt(str(longitude)) if ENCRYPTION_AVAILABLE else str(longitude)
        enc_address = encrypt(address) if address and ENCRYPTION_AVAILABLE else address
        enc_note = encrypt(note) if note and ENCRYPTION_AVAILABLE else note
        
        # Insert into history
        cursor.execute("""
            INSERT INTO gps_locations (
                user_id, username, latitude, longitude, accuracy,
                altitude, speed, heading, address, note, battery_level, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, username, enc_lat, enc_lng, accuracy,
            altitude, speed, heading, enc_address, enc_note, battery_level, now
        ))
        
        # Update current location
        cursor.execute("""
            INSERT OR REPLACE INTO gps_current (
                user_id, username, latitude, longitude, accuracy,
                address, battery_level, last_update, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active')
        """, (
            user_id, username, enc_lat, enc_lng, accuracy,
            enc_address, battery_level, now
        ))
        
        conn.commit()
        conn.close()
        
        return {"success": True, "timestamp": now}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_current_locations() -> List[Dict]:
    """Get current location of all active users (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get locations updated in last 30 minutes
    cutoff = (datetime.now() - timedelta(minutes=30)).isoformat()
    
    cursor.execute("""
        SELECT * FROM gps_current
        WHERE last_update >= ?
        ORDER BY last_update DESC
    """, (cutoff,))
    
    locations = []
    for row in cursor.fetchall():
        loc = dict(row)
        # Decrypt
        if ENCRYPTION_AVAILABLE:
            loc['latitude'] = float(decrypt(loc['latitude']))
            loc['longitude'] = float(decrypt(loc['longitude']))
            if loc.get('address'):
                loc['address'] = decrypt(loc['address'])
        else:
            loc['latitude'] = float(loc['latitude'])
            loc['longitude'] = float(loc['longitude'])
        locations.append(loc)
    
    conn.close()
    return locations


def get_user_location(user_id: int) -> Optional[Dict]:
    """Get current location of specific user (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM gps_current WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    loc = dict(row)
    # Decrypt
    if ENCRYPTION_AVAILABLE:
        loc['latitude'] = float(decrypt(loc['latitude']))
        loc['longitude'] = float(decrypt(loc['longitude']))
        if loc.get('address'):
            loc['address'] = decrypt(loc['address'])
    else:
        loc['latitude'] = float(loc['latitude'])
        loc['longitude'] = float(loc['longitude'])
    
    return loc


def get_user_history(
    user_id: int,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    limit: int = 100
) -> List[Dict]:
    """Get location history for a user (DECRYPTED)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    query = "SELECT * FROM gps_locations WHERE user_id = ?"
    params = [user_id]
    
    if from_date:
        query += " AND timestamp >= ?"
        params.append(from_date)
    
    if to_date:
        query += " AND timestamp <= ?"
        params.append(to_date)
    
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(query, params)
    
    history = []
    for row in cursor.fetchall():
        loc = dict(row)
        # Decrypt
        if ENCRYPTION_AVAILABLE:
            loc['latitude'] = float(decrypt(loc['latitude']))
            loc['longitude'] = float(decrypt(loc['longitude']))
            if loc.get('address'):
                loc['address'] = decrypt(loc['address'])
            if loc.get('note'):
                loc['note'] = decrypt(loc['note'])
        else:
            loc['latitude'] = float(loc['latitude'])
            loc['longitude'] = float(loc['longitude'])
        history.append(loc)
    
    conn.close()
    return history


def set_user_status(user_id: int, status: str) -> bool:
    """Set user status (active, inactive, busy, break)"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE gps_current SET status = ?, last_update = ?
            WHERE user_id = ?
        """, (status, datetime.now().isoformat(), user_id))
        
        conn.commit()
        conn.close()
        return True
    except:
        return False


def cleanup_old_history(days: int = 30):
    """Delete GPS history older than X days"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    
    cursor.execute("DELETE FROM gps_locations WHERE timestamp < ?", (cutoff,))
    deleted = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    print(f"[GPS] Cleaned up {deleted} old location entries")
    return deleted


# Initialize tables on import
init_gps_table()
