"""
WAREHOUSE MANAGER - ONE-TIME SETUP SCRIPT
================================

Run this script ONCE after installing dependencies:
    python setup.py

What it does:
1. Creates database with all tables
2. Creates default admin user (admin/admin123)
3. Creates required folders (assets, exports, logs)
4. Validates configuration
5. Tests basic functionality

After running this, use: python run.py
"""

import sys
import os
import sqlite3
from pathlib import Path
import hashlib

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

def print_header(text):
    """Print formatted header"""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)

def print_step(step, text):
    """Print step info"""
    print(f"\n[{step}/7] {text}")

def create_directories():
    """Create required directory structure"""
    print_step(1, "Creating directory structure")
    
    base_dir = Path(__file__).parent
    directories = [
        base_dir / "assets",
        base_dir / "assets" / "images",
        base_dir / "assets" / "images" / "products",
        base_dir / "assets" / "images" / "thumbnails",
        base_dir / "exports",
        base_dir / "logs",
        base_dir / "backups",
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"   {directory.relative_to(base_dir)}")
    
    print("   All directories created")

def create_database():
    """Create database with all tables"""
    print_step(2, "Creating database")
    
    db_path = Path(__file__).parent / "warehouse.db"
    
    # Check if database already exists
    if db_path.exists():
        response = input("  [!] Database already exists. Recreate? (y/N): ")
        if response.lower() != 'y':
            print("  [i] Skipping database creation")
            return False
        else:
            db_path.unlink()
            print("   Old database deleted")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON")
    
    # Products table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT,
            model TEXT,
            category TEXT,
            description TEXT,
            purchase_price REAL DEFAULT 0,
            sale_price REAL DEFAULT 0,
            sku TEXT,
            stock_quantity INTEGER DEFAULT 0,
            image_path TEXT,
            notes TEXT,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    
    # Customers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            address TEXT,
            phone TEXT,
            email TEXT,
            notes TEXT,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    
    # Suppliers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT,
            address TEXT,
            notes TEXT,
            status TEXT DEFAULT 'Ενεργός',
            created_at TEXT,
            updated_at TEXT
        )
    """)
    
    # Serials table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS serials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            serial_number TEXT UNIQUE NOT NULL,
            product_id INTEGER,
            manufacturer TEXT,
            supplier_id INTEGER,
            customer_id INTEGER,
            status TEXT DEFAULT 'Available',
            color TEXT DEFAULT 'White',
            notes TEXT,
            purchase_date TEXT,
            installation_date TEXT,
            location TEXT,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
    """)
    
    # Quotations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quote_number TEXT UNIQUE NOT NULL,
            customer_id INTEGER,
            customer_name TEXT NOT NULL,
            attention_to TEXT,
            subject TEXT,
            coverage TEXT,
            requirements TEXT,
            date TEXT NOT NULL,
            notes TEXT,
            total_amount REAL DEFAULT 0,
            status TEXT DEFAULT 'active',
            kls_visible INTEGER DEFAULT 0,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
    """)
    
    # Quotation items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quotation_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quotation_id INTEGER NOT NULL,
            product_id INTEGER,
            product_code TEXT,
            product_name TEXT NOT NULL,
            description TEXT,
            colors TEXT,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            line_total REAL NOT NULL,
            sort_order INTEGER DEFAULT 0,
            created_at TEXT,
            FOREIGN KEY (quotation_id) REFERENCES quotations(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    
    conn.commit()
    print("   Database created with all tables")
    
    return conn

def create_default_user(conn):
    """Create default admin user"""
    print_step(3, "Creating default admin user")
    
    cursor = conn.cursor()
    
    # Check if admin exists
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    if cursor.fetchone():
        print("  [i] Admin user already exists")
        return
    
    # Create admin
    from datetime import datetime
    now = datetime.now().isoformat()
    
    password = "admin123"
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    
    cursor.execute("""
        INSERT INTO users (username, full_name, password_hash, role, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, ("admin", "Administrator", password_hash, "admin", now, now))
    
    conn.commit()
    
    print("   Admin user created")
    print("     Username: admin")
    print("     Password: admin123")
    print("     [!] CHANGE THIS PASSWORD AFTER FIRST LOGIN!")

def validate_dependencies():
    """Check if all required dependencies are installed"""
    print_step(4, "Validating dependencies")
    
    required_modules = {
        'customtkinter': 'UI Framework',
        'PIL': 'Image Processing',
        'reportlab': 'PDF Generation',
        'fastapi': 'API Server',
        'uvicorn': 'ASGI Server',
        'pydantic': 'Data Validation',
        'openpyxl': 'Excel Support',
        'cv2': 'OpenCV (QR)',
        'psutil': 'Process Management',
        'requests': 'HTTP Client'
    }
    
    missing = []
    
    for module, description in required_modules.items():
        try:
            __import__(module)
            print(f"   {module:20} - {description}")
        except ImportError:
            print(f"   {module:20} - {description} - MISSING!")
            missing.append(module)
    
    if missing:
        print(f"\n  [!] {len(missing)} dependencies missing!")
        print("  Run: pip install -r requirements.txt")
        return False
    
    print("   All dependencies installed")
    return True

def create_config():
    """Create or validate configuration"""
    print_step(5, "Checking configuration")
    
    config_path = Path(__file__).parent / "config.py"
    
    if config_path.exists():
        print("   Configuration file exists")
    else:
        print("  [!] Configuration file missing!")
        print("  This shouldn't happen - config.py should be in repository")
    
    return True

def test_database():
    """Test database functionality"""
    print_step(6, "Testing database")
    
    db_path = Path(__file__).parent / "warehouse.db"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Test products table
        cursor.execute("SELECT COUNT(*) FROM products")
        products_count = cursor.fetchone()[0]
        print(f"   Products table: {products_count} entries")
        
        # Test users table
        cursor.execute("SELECT COUNT(*) FROM users")
        users_count = cursor.fetchone()[0]
        print(f"   Users table: {users_count} entries")
        
        conn.close()
        print("   Database is functional")
        return True
        
    except Exception as e:
        print(f"   Database test failed: {e}")
        return False

def final_summary():
    """Print final summary and next steps"""
    print_step(7, "Setup Complete!")
    
    print("\n" + "=" * 70)
    print("  [OK] WAREHOUSE MANAGER - SETUP SUCCESSFUL!")
    print("=" * 70)
    
    print("\n[CLIP] WHAT WAS CREATED:")
    print("   Database (warehouse.db)")
    print("   Default admin user (admin/admin123)")
    print("   Directory structure (assets, exports, logs)")
    print("   All tables (products, customers, serials, etc.)")
    
    print("\n[START] NEXT STEPS:")
    print("  1. Start the application:")
    print("     python run.py")
    print()
    print("  2. Login with:")
    print("     Username: admin")
    print("     Password: admin123")
    print()
    print("  3. [!] IMPORTANT: Change admin password after first login!")
    
    print("\n FOR MULTI-PC SETUP:")
    print("  See: DEPLOYMENT_GUIDE.md")
    
    print("\n" + "=" * 70)

def main():
    """Main setup routine"""
    print("=" * 70)
    print("  WAREHOUSE MANAGER - ONE-TIME SETUP")
    print("  Warehouse Management System")
    print("=" * 70)
    
    print("\nThis script will:")
    print("  1. Create directory structure")
    print("  2. Create database with all tables")
    print("  3. Create default admin user")
    print("  4. Validate configuration")
    print("  5. Run tests")
    
    response = input("\nProceed with setup? (Y/n): ")
    if response.lower() == 'n':
        print("\nSetup cancelled")
        return 1
    
    # Run setup steps
    try:
        create_directories()
        conn = create_database()
        
        if conn:
            create_default_user(conn)
            conn.close()

        from utils.schema import ensure_schema
        ensure_schema(Path(__file__).parent / "warehouse.db")
        
        if not validate_dependencies():
            print("\n[!] Setup incomplete - install missing dependencies first")
            return 1
        
        create_config()
        
        if not test_database():
            print("\n[!] Setup incomplete - database tests failed")
            return 1
        
        final_summary()
        
        return 0
        
    except Exception as e:
        print(f"\n Setup failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    try:
        exit_code = main()
        input("\nPress Enter to exit...")
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nSetup cancelled by user")
        sys.exit(1)
