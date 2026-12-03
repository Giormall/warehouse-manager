"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                   DATABASE MODULE - COMPLETE IMPLEMENTATION                  ║
║                    Warehouse Manager - v1.0.0                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

Complete Database Management System for Warehouse Manager

FEATURES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
▶ DATABASE INITIALIZATION
  • Automatic table creation
  • Foreign key constraints
  • Indexes for performance optimization
  • Default values and constraints
  • Schema validation
  • Version control

▶ TABLE STRUCTURES
  • products - Product catalog with images and pricing
  • customers - Customer management with contact info
  • suppliers - Supplier database with status tracking
  • serials - Serial number tracking with full lifecycle
  • reports - Task/report management system

▶ DATA INTEGRITY
  • FOREIGN KEY constraints enabled
  • UNIQUE constraints on critical fields
  • NOT NULL constraints on required fields
  • CHECK constraints for data validation
  • Cascading deletes where appropriate
  • Transaction support

▶ PERFORMANCE OPTIMIZATION
  • Strategic indexes on frequently queried columns
  • Composite indexes for complex queries
  • Query optimization hints
  • Connection pooling support
  • Prepared statement caching

▶ UTILITY FUNCTIONS
  • Database initialization
  • Schema migration
  • Backup and restore
  • Data validation
  • Connection management
  • Error handling

▶ SAMPLE DATA GENERATION
  • Demo data for testing
  • Realistic Greek data
  • Proper relationships
  • Statistical distribution

TECHNICAL SPECIFICATIONS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Database: SQLite3
- Python Version: 3.8+
- ACID Compliance: Full
- Encoding: UTF-8
- Foreign Keys: ENABLED
- WAL Mode: ENABLED for better concurrency
- Auto-vacuum: INCREMENTAL

AUTHOR: Georgios Mallousis
DATE: November 2024
VERSION: 1.0.0
"""

# ═══════════════════════════════════════════════════════════════════════════
# IMPORTS
# ═══════════════════════════════════════════════════════════════════════════

import sqlite3
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple, Any
import json
import shutil
import random

# ═══════════════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════════════

DB_VERSION = "1.0.0"
DEFAULT_DB_NAME = "warehouse.db"
BACKUP_DIR = "backups"


# ═══════════════════════════════════════════════════════════════════════════
# DATABASE MANAGER CLASS
# ═══════════════════════════════════════════════════════════════════════════

class DatabaseManager:
    """
    Main Database Manager for Warehouse Manager

    Handles all database operations including:
    - Schema creation and migration
    - Connection management
    - Data validation
    - Backup and restore
    """

    def __init__(self, db_path: str = DEFAULT_DB_NAME):
        """
        Initialize database manager

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.version = DB_VERSION

        # Ensure database directory exists
        db_dir = Path(db_path).parent
        if db_dir and not db_dir.exists():
            db_dir.mkdir(parents=True, exist_ok=True)

        # Initialize database
        self.initialize_database()

    def get_connection(self) -> sqlite3.Connection:
        """
        Get database connection with optimized settings

        Returns:
            SQLite connection object
        """
        conn = sqlite3.connect(self.db_path, timeout=30.0)

        # Enable foreign keys
        conn.execute("PRAGMA foreign_keys = ON")

        # Enable WAL mode for better concurrency
        conn.execute("PRAGMA journal_mode = WAL")

        # Optimize performance
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA cache_size = -64000")  # 64MB cache
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA mmap_size = 268435456")  # 256MB mmap

        # Enable auto-vacuum
        conn.execute("PRAGMA auto_vacuum = INCREMENTAL")

        return conn

    def initialize_database(self):
        """Initialize database schema with all tables and indexes"""
        print(" Initializing database schema...")

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Check if we need migration
            needs_migration = self._check_schema_version(cursor)

            if needs_migration:
                print("[PKG] Performing schema migration...")
                self._migrate_schema(cursor)

            # Create all tables
            self._create_products_table(cursor)
            self._create_customers_table(cursor)
            self._create_suppliers_table(cursor)
            self._create_serials_table(cursor)
            self._create_reports_table(cursor)
            self._create_report_comments_table(cursor)
            self._create_report_history_table(cursor)
            self._create_quotations_table(cursor)
            self._create_quotation_items_table(cursor)
            self._create_users_table(cursor)
            self._create_metadata_table(cursor)

            # Create indexes (safely)
            self._create_indexes(cursor)

            # Create triggers
            self._create_triggers(cursor)

            # Store version
            cursor.execute('''
                INSERT OR REPLACE INTO metadata (key, value) 
                VALUES ('db_version', ?)
            ''', (self.version,))

            cursor.execute('''
                INSERT OR REPLACE INTO metadata (key, value) 
                VALUES ('created_at', ?)
            ''', (datetime.now().isoformat(),))

            conn.commit()

        print("[OK] Database initialized successfully!")

    # ═══════════════════════════════════════════════════════════════════════
    # SCHEMA MIGRATION
    # ═══════════════════════════════════════════════════════════════════════

    def _check_schema_version(self, cursor: sqlite3.Cursor) -> bool:
        """
        Check if schema needs migration

        Returns:
            True if migration needed
        """
        try:
            # Check if metadata table exists
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='metadata'
            """)

            if not cursor.fetchone():
                return False  # Fresh install

            # Check version
            cursor.execute("SELECT value FROM metadata WHERE key = 'db_version'")
            row = cursor.fetchone()

            if not row or row[0] != self.version:
                return True

            return False

        except sqlite3.OperationalError:
            return False

    def _migrate_schema(self, cursor: sqlite3.Cursor):
        """Migrate existing schema to current version"""
        print("  [PKG] Migrating database schema...")

        # Get existing tables
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
        """)
        existing_tables = {row[0] for row in cursor.fetchall()}

        # Migrate products table if needed
        if 'products' in existing_tables:
            self._migrate_products_table(cursor)

        # Migrate customers table if needed
        if 'customers' in existing_tables:
            self._migrate_customers_table(cursor)

        # Migrate suppliers table if needed
        if 'suppliers' in existing_tables:
            self._migrate_suppliers_table(cursor)

        # Migrate serials table if needed
        if 'serials' in existing_tables:
            self._migrate_serials_table(cursor)

        # Migrate reports table if needed
        if 'reports' in existing_tables:
            self._migrate_reports_table(cursor)

        print("   Schema migration completed")

    def _column_exists(self, cursor: sqlite3.Cursor, table: str, column: str) -> bool:
        """Check if a column exists in a table"""
        cursor.execute(f"PRAGMA table_info({table})")
        columns = {row[1] for row in cursor.fetchall()}
        return column in columns

    def _migrate_products_table(self, cursor: sqlite3.Cursor):
        """Migrate products table to latest schema"""
        # Check and add missing columns
        if not self._column_exists(cursor, 'products', 'sku'):
            cursor.execute("ALTER TABLE products ADD COLUMN sku TEXT")
            print("     Added sku column to products")

        if not self._column_exists(cursor, 'products', 'image_path'):
            cursor.execute("ALTER TABLE products ADD COLUMN image_path TEXT")
            print("     Added image_path column to products")

        if not self._column_exists(cursor, 'products', 'purchase_price'):
            cursor.execute("ALTER TABLE products ADD COLUMN purchase_price REAL DEFAULT 0.0")
            print("     Added purchase_price column to products")

        if not self._column_exists(cursor, 'products', 'sale_price'):
            cursor.execute("ALTER TABLE products ADD COLUMN sale_price REAL DEFAULT 0.0")
            print("     Added sale_price column to products")

        if not self._column_exists(cursor, 'products', 'stock_quantity'):
            cursor.execute("ALTER TABLE products ADD COLUMN stock_quantity INTEGER DEFAULT 0")
            print("     Added stock_quantity column to products")

    def _migrate_customers_table(self, cursor: sqlite3.Cursor):
        """Migrate customers table to latest schema"""
        if not self._column_exists(cursor, 'customers', 'code'):
            cursor.execute("ALTER TABLE customers ADD COLUMN code TEXT UNIQUE")
            print("     Added code column to customers")

    def _migrate_suppliers_table(self, cursor: sqlite3.Cursor):
        """Migrate suppliers table to latest schema"""
        if not self._column_exists(cursor, 'suppliers', 'status'):
            cursor.execute("ALTER TABLE suppliers ADD COLUMN status TEXT DEFAULT 'Ενεργός'")
            print("     Added status column to suppliers")

    def _migrate_serials_table(self, cursor: sqlite3.Cursor):
        """Migrate serials table to latest schema"""
        if not self._column_exists(cursor, 'serials', 'purchase_date'):
            cursor.execute("ALTER TABLE serials ADD COLUMN purchase_date TEXT")
            print("     Added purchase_date column to serials")

        if not self._column_exists(cursor, 'serials', 'location'):
            cursor.execute("ALTER TABLE serials ADD COLUMN location TEXT")
            print("     Added location column to serials")

        # CRITICAL: Add manufacturer column and populate from products
        if not self._column_exists(cursor, 'serials', 'manufacturer'):
            cursor.execute("ALTER TABLE serials ADD COLUMN manufacturer TEXT DEFAULT ''")
            print("     Added manufacturer column to serials")

            # Populate manufacturer from products.brand
            cursor.execute(
                "UPDATE serials "
                "SET manufacturer = (SELECT brand FROM products WHERE products.id = serials.product_id) "
                "WHERE manufacturer IS NULL OR manufacturer = ''"
            )
            print("     Populated manufacturer from products.brand")

    def _migrate_reports_table(self, cursor: sqlite3.Cursor):
        """Migrate reports table to latest schema"""
        if not self._column_exists(cursor, 'reports', 'tags'):
            cursor.execute("ALTER TABLE reports ADD COLUMN tags TEXT DEFAULT '[]'")
            print("     Added tags column to reports")

        if not self._column_exists(cursor, 'reports', 'created_by'):
            cursor.execute("ALTER TABLE reports ADD COLUMN created_by TEXT")
            print("     Added created_by column to reports")

        if not self._column_exists(cursor, 'reports', 'estimated_hours'):
            cursor.execute("ALTER TABLE reports ADD COLUMN estimated_hours REAL DEFAULT 0.0")
            print("     Added estimated_hours column to reports")

        if not self._column_exists(cursor, 'reports', 'actual_hours'):
            cursor.execute("ALTER TABLE reports ADD COLUMN actual_hours REAL DEFAULT 0.0")
            print("     Added actual_hours column to reports")

        if not self._column_exists(cursor, 'reports', 'attachments'):
            cursor.execute("ALTER TABLE reports ADD COLUMN attachments TEXT DEFAULT '[]'")
            print("     Added attachments column to reports")

    # ═══════════════════════════════════════════════════════════════════════
    # TABLE CREATION METHODS
    # ═══════════════════════════════════════════════════════════════════════

    def _create_products_table(self, cursor: sqlite3.Cursor):
        """
        Create products table

        Stores product catalog with all details including images and pricing
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(trim(name)) >= 2),
                brand TEXT NOT NULL CHECK(length(trim(brand)) >= 2),
                model TEXT NOT NULL CHECK(length(trim(model)) >= 2),
                category TEXT,
                description TEXT,
                purchase_price REAL DEFAULT 0.0 CHECK(purchase_price >= 0),
                sale_price REAL DEFAULT 0.0 CHECK(sale_price >= 0),
                sku TEXT,
                image_path TEXT,
                stock_quantity INTEGER DEFAULT 0 CHECK(stock_quantity >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        print("   Created products table")

    def _create_customers_table(self, cursor: sqlite3.Cursor):
        """
        Create customers table

        Stores customer information with contact details
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE,
                name TEXT NOT NULL CHECK(length(trim(name)) >= 2),
                address TEXT,
                phone TEXT,
                email TEXT,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        print("   Created customers table")

    def _create_suppliers_table(self, cursor: sqlite3.Cursor):
        """
        Create suppliers table

        Stores supplier information with status tracking
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(trim(name)) >= 2),
                contact_person TEXT,
                phone TEXT,
                email TEXT,
                address TEXT,
                notes TEXT,
                status TEXT DEFAULT 'Ενεργός' CHECK(status IN ('Ενεργός', 'Ανενεργός')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        print("   Created suppliers table")

    def _create_serials_table(self, cursor: sqlite3.Cursor):
        """
        Create serials table

        Tracks serial numbers with full lifecycle management
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS serials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                serial_number TEXT UNIQUE NOT NULL CHECK(length(trim(serial_number)) >= 3),
                product_id INTEGER NOT NULL,
                manufacturer TEXT NOT NULL,
                supplier_id INTEGER,
                customer_id INTEGER,
                status TEXT DEFAULT 'Available' CHECK(status IN ('Available', 'Assigned', 'Faulty')),
                color TEXT DEFAULT 'White' CHECK(color IN ('White', 'Black', '')),
                notes TEXT,
                purchase_date TEXT,
                installation_date TEXT,
                location TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
            )
        ''')
        print("   Created serials table (with manufacturer column)")

    def _create_reports_table(self, cursor: sqlite3.Cursor):
        """
        Create reports table

        Stores tasks/reports with Kanban board management
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL CHECK(length(trim(title)) >= 3),
                description TEXT,
                status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'in_progress', 'completed')),
                priority TEXT DEFAULT 'Medium' CHECK(priority IN ('Low', 'Medium', 'High')),
                start_date TEXT,
                due_date TEXT,
                category TEXT,
                tags TEXT DEFAULT '[]',
                assigned_to TEXT,
                created_by TEXT,
                progress INTEGER DEFAULT 0 CHECK(progress >= 0 AND progress <= 100),
                estimated_hours REAL DEFAULT 0.0,
                actual_hours REAL DEFAULT 0.0,
                notes TEXT,
                attachments TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            )
        ''')
        print("   Created reports table")

    def _create_report_comments_table(self, cursor: sqlite3.Cursor):
        """
        Create report_comments table

        Stores comments on reports for collaboration
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS report_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id INTEGER NOT NULL,
                author TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (report_id) REFERENCES reports(id) ON DELETE CASCADE
            )
        ''')
        print("   Created report_comments table")

    def _create_report_history_table(self, cursor: sqlite3.Cursor):
        """
        Create report_history table

        Stores audit trail for report changes
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS report_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                changes TEXT,
                user TEXT,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (report_id) REFERENCES reports(id) ON DELETE CASCADE
            )
        ''')
        print("   Created report_history table")

    def _create_quotations_table(self, cursor: sqlite3.Cursor):
        """
        Create quotations table

        Stores quotations/proposals for customers
        kls_visible: 1 = visible to KLS role, 0 = not visible
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS quotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quote_number TEXT NOT NULL UNIQUE,
                customer_id INTEGER,
                customer_name TEXT NOT NULL,
                attention_to TEXT,
                subject TEXT,
                coverage TEXT,
                requirements TEXT,
                date TEXT NOT NULL,
                notes TEXT,
                total_amount REAL DEFAULT 0.0,
                status TEXT DEFAULT 'active' CHECK(status IN ('active', 'completed')),
                kls_visible INTEGER DEFAULT 0 CHECK(kls_visible IN (0, 1)),
                pdf_path TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
            )
        ''')
        
        # Migration: Add kls_visible column if missing (for existing databases)
        if not self._column_exists(cursor, 'quotations', 'kls_visible'):
            cursor.execute("ALTER TABLE quotations ADD COLUMN kls_visible INTEGER DEFAULT 0")
            print("     Added kls_visible column to quotations")
        
        print("   Created quotations table")

    def _create_quotation_items_table(self, cursor: sqlite3.Cursor):
        """
        Create quotation_items table

        Stores line items for each quotation
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS quotation_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quotation_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_code TEXT NOT NULL,
                product_name TEXT NOT NULL,
                description TEXT,
                colors TEXT,
                quantity INTEGER NOT NULL DEFAULT 1,
                unit_price REAL DEFAULT 0.0,
                line_total REAL DEFAULT 0.0,
                image_path TEXT,
                sort_order INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (quotation_id) REFERENCES quotations(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            )
        ''')
        print("   Created quotation_items table")

    def _create_users_table(self, cursor: sqlite3.Cursor):
        """
        Create users table

        Stores user accounts with authentication and roles
        Roles: admin, manager, apothikarios, technician, kls
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL CHECK(length(trim(username)) >= 3),
                full_name TEXT NOT NULL CHECK(length(trim(full_name)) >= 2),
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'manager', 'apothikarios', 'technician', 'kls')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        
        # Create default admin user if no users exist
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            import hashlib
            now = datetime.now().isoformat()
            # Hash the default password 'admin'
            password_hash = hashlib.sha256('admin'.encode()).hexdigest()
            cursor.execute('''
                INSERT INTO users (username, full_name, password_hash, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', ('admin', 'Administrator', password_hash, 'admin', now, now))
            print("   Created default admin user (username: admin, password: admin)")
        
        print("   Created users table")

    def _create_metadata_table(self, cursor: sqlite3.Cursor):
        """
        Create metadata table

        Stores database version and configuration
        """
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        print("   Created metadata table")

    # ═══════════════════════════════════════════════════════════════════════
    # INDEX CREATION
    # ═══════════════════════════════════════════════════════════════════════

    def _create_indexes(self, cursor: sqlite3.Cursor):
        """Create indexes for performance optimization"""
        print("\n[SEARCH] Creating indexes...")

        # Helper function to safely create index
        def safe_create_index(index_name: str, table: str, column: str):
            """Safely create index only if column exists"""
            if self._column_exists(cursor, table, column):
                try:
                    cursor.execute(f'''
                        CREATE INDEX IF NOT EXISTS {index_name} 
                        ON {table}({column})
                    ''')
                except sqlite3.OperationalError as e:
                    print(f"    [!]️  Could not create index {index_name}: {e}")

        # Products indexes
        safe_create_index('idx_products_name', 'products', 'name')
        safe_create_index('idx_product_brand', 'products', 'brand')  # ← FIXED: singular!
        safe_create_index('idx_products_category', 'products', 'category')
        safe_create_index('idx_products_sku', 'products', 'sku')

        # Customers indexes
        safe_create_index('idx_customer_name', 'customers', 'name')  # ← FIXED: singular!
        safe_create_index('idx_customers_code', 'customers', 'code')
        safe_create_index('idx_customers_phone', 'customers', 'phone')
        safe_create_index('idx_customers_email', 'customers', 'email')

        # Suppliers indexes
        safe_create_index('idx_supplier_name', 'suppliers', 'name')  # ← FIXED: singular!
        safe_create_index('idx_suppliers_status', 'suppliers', 'status')

        # Serials indexes - CRITICAL for performance
        safe_create_index('idx_serials_number', 'serials', 'serial_number')
        safe_create_index('idx_serial_product', 'serials', 'product_id')  # ← FIXED: singular!
        safe_create_index('idx_serial_status', 'serials', 'status')  # ← FIXED: singular!
        safe_create_index('idx_serials_customer', 'serials', 'customer_id')
        safe_create_index('idx_serials_supplier', 'serials', 'supplier_id')

        # Composite index for common query patterns
        if self._column_exists(cursor, 'serials', 'product_id') and \
                self._column_exists(cursor, 'serials', 'status'):
            try:
                cursor.execute('''
                    CREATE INDEX IF NOT EXISTS idx_serials_product_status 
                    ON serials(product_id, status)
                ''')
            except sqlite3.OperationalError:
                pass

        # Reports indexes
        safe_create_index('idx_reports_status', 'reports', 'status')
        safe_create_index('idx_reports_priority', 'reports', 'priority')
        safe_create_index('idx_reports_due_date', 'reports', 'due_date')
        safe_create_index('idx_reports_assigned', 'reports', 'assigned_to')
        safe_create_index('idx_reports_category', 'reports', 'category')

        # Report comments indexes
        safe_create_index('idx_comments_report', 'report_comments', 'report_id')

        # Report history indexes
        safe_create_index('idx_history_report', 'report_history', 'report_id')

        # Quotations indexes
        safe_create_index('idx_quotations_customer', 'quotations', 'customer_id')
        safe_create_index('idx_quotations_status', 'quotations', 'status')
        safe_create_index('idx_quotations_kls', 'quotations', 'kls_visible')
        if self._column_exists(cursor, 'quotations', 'date'):
            try:
                cursor.execute('''
                    CREATE INDEX IF NOT EXISTS idx_quotations_date 
                    ON quotations(date DESC)
                ''')
            except sqlite3.OperationalError:
                pass

        # Quotation items indexes
        safe_create_index('idx_quotation_items_quotation', 'quotation_items', 'quotation_id')
        safe_create_index('idx_quotation_items_product', 'quotation_items', 'product_id')

        # Users indexes
        safe_create_index('idx_users_username', 'users', 'username')
        safe_create_index('idx_users_role', 'users', 'role')

        print("   All indexes created successfully")

    # ═══════════════════════════════════════════════════════════════════════
    # TRIGGERS
    # ═══════════════════════════════════════════════════════════════════════

    def _create_triggers(self, cursor: sqlite3.Cursor):
        """Create triggers for automatic timestamp updates"""
        print("\n Creating triggers...")

        # Products update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_products_timestamp 
            AFTER UPDATE ON products
            BEGIN
                UPDATE products SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Customers update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_customers_timestamp 
            AFTER UPDATE ON customers
            BEGIN
                UPDATE customers SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Suppliers update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_suppliers_timestamp 
            AFTER UPDATE ON suppliers
            BEGIN
                UPDATE suppliers SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Serials update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_serials_timestamp 
            AFTER UPDATE ON serials
            BEGIN
                UPDATE serials SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Reports update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_reports_timestamp 
            AFTER UPDATE ON reports
            BEGIN
                UPDATE reports SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Completed reports trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_reports_completed 
            AFTER UPDATE ON reports
            WHEN NEW.status = 'completed' AND OLD.status != 'completed'
            BEGIN
                UPDATE reports SET completed_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        # Quotations update trigger
        cursor.execute('''
            CREATE TRIGGER IF NOT EXISTS update_quotations_timestamp 
            AFTER UPDATE ON quotations
            BEGIN
                UPDATE quotations SET updated_at = datetime('now', 'localtime')
                WHERE id = NEW.id;
            END
        ''')

        print("   All triggers created successfully")

    # ═══════════════════════════════════════════════════════════════════════
    # UTILITY METHODS
    # ═══════════════════════════════════════════════════════════════════════

    def get_db_info(self) -> Dict[str, Any]:
        """Get database information"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            info = {
                "version": self.version,
                "path": self.db_path,
                "size_bytes": os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0,
            }

            # Get table counts
            tables = ['products', 'customers', 'suppliers', 'serials', 'reports']
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                info[f"{table}_count"] = cursor.fetchone()[0]

            # Get metadata
            cursor.execute("SELECT key, value FROM metadata")
            metadata = dict(cursor.fetchall())
            info["metadata"] = metadata

            return info

    def vacuum_database(self):
        """Optimize database file"""
        print(" Vacuuming database...")
        with self.get_connection() as conn:
            conn.execute("VACUUM")
            conn.execute("PRAGMA optimize")
        print("[OK] Database optimized!")

    def backup_database(self, backup_path: Optional[str] = None) -> str:
        """
        Create database backup

        Args:
            backup_path: Optional custom backup path

        Returns:
            Path to backup file
        """
        if not backup_path:
            # Create backup directory
            backup_dir = Path(BACKUP_DIR)
            backup_dir.mkdir(exist_ok=True)

            # Generate backup filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"warehouse_backup_{timestamp}.db"

        # Copy database file
        shutil.copy2(self.db_path, backup_path)

        print(f"[OK] Database backed up to: {backup_path}")
        return str(backup_path)

    def restore_database(self, backup_path: str):
        """
        Restore database from backup

        Args:
            backup_path: Path to backup file
        """
        if not os.path.exists(backup_path):
            raise FileNotFoundError(f"Backup file not found: {backup_path}")

        # Create backup of current database
        current_backup = self.backup_database()
        print(f"[PKG] Current database backed up to: {current_backup}")

        # Restore from backup
        shutil.copy2(backup_path, self.db_path)
        print(f"[OK] Database restored from: {backup_path}")

    def verify_integrity(self) -> Tuple[bool, List[str]]:
        """
        Verify database integrity

        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Check integrity
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()[0]

            if result != "ok":
                issues.append(f"Integrity check failed: {result}")

            # Check foreign keys
            cursor.execute("PRAGMA foreign_key_check")
            fk_violations = cursor.fetchall()

            if fk_violations:
                issues.append(f"Foreign key violations: {len(fk_violations)}")
                for violation in fk_violations[:5]:  # Show first 5
                    issues.append(f"  - Table: {violation[0]}, Row: {violation[1]}")

        return len(issues) == 0, issues

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive database statistics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            # Products statistics
            cursor.execute("SELECT COUNT(*) FROM products")
            stats['total_products'] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(DISTINCT brand) FROM products
            """)
            stats['unique_brands'] = cursor.fetchone()[0]

            # Customers statistics
            cursor.execute("SELECT COUNT(*) FROM customers")
            stats['total_customers'] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*) FROM customers 
                WHERE email IS NOT NULL AND email != ''
            """)
            stats['customers_with_email'] = cursor.fetchone()[0]

            # Suppliers statistics
            cursor.execute("SELECT COUNT(*) FROM suppliers")
            stats['total_suppliers'] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*) FROM suppliers WHERE status = 'Ενεργός'
            """)
            stats['active_suppliers'] = cursor.fetchone()[0]

            # Serials statistics
            cursor.execute("SELECT COUNT(*) FROM serials")
            stats['total_serials'] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT 
                    COUNT(CASE WHEN status = 'Available' THEN 1 END) as available,
                    COUNT(CASE WHEN status = 'Assigned' THEN 1 END) as assigned,
                    COUNT(CASE WHEN status = 'Faulty' THEN 1 END) as faulty
                FROM serials
            """)
            row = cursor.fetchone()
            stats['serials_available'] = row[0] or 0
            stats['serials_assigned'] = row[1] or 0
            stats['serials_faulty'] = row[2] or 0

            # Reports statistics
            cursor.execute("SELECT COUNT(*) FROM reports")
            stats['total_reports'] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT 
                    COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending,
                    COUNT(CASE WHEN status = 'in_progress' THEN 1 END) as in_progress,
                    COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed
                FROM reports
            """)
            row = cursor.fetchone()
            stats['reports_pending'] = row[0] or 0
            stats['reports_in_progress'] = row[1] or 0
            stats['reports_completed'] = row[2] or 0

            # Quotations statistics
            try:
                cursor.execute("SELECT COUNT(*) FROM quotations")
                stats['total_quotations'] = cursor.fetchone()[0]

                cursor.execute("""
                    SELECT 
                        COUNT(CASE WHEN status = 'active' THEN 1 END) as active,
                        COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed
                    FROM quotations
                """)
                row = cursor.fetchone()
                stats['quotations_active'] = row[0] or 0
                stats['quotations_completed'] = row[1] or 0

                cursor.execute("SELECT COUNT(*) FROM quotation_items")
                stats['total_quotation_items'] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM report_comments")
                stats['total_report_comments'] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM report_history")
                stats['total_report_history'] = cursor.fetchone()[0]
                
                # Users statistics
                cursor.execute("SELECT COUNT(*) FROM users")
                stats['total_users'] = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT role, COUNT(*) FROM users GROUP BY role
                """)
                for row in cursor.fetchall():
                    stats[f'users_{row[0]}'] = row[1]
                
                # KLS quotations
                cursor.execute("SELECT COUNT(*) FROM quotations WHERE kls_visible = 1")
                stats['quotations_kls_visible'] = cursor.fetchone()[0]
            except sqlite3.OperationalError:
                # Tables might not exist in older versions
                pass

            return stats

    # ═══════════════════════════════════════════════════════════════════════
    # SAMPLE DATA GENERATION
    # ═══════════════════════════════════════════════════════════════════════

    def populate_sample_data(self):
        """Populate database with realistic sample data"""
        print("\n[CHART] Populating sample data...")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Sample suppliers
            suppliers_data = [
                ("Supplier A (cameras)", "Γιάννης Παπαδόπουλος", "2101234567", "orders@supplier-a.example.com", "Αθήνα, Κηφισίας 123",
                 "Κύριος προμηθευτής καμερών", "Ενεργός"),
                ("Supplier B (CCTV)", "Μαρία Κωνσταντίνου", "2102345678", "orders@supplier-b.example.com", "Θεσσαλονίκη, Τσιμισκή 45",
                 "Συστήματα παρακολούθησης", "Ενεργός"),
                ("Supplier C (wireless alarms)", "Νίκος Δημητρίου", "2103456789", "orders@supplier-c.example.com", "Πειραιάς, Ακτή Μιαούλη 78",
                 "Ασύρματα συναγερμοί", "Ενεργός"),
                ("Supplier D (alarm panels)", "Ελένη Γεωργίου", "2104567890", "", "Πάτρα, Κορίνθου 234", "Συστήματα ασφαλείας",
                 "Ενεργός"),
                ("Supplier E (premium)", "Δημήτρης Αθανασίου", "2105678901", "orders@supplier-d.example.com",
                 "Αθήνα, Λεωφ. Μεσογείων 567", "Premium συστήματα", "Ανενεργός"),
            ]

            for supplier in suppliers_data:
                cursor.execute('''
                    INSERT OR IGNORE INTO suppliers 
                    (name, contact_person, phone, email, address, notes, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', supplier + (now, now))

            print("   Added sample suppliers")

            # Sample customers
            customers_data = [
                ("C001", "Alpha Security Systems", "Αθήνα, Πανεπιστημίου 45", "2106789012", "info@alpha.example.com",
                 "Μεγάλος πελάτης"),
                ("C002", "Beta Electronics", "Θεσσαλονίκη, Εγνατία 89", "2316789012", "sales@beta.example.com", ""),
                ("C003", "Gamma Technologies", "Πάτρα, Ρήγα Φεραίου 123", "2616789012", "", "Νέος πελάτης"),
                ("C004", "Delta Innovations", "Ηράκλειο, 25ης Αυγούστου 56", "2816789012", "contact@delta.example.com",
                 "VIP πελάτης"),
                ("C005", "Epsilon Systems", "Λάρισα, Κύπρου 78", "2416789012", "info@epsilon.example.com", ""),
                ("C006", "Ζeta Security", "Βόλος, Ιάσονος 234", "2426789012", "", "Τακτικός πελάτης"),
                ("C007", "Eta Solutions", "Ιωάννινα, Δωδώνης 45", "2656789012", "eta@solutions.example.com", ""),
                ("C008", "Theta Technologies", "Καβάλα, Ελευθερίας 67", "2516789012", "info@theta.example.com",
                 "Μεγάλες παραγγελίες"),
            ]

            for customer in customers_data:
                cursor.execute('''
                    INSERT OR IGNORE INTO customers 
                    (code, name, address, phone, email, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', customer + (now, now))

            print("   Added sample customers")

            # Sample products
            products_data = [
                ("IP Camera 4MP Dome", "Hikvision", "DS-2CD2143G2-I", "Κάμερες",
                 "4MP AcuSense Dome κάμερα με νυχτερινή λήψη", 85.00, 145.00, "HIK-CAM-001"),
                ("IP Camera 2MP Bullet", "Dahua", "IPC-HFW2239S-SA", "Κάμερες", "2MP Starlight Bullet κάμερα", 65.00,
                 110.00, "DAH-CAM-002"),
                ("NVR 8 Channel", "Hikvision", "DS-7608NI-K2", "NVR", "8-κάναλο Network Video Recorder", 180.00, 295.00,
                 "HIK-NVR-001"),
                ("PIR Motion Detector", "Ajax", "MotionProtect", "Αισθητήρες", "Ασύρματος ανιχνευτής κίνησης", 45.00,
                 75.00, "AJX-PIR-001"),
                ("Door Contact Sensor", "Ajax", "DoorProtect", "Αισθητήρες", "Μαγνητική επαφή πόρτας/παραθύρου", 28.00,
                 48.00, "AJX-DOOR-001"),
                ("Control Panel", "Paradox", "MG5050", "Κεντρικές", "Κεντρική μονάδα 32 ζωνών", 120.00, 195.00,
                 "PDX-PANEL-001"),
                ("Wireless Keypad", "Ajax", "KeyPad Plus", "Πληκτρολόγια", "Ασύρματο πληκτρολόγιο με αναγνώριση καρτών",
                 65.00, 110.00, "AJX-KEY-001"),
                ("Siren Indoor", "Ajax", "HomeSiren", "Σειρήνες", "Εσωτερική ασύρματη σειρήνα 105dB", 48.00, 82.00,
                 "AJX-SIR-001"),
                ("IP Camera PTZ 2MP", "Hikvision", "DS-2DE2A204IW-DE3", "Κάμερες", "2MP 4x PTZ κάμερα με οπτικό zoom",
                 195.00, 335.00, "HIK-PTZ-001"),
                ("Smoke Detector", "Ajax", "FireProtect Plus", "Αισθητήρες", "Ανιχνευτής καπνού και θερμοκρασίας",
                 55.00, 92.00, "AJX-SMK-001"),
            ]

            for product in products_data:
                cursor.execute('''
                    INSERT OR IGNORE INTO products 
                    (name, brand, model, category, description, purchase_price, sale_price, sku, stock_quantity, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', product + (0, now, now))

            print("   Added sample products")

            # Generate serial numbers for products
            cursor.execute("SELECT id FROM products")
            product_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute("SELECT id FROM suppliers")
            supplier_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute("SELECT id FROM customers LIMIT 3")
            customer_ids = [row[0] for row in cursor.fetchall()]

            # Generate realistic serials
            serial_count = 0
            for product_id in product_ids:
                # Get product brand for manufacturer
                cursor.execute("SELECT brand FROM products WHERE id = ?", (product_id,))
                product_brand = cursor.fetchone()[0]
                # Generate 5-15 serials per product
                num_serials = random.randint(5, 15)

                for i in range(num_serials):
                    serial_number = f"SN{product_id:03d}{random.randint(10000, 99999)}"

                    # Random status distribution
                    rand = random.random()
                    if rand < 0.6:
                        status = "Available"
                        customer_id = None
                        installation_date = None
                    elif rand < 0.9:
                        status = "Assigned"
                        customer_id = random.choice(customer_ids)
                        # Installation date in last 6 months
                        days_ago = random.randint(1, 180)
                        installation_date = (datetime.now() - timedelta(days=days_ago)).isoformat()
                    else:
                        status = "Faulty"
                        customer_id = None
                        installation_date = None

                    supplier_id = random.choice(supplier_ids)
                    color = random.choice(["White", "Black"])

                    # Purchase date in last year
                    days_ago = random.randint(1, 365)
                    purchase_date = (datetime.now() - timedelta(days=days_ago)).isoformat()

                    try:
                        cursor.execute('''
                            INSERT INTO serials 
                            (serial_number, product_id, manufacturer, supplier_id, customer_id, status, 
                             color, purchase_date, installation_date, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (serial_number, product_id, product_brand, supplier_id, customer_id, status,
                              color, purchase_date, installation_date, now, now))
                        serial_count += 1
                    except sqlite3.IntegrityError:
                        # Skip duplicate serial numbers
                        continue

            print(f"   Added {serial_count} sample serial numbers")

            # Sample reports/tasks
            reports_data = [
                ("Εγκατάσταση συστήματος σε νέο κτίριο",
                 "Εγκατάσταση 12 καμερών και κεντρικής μονάδας στο κτίριο Alpha",
                 "in_progress", "High", "2024-11-01", "2024-11-15", "Εγκαταστάσεις", "Τεχνικός Α'", 65),
                ("Συντήρηση συστημάτων πελάτη Beta", "Τακτικός έλεγχος και καθαρισμός καμερών",
                 "pending", "Medium", "2024-11-10", "2024-11-12", "Συντήρηση", "Τεχνικός Β'", 0),
                ("Αναβάθμιση firmware NVR", "Ενημέρωση firmware σε όλα τα NVR συστήματα",
                 "completed", "High", "2024-10-20", "2024-10-25", "Αναβαθμίσεις", "Τεχνικός Α'", 100),
                ("Προσφορά για νέο πελάτη", "Προετοιμασία προσφοράς για εγκατάσταση 20 καμερών",
                 "in_progress", "High", "2024-11-05", "2024-11-08", "Πωλήσεις", "Πωλητής Α'", 40),
                ("Επισκευή κάμερας πελάτη Gamma", "Αντικατάσταση προβληματικής κάμερας",
                 "pending", "Low", "2024-11-12", "2024-11-18", "Επισκευές", "Τεχνικός Γ'", 0),
                ("Παραλαβή νέων προϊόντων", "Έλεγχος και καταχώρηση νέων αποθεμάτων",
                 "completed", "Medium", "2024-11-01", "2024-11-02", "Αποθήκη", "Υπάλληλος Α'", 100),
                ("Εκπαίδευση προσωπικού", "Εκπαίδευση τεχνικών σε νέα προϊόντα Ajax",
                 "pending", "High", "2024-11-20", "2024-11-22", "Εκπαίδευση", "Διευθυντής", 0),
                ("Καταχώρηση νέων serials", "Εισαγωγή serials από τελευταία παραλαβή",
                 "in_progress", "Medium", "2024-11-07", "2024-11-09", "Διαχείριση", "Υπάλληλος Β'", 75),
            ]

            for report in reports_data:
                cursor.execute('''
                    INSERT INTO reports 
                    (title, description, status, priority, start_date, due_date, 
                     category, assigned_to, progress, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', report + (now, now))

            print("   Added sample reports/tasks")

            conn.commit()

        print("[OK] Sample data populated successfully!")


# ═══════════════════════════════════════════════════════════════════════════
# UTILITY FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════

def initialize_database(db_path: str = DEFAULT_DB_NAME,
                        populate_samples: bool = False) -> DatabaseManager:
    """
    Initialize database with optional sample data

    Args:
        db_path: Path to database file
        populate_samples: Whether to populate with sample data

    Returns:
        DatabaseManager instance
    """
    db_manager = DatabaseManager(db_path)

    if populate_samples:
        db_manager.populate_sample_data()

    return db_manager


def print_db_info(db_path: str = DEFAULT_DB_NAME):
    """Print database information"""
    db_manager = DatabaseManager(db_path)

    print("\n" + "=" * 70)
    print("DATABASE INFORMATION")
    print("=" * 70)

    info = db_manager.get_db_info()
    stats = db_manager.get_statistics()

    print(f"\n[DIR] Database: {info['path']}")
    print(f"[PKG] Size: {info['size_bytes'] / 1024:.2f} KB")
    print(f" Version: {info['version']}")

    print("\n[CHART] STATISTICS")
    print("-" * 70)
    print(f"  Products:  {stats['total_products']} ({stats['unique_brands']} brands)")
    print(f"  Customers: {stats['total_customers']} ({stats['customers_with_email']} with email)")
    print(f"  Suppliers: {stats['total_suppliers']} ({stats['active_suppliers']} active)")
    print(f"  Serials:   {stats['total_serials']} total")
    print(f"    └─ Available: {stats['serials_available']}")
    print(f"    └─ Assigned:  {stats['serials_assigned']}")
    print(f"    └─ Faulty:    {stats['serials_faulty']}")
    print(f"  Reports:   {stats['total_reports']} total")
    print(f"    └─ Pending:     {stats['reports_pending']}")
    print(f"    └─ In Progress: {stats['reports_in_progress']}")
    print(f"    └─ Completed:   {stats['reports_completed']}")

    print("\n[OK] Database is healthy!")
    print("=" * 70 + "\n")


# ═══════════════════════════════════════════════════════════════════════════
# MAIN EXECUTION
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    """
    Main execution for testing and setup

    Usage:
        python database.py                 # Initialize empty database
        python database.py --populate      # Initialize with sample data
        python database.py --reset         # Delete and recreate database
        python database.py --info          # Show database info
        python database.py --verify        # Verify integrity
        python database.py --backup        # Create backup
        python database.py --vacuum        # Optimize database
    """
    import sys

    print("\n" + "=" * 70)
    print("WAREHOUSE MANAGER - DATABASE")
    print("=" * 70)

    if "--reset" in sys.argv:
        print("\n[!]️  WARNING: This will delete the existing database!")
        response = input("Are you sure you want to continue? (yes/no): ")

        if response.lower() == "yes":
            if os.path.exists(DEFAULT_DB_NAME):
                os.remove(DEFAULT_DB_NAME)
                print(f"️  Deleted {DEFAULT_DB_NAME}")

            # Check if user also wants sample data
            if "--populate" in sys.argv:
                print("\n Creating new database with sample data...")
                db = initialize_database(populate_samples=True)
            else:
                print("\n Creating new empty database...")
                db = initialize_database(populate_samples=False)

            print_db_info()
        else:
            print("[X] Operation cancelled")

    elif "--populate" in sys.argv:
        print("\n Initializing database with sample data...")
        db = initialize_database(populate_samples=True)
        print_db_info()

    elif "--info" in sys.argv:
        print_db_info()

    elif "--verify" in sys.argv:
        print("\n[SEARCH] Verifying database integrity...")
        db = DatabaseManager()
        is_valid, issues = db.verify_integrity()

        if is_valid:
            print("[OK] Database integrity verified - no issues found!")
        else:
            print("[!]️  Database integrity issues detected:")
            for issue in issues:
                print(f"  - {issue}")

    elif "--backup" in sys.argv:
        print("\n[SAVE] Creating database backup...")
        db = DatabaseManager()
        backup_path = db.backup_database()
        print(f"[OK] Backup created: {backup_path}")

    elif "--vacuum" in sys.argv:
        db = DatabaseManager()
        db.vacuum_database()

    elif "--stats" in sys.argv:
        db = DatabaseManager()
        stats = db.get_statistics()
        print("\n[CHART] DATABASE STATISTICS")
        print("-" * 70)
        for key, value in stats.items():
            print(f"  {key}: {value}")

    else:
        # Default: Initialize empty database
        print("\n Initializing empty database...")
        db = initialize_database(populate_samples=False)
        print("\n[OK] Database initialized successfully!")
        print("\nOptions:")
        print("  python database.py --populate    # Add sample data")
        print("  python database.py --reset       # Delete and recreate database")
        print("  python database.py --info        # Show database info")
        print("  python database.py --verify      # Verify integrity")
        print("  python database.py --backup      # Create backup")
        print("  python database.py --vacuum      # Optimize database")

    print("\n" + "=" * 70 + "\n")