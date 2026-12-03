"""
Main Entry Point for Warehouse Manager
Handles application startup with single instance enforcement (mutex)
AND integrated API server management

Features:
- Single instance enforcement using file-based mutex
- Integrated API server (auto-start/stop)
- Process ID tracking
- Clean startup and shutdown
- Error handling and logging
- Configuration validation
"""

import sys
import os
from pathlib import Path
import atexit
import subprocess
import time
import socket

# Workaround for Python 3.13 tkinter circular import issue
try:
    from tkinter import messagebox
except ImportError:
    # Fallback for Python 3.13 compatibility
    import tkinter
    messagebox = tkinter.messagebox


# ============================================================================
# SERVER MANAGEMENT
# ============================================================================

class ServerManager:
    """
    Manages the integrated API server
    Starts server on app launch, stops on app close
    """

    def __init__(self, server_script: str, port: int = 8443):
        self.server_script = server_script
        self.port = port
        self.process = None
        self.is_running = False

    def start(self) -> bool:
        """Start the API server"""
        try:
            # Check if port is already in use
            if self._is_port_in_use(self.port):
                print(f"[!] Port {self.port} is already in use!")
                return False

            # Start server as subprocess
            print(f"[*] Starting API server on port {self.port}...")

            # Use pythonw to hide console window (Windows)
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            else:
                startupinfo = None

            self.process = subprocess.Popen(
                [sys.executable, self.server_script],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )

            # Wait for server to start (max 5 seconds)
            for i in range(50):
                if self._is_server_ready():
                    self.is_running = True
                    print(f"[OK] API server started successfully!")
                    print(f"[OK] Server URL: https://localhost:{self.port}")
                    return True
                time.sleep(0.1)

            # Server didn't start in time
            self.stop()
            print("[X] Server failed to start in time")
            return False

        except Exception as e:
            print(f"[X] Error starting server: {e}")
            return False

    def stop(self):
        """Stop the API server"""
        if self.process:
            try:
                print("[STOP] Stopping API server...")
                self.process.terminate()

                # Wait up to 3 seconds for graceful shutdown
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    # Force kill if not stopped
                    self.process.kill()
                    self.process.wait()

                print("[OK] API server stopped")
                self.is_running = False

            except Exception as e:
                print(f"[!] Error stopping server: {e}")

    def _is_port_in_use(self, port: int) -> bool:
        """Check if a port is already in use"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('localhost', port))
                return False
            except OSError:
                return True

    def _is_server_ready(self) -> bool:
        """Check if server is ready to accept connections"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                result = s.connect_ex(('localhost', self.port))
                return result == 0
        except Exception:
            return False


# ============================================================================
# MOBILE SERVER MANAGER
# ============================================================================

class MobileServerManager:
    """
    Manages the mobile app HTTP server
    Starts HTTP server for mobile frontend on app launch, stops on app close
    """

    def __init__(self, mobile_dir: str, port: int = 8080):
        self.mobile_dir = mobile_dir
        self.port = port
        self.process = None
        self.is_running = False

    def start(self) -> bool:
        """Start the mobile HTTP server"""
        try:
            # Check if mobile directory exists
            if not os.path.exists(self.mobile_dir):
                print(f"[!] Mobile directory not found: {self.mobile_dir}")
                return False

            # Check if port is already in use
            if self._is_port_in_use(self.port):
                print(f"[!] Port {self.port} is already in use!")
                return False

            # Start HTTP server as subprocess
            print(f"[*] Starting mobile HTTP server on port {self.port}...")

            # Use pythonw to hide console window (Windows)
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            else:
                startupinfo = None

            # Start HTTP server in mobile directory - bind to all interfaces
            self.process = subprocess.Popen(
                [sys.executable, "-m", "http.server", str(self.port), "--bind", "0.0.0.0"],
                cwd=self.mobile_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )

            # Wait for server to start (max 3 seconds)
            for i in range(30):
                if self._is_server_ready():
                    self.is_running = True
                    print(f"[OK] Mobile server started successfully!")
                    print(f"[MOBILE] Mobile App: http://localhost:{self.port}")
                    return True
                time.sleep(0.1)

            # Server didn't start in time
            self.stop()
            print("[X] Mobile server failed to start in time")
            return False

        except Exception as e:
            print(f"[X] Error starting mobile server: {e}")
            return False

    def stop(self):
        """Stop the mobile HTTP server"""
        if self.process:
            try:
                print("[STOP] Stopping mobile HTTP server...")
                self.process.terminate()

                # Wait up to 3 seconds for graceful shutdown
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    # Force kill if not stopped
                    self.process.kill()
                    self.process.wait()

                self.is_running = False
                print("[OK] Mobile server stopped")

            except Exception as e:
                print(f"[!] Error stopping mobile server: {e}")

    def _is_port_in_use(self, port: int) -> bool:
        """Check if a port is already in use"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("localhost", port))
                return False
            except OSError:
                return True

    def _is_server_ready(self) -> bool:
        """Check if the mobile HTTP server is ready to accept connections"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.1)
                result = s.connect_ex(("localhost", self.port))
                return result == 0
        except Exception:
            return False


# ============================================================================
# HTTPS MOBILE SERVER MANAGER (for camera access)
# ============================================================================

class HTTPSMobileServerManager:
    """
    Manages HTTPS server for mobile app (required for camera access)
    """

    def __init__(self, mobile_dir: str, port: int = 8443):
        self.mobile_dir = mobile_dir
        self.port = port
        self.process = None
        self.is_running = False
        self.base_dir = Path(mobile_dir).parent.parent
        self.cert_file = self.base_dir / "cert.pem"
        self.key_file = self.base_dir / "key.pem"

    def _generate_certificate(self) -> bool:
        """Generate self-signed certificate if not exists"""
        if self.cert_file.exists() and self.key_file.exists():
            return True

        try:
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.backends import default_backend
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.hazmat.primitives import serialization
            import datetime
            import ipaddress

            print("   Generating SSL certificate...")

            # Generate key
            key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
                backend=default_backend()
            )

            # Get local IP
            hostname = socket.gethostname()
            try:
                local_ip = socket.gethostbyname(hostname)
            except:
                local_ip = "192.168.1.1"

            # Generate certificate
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COMMON_NAME, "Warehouse Manager Server"),
            ])

            cert = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(issuer)
                .public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(datetime.datetime.utcnow())
                .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
                .add_extension(
                    x509.SubjectAlternativeName([
                        x509.DNSName("localhost"),
                        x509.DNSName(hostname),
                        x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                        x509.IPAddress(ipaddress.IPv4Address(local_ip)),
                    ]),
                    critical=False,
                )
                .sign(key, hashes.SHA256(), default_backend())
            )

            # Write files
            with open(self.key_file, "wb") as f:
                f.write(key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.TraditionalOpenSSL,
                    encryption_algorithm=serialization.NoEncryption()
                ))

            with open(self.cert_file, "wb") as f:
                f.write(cert.public_bytes(serialization.Encoding.PEM))

            print(f"   Certificate created for: localhost, {hostname}, {local_ip}")
            return True

        except ImportError:
            print("   cryptography library not found - HTTPS disabled")
            print("   Install with: pip install cryptography")
            return False
        except Exception as e:
            print(f"   Certificate generation failed: {e}")
            return False

    def start(self) -> bool:
        """Start the HTTPS mobile server"""
        try:
            # Check if mobile directory exists
            if not os.path.exists(self.mobile_dir):
                print(f"      Mobile directory not found: {self.mobile_dir}")
                return False

            # Generate certificate if needed
            if not self._generate_certificate():
                return False

            # Check if port is already in use
            if self._is_port_in_use(self.port):
                print(f"      Port {self.port} is already in use!")
                return False

            print(f"   Starting HTTPS mobile server on port {self.port}...")

            # Use pythonw to hide console window (Windows)
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            else:
                startupinfo = None

            # Start HTTPS server script
            https_script = self.base_dir / "scripts" / "https_mobile_server.py"
            if https_script.exists():
                self.process = subprocess.Popen(
                    [sys.executable, str(https_script), str(self.port)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    startupinfo=startupinfo,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
            else:
                # Inline HTTPS server
                self.process = subprocess.Popen(
                    [sys.executable, "-c", f'''
import http.server
import ssl
import os
os.chdir(r"{self.mobile_dir}")
server = http.server.HTTPServer(("0.0.0.0", {self.port}), http.server.SimpleHTTPRequestHandler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(r"{self.cert_file}", r"{self.key_file}")
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
'''],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    startupinfo=startupinfo,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )

            # Wait for server to start
            for i in range(30):
                if self._is_server_ready():
                    self.is_running = True
                    
                    # Get local IP for display
                    try:
                        local_ip = socket.gethostbyname(socket.gethostname())
                    except:
                        local_ip = "[YOUR-IP]"
                    
                    print(f"   HTTPS Mobile: https://{local_ip}:{self.port}")
                    return True
                time.sleep(0.1)

            self.stop()
            print("   HTTPS server failed to start")
            return False

        except Exception as e:
            print(f"   Error starting HTTPS server: {e}")
            return False

    def stop(self):
        """Stop the HTTPS server"""
        if self.process:
            try:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
                self.is_running = False
            except Exception as e:
                print(f"      Error stopping HTTPS server: {e}")

    def _is_port_in_use(self, port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("localhost", port))
                return False
            except OSError:
                return True

    def _is_server_ready(self) -> bool:
        try:
            import ssl
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                s = context.wrap_socket(s, server_hostname="localhost")
                result = s.connect_ex(("localhost", self.port))
                return result == 0
        except:
            # Fallback - just check if port is open
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.1)
                    result = s.connect_ex(("localhost", self.port))
                    return result == 0
            except:
                return False


# ============================================================================
# SINGLE INSTANCE MUTEX
# ============================================================================

class ApplicationMutex:
    """
    File-based mutex for single instance enforcement
    Ensures only one instance of the application runs at a time
    """

    def __init__(self, mutex_file: Path):
        self.mutex_file = mutex_file
        self.is_owner = False
        self.pid = os.getpid()

    def acquire(self) -> bool:
        """
        Try to acquire the mutex (lock)
        Returns True if successful, False if another instance is running
        """
        try:
            # Check if mutex file exists
            if self.mutex_file.exists():
                # Read existing PID
                try:
                    with open(self.mutex_file, 'r') as f:
                        existing_pid = int(f.read().strip())

                    # Check if process with that PID exists
                    if self._process_exists(existing_pid):
                        # Another instance is running
                        return False
                    else:
                        # Stale lock file, remove it
                        self.mutex_file.unlink()
                except (ValueError, IOError):
                    # Corrupted lock file, remove it
                    try:
                        self.mutex_file.unlink()
                    except:
                        pass

            # Create new lock file with our PID
            with open(self.mutex_file, 'w') as f:
                f.write(str(self.pid))

            self.is_owner = True
            return True

        except Exception as e:
            print(f"Error acquiring mutex: {e}")
            return False

    def release(self):
        """Release the mutex (unlock)"""
        if self.is_owner:
            try:
                if self.mutex_file.exists():
                    # Verify it's our lock file
                    with open(self.mutex_file, 'r') as f:
                        pid = int(f.read().strip())

                    if pid == self.pid:
                        self.mutex_file.unlink()
                        self.is_owner = False
            except Exception as e:
                print(f"Error releasing mutex: {e}")

    def _process_exists(self, pid: int) -> bool:
        """
        Check if a process with given PID exists
        Cross-platform implementation
        """
        try:
            # Try using psutil first (more reliable)
            try:
                import psutil
                return psutil.pid_exists(pid)
            except ImportError:
                pass

            # Fallback: platform-specific checks
            if sys.platform == "win32":
                # Windows
                import ctypes
                kernel32 = ctypes.windll.kernel32
                PROCESS_QUERY_INFORMATION = 0x0400
                handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, 0, pid)
                if handle:
                    kernel32.CloseHandle(handle)
                    return True
                return False
            else:
                # Unix-like (Linux, macOS)
                try:
                    os.kill(pid, 0)
                    return True
                except OSError:
                    return False

        except Exception:
            # If we can't determine, assume process doesn't exist
            return False


# ============================================================================
# LOGGING SETUP
# ============================================================================

def setup_logging():
    """Setup application logging"""
    try:
        import logging
        from logging.handlers import RotatingFileHandler
        import config

        # Create logger
        logger = logging.getLogger('WarehouseManager')
        logger.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))

        # Create handlers
        # File handler
        file_handler = RotatingFileHandler(
            config.LOG_FILE,
            maxBytes=config.LOG_MAX_BYTES,
            backupCount=config.LOG_BACKUP_COUNT
        )
        file_handler.setLevel(logging.DEBUG)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        # Add handlers
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

        return logger

    except Exception as e:
        print(f"Error setting up logging: {e}")
        return None


# ============================================================================
# CONFIGURATION CHECK
# ============================================================================

def check_configuration():
    """Check if configuration is valid"""
    try:
        import config

        # Validate configuration
        if not config.validate_config():
            messagebox.showerror(
                "Configuration Error",
                "Application configuration is invalid.\n\n"
                "Please check config.py and ensure all paths are correct."
            )
            return False

        return True

    except Exception as e:
        messagebox.showerror(
            "Configuration Error",
            f"Failed to load configuration:\n\n{str(e)}"
        )
        return False


# ============================================================================
# DEPENDENCY CHECK
# ============================================================================

def check_dependencies():
    """Check if all required dependencies are installed"""
    missing = []

    try:
        import customtkinter
    except ImportError:
        missing.append("customtkinter")

    try:
        from PIL import Image
    except ImportError:
        missing.append("Pillow")

    try:
        import sqlite3
    except ImportError:
        missing.append("sqlite3 (should be built-in)")

    if missing:
        messagebox.showerror(
            "Missing Dependencies",
            f"The following required packages are missing:\n\n"
            f"{', '.join(missing)}\n\n"
            f"Please install them using:\n"
            f"pip install {' '.join(missing)}"
        )
        return False

    return True


# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

def initialize_database():
    """Initialize database if it doesn't exist"""
    try:
        import config
        import sqlite3

        if not config.DB_PATH.exists():
            print("Creating new database...")

            # Create database connection
            conn = sqlite3.connect(config.DB_PATH)
            cursor = conn.cursor()

            # Create tables (basic schema)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    brand TEXT NOT NULL,
                    model TEXT NOT NULL,
                    category TEXT,
                    description TEXT,
                    purchase_price REAL DEFAULT 0.0,
                    sale_price REAL DEFAULT 0.0,
                    sku TEXT,
                    image_path TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS serials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    serial_number TEXT UNIQUE NOT NULL,
                    product_id INTEGER NOT NULL,
                    supplier_id INTEGER,
                    customer_id INTEGER,
                    status TEXT DEFAULT 'Available',
                    color TEXT DEFAULT 'White',
                    notes TEXT,
                    purchase_date TEXT,
                    installation_date TEXT,
                    location TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(id),
                    FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE,
                    name TEXT NOT NULL,
                    address TEXT,
                    phone TEXT,
                    email TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS suppliers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    contact_person TEXT,
                    phone TEXT,
                    email TEXT,
                    address TEXT,
                    notes TEXT,
                    status TEXT DEFAULT 'Ενεργός',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            ''')

            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_product_brand ON products(brand)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_serial_status ON serials(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_serial_product ON serials(product_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_customer_name ON customers(name)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_supplier_name ON suppliers(name)')

            conn.commit()
            conn.close()

            print("Database created successfully!")

        # Ensure performance indexes, triggers, and schema fixes on every startup
        from utils.schema import ensure_schema
        ensure_schema(config.DB_PATH)
        _ensure_indexes(config.DB_PATH)
        _ensure_stock_triggers(config.DB_PATH)
        _migrate_total_amount(config.DB_PATH)

        return True

    except Exception as e:
        messagebox.showerror(
            "Database Error",
            f"Failed to initialize database:\n\n{str(e)}"
        )
        return False


def _ensure_indexes(db_path):
    """Apply all performance indexes; CREATE INDEX IF NOT EXISTS is idempotent."""
    import sqlite3
    indexes = [
        ("idx_serial_product",      "serials",     "product_id"),
        ("idx_serials_customer",     "serials",     "customer_id"),
        ("idx_serial_status",        "serials",     "status"),
        ("idx_serials_number",       "serials",     "serial_number"),
        ("idx_quotations_customer",  "quotations",  "customer_id"),
        ("idx_quotations_status",    "quotations",  "status"),
        ("idx_tasks_status",         "tasks",       "status"),
        ("idx_tasks_priority",       "tasks",       "priority"),
        ("idx_products_sku",         "products",    "sku"),
        ("idx_products_category",    "products",    "category"),
        ("idx_customers_code",       "customers",   "code"),
    ]
    try:
        conn = sqlite3.connect(db_path)
        for name, table, col in indexes:
            conn.execute(
                f"CREATE INDEX IF NOT EXISTS {name} ON {table}({col})"
            )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[!] Index migration warning: {e}")


def _ensure_stock_triggers(db_path):
    """Create triggers that keep products.stock_quantity in sync with serials.

    stock_quantity always reflects the count of Available serials for that product,
    so the mobile API and any direct DB reads are never stale.
    """
    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TRIGGER IF NOT EXISTS trg_stock_after_insert
        AFTER INSERT ON serials
        BEGIN
            UPDATE products
            SET stock_quantity = (
                SELECT COUNT(*) FROM serials
                WHERE product_id = NEW.product_id AND status = 'Available'
            )
            WHERE id = NEW.product_id;
        END;

        CREATE TRIGGER IF NOT EXISTS trg_stock_after_update
        AFTER UPDATE ON serials
        BEGIN
            UPDATE products
            SET stock_quantity = (
                SELECT COUNT(*) FROM serials
                WHERE product_id = NEW.product_id AND status = 'Available'
            )
            WHERE id = NEW.product_id;
            -- Also recalculate old product if the serial moved to a different product
            UPDATE products
            SET stock_quantity = (
                SELECT COUNT(*) FROM serials
                WHERE product_id = OLD.product_id AND status = 'Available'
            )
            WHERE id = OLD.product_id AND OLD.product_id != NEW.product_id;
        END;

        CREATE TRIGGER IF NOT EXISTS trg_stock_after_delete
        AFTER DELETE ON serials
        BEGIN
            UPDATE products
            SET stock_quantity = (
                SELECT COUNT(*) FROM serials
                WHERE product_id = OLD.product_id AND status = 'Available'
            )
            WHERE id = OLD.product_id;
        END;
    """)
    conn.commit()
    conn.close()


def _migrate_total_amount(db_path):
    """Migrate quotations.total_amount from TEXT to REAL (idempotent).

    The column was created as TEXT DEFAULT '0' in early schema versions.
    Sorting and SUM work incorrectly on text values ('9' > '10').
    """
    import sqlite3
    try:
        conn = sqlite3.connect(db_path)
        col_type = conn.execute(
            "SELECT type FROM pragma_table_info('quotations') WHERE name='total_amount'"
        ).fetchone()
        if col_type and col_type[0].upper() == 'REAL':
            conn.close()
            return  # Already correct type, nothing to do

        conn.execute("ALTER TABLE quotations ADD COLUMN total_amount_real REAL DEFAULT 0.0")
        conn.execute(
            "UPDATE quotations SET total_amount_real = CAST(NULLIF(TRIM(CAST(total_amount AS TEXT)), '') AS REAL)"
        )
        conn.execute("ALTER TABLE quotations DROP COLUMN total_amount")
        conn.execute("ALTER TABLE quotations RENAME COLUMN total_amount_real TO total_amount")
        conn.commit()
        conn.close()
        print("[OK] Migrated quotations.total_amount TEXT -> REAL")
    except Exception as e:
        print(f"[!] total_amount migration warning: {e}")


# ============================================================================
# APPLICATION STARTUP
# ============================================================================

def main():
    """
    Main application entry point
    Handles startup sequence with mutex enforcement and integrated server
    """

    # Print startup banner
    print("=" * 60)
    print("Warehouse Management System")
    print("Version 1.0.0 (Multi-User Edition)")
    print("=" * 60)
    print()

    # Setup logging
    logger = setup_logging()
    if logger:
        logger.info("Application starting...")

    # Server manager (will be initialized later)
    server_manager = None

    try:
        # Import configuration
        import config

        # Check configuration
        if not check_configuration():
            sys.exit(1)

        # Check dependencies
        if not check_dependencies():
            sys.exit(1)

        # Initialize database
        if not initialize_database():
            sys.exit(1)

        # Create mutex
        mutex = ApplicationMutex(config.MUTEX_FILE)

        # Try to acquire mutex
        if not mutex.acquire():
            messagebox.showerror(
                "Εφαρμογή Ενεργή",
                "Η εφαρμογή Warehouse Manager τρέχει ήδη!\n\n"
                "Μόνο μία εκτέλεση επιτρέπεται ταυτόχρονα.\n\n"
                "Αν η εφαρμογή δεν είναι ορατή, ελέγξτε το Task Manager."
            )
            if logger:
                logger.warning("Another instance is already running")
            sys.exit(1)

        if logger:
            logger.info(f"Mutex acquired (PID: {mutex.pid})")

        # Start integrated API server (HTTPS on port 8443)
        # This server also serves the mobile app at /mobile/
        server_script = Path(__file__).parent / "server.py"
        if server_script.exists():
            server_manager = ServerManager(str(server_script), port=8443)
            server_started = server_manager.start()

            if server_started:
                if logger:
                    logger.info("API server started successfully (HTTPS)")
            else:
                if logger:
                    logger.warning("API server failed to start (continuing anyway)")
                print("[!] Warning: API server did not start. Multi-user features disabled.")
        else:
            print(f"[!] Server script not found at: {server_script}")
            if logger:
                logger.warning(f"Server script not found: {server_script}")

        # Register cleanup on exit
        def cleanup():
            if logger:
                logger.info("Application shutting down...")

            # Stop server
            if server_manager:
                server_manager.stop()

            # Release mutex
            mutex.release()

            if logger:
                logger.info("Cleanup complete")

        atexit.register(cleanup)

        # Import and create main window
        print("Loading main window...")
        from ui.desktop.main_window import MainWindow

        # Create application
        app = MainWindow(db_path=str(config.DB_PATH))

        if logger:
            logger.info("Main window created successfully")

        print("Application started successfully!")
        print(f"Database: {config.DB_PATH}")
        if server_manager and server_manager.is_running:
            # Get local IP for mobile access
            try:
                hostname = socket.gethostname()
                local_ip = socket.gethostbyname(hostname)
            except:
                local_ip = "YOUR-IP"
            print(f"API Server (HTTPS): https://localhost:8443")
            print(f"Mobile App: https://{local_ip}:8443/mobile/")
        print()

        # Run application
        app.mainloop()

        if logger:
            logger.info("Application closed normally")

    except KeyboardInterrupt:
        print("\nApplication interrupted by user")
        if logger:
            logger.info("Application interrupted by user")
        sys.exit(0)

    except Exception as e:
        error_msg = f"Fatal error during startup:\n\n{str(e)}"
        print(f"\nERROR: {error_msg}")

        if logger:
            logger.error(f"Fatal error: {e}", exc_info=True)

        messagebox.showerror(
            "Σφάλμα Εκκίνησης",
            f"Η εφαρμογή απέτυχε να ξεκινήσει:\n\n{str(e)}\n\n"
            f"Ελέγξτε το αρχείο log για περισσότερες λεπτομέρειες."
        )
        sys.exit(1)


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    main()