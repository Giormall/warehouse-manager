# server.py
"""
Warehouse Manager API Server
Multi-user warehouse management system with REST API

Run with: python server.py
Access at: https://localhost:8443
API docs: https://localhost:8443/docs
"""

import logging
import logging.handlers
import os
import sys

# ── Logging (file + console, matches desktop app log location) ──────────────
_LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(_LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.handlers.RotatingFileHandler(
            os.path.join(_LOG_DIR, "warehouse_manager.log"),
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
_log = logging.getLogger(__name__)
# ────────────────────────────────────────────────────────────────────────────

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, ORJSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import sqlite3
from contextlib import contextmanager
import uvicorn
import hashlib
import secrets
import ipaddress

# Try to use faster JSON library
try:
    import orjson
    FAST_JSON = True
    print("[TURBO] orjson loaded - 10x faster JSON")
except ImportError:
    FAST_JSON = False
    print("[INFO] Using standard JSON")

# Import encryption utilities
try:
    from utils.encryption import encrypt, decrypt, get_encryption_manager
    ENCRYPTION_AVAILABLE = True
    print("[OK] Encryption module loaded")
except ImportError as e:
    ENCRYPTION_AVAILABLE = False
    print(f"[WARN] Encryption not available: {e}")
    # Fallback functions
    def encrypt(data): return data
    def decrypt(data): return data

# Import audit log
try:
    from utils.audit_log import log_action, get_audit_logs, get_user_activity, get_entity_history
    AUDIT_AVAILABLE = True
    print("[OK] Audit log module loaded")
except ImportError as e:
    AUDIT_AVAILABLE = False
    print(f"[WARN] Audit log not available: {e}")
    def log_action(*args, **kwargs): pass

# Sensitive fields that should be encrypted
SENSITIVE_CUSTOMER_FIELDS = ['phone', 'mobile', 'email', 'address', 'notes', 'afm', 'contact_person']
SENSITIVE_SERIAL_FIELDS = ['notes', 'location', 'installation_address']
SENSITIVE_QUOTATION_FIELDS = ['notes', 'customer_phone', 'customer_email', 'customer_address']
SENSITIVE_MESSAGE_FIELDS = ['content', 'subject']

def encrypt_sensitive_fields(data: dict, fields: list) -> dict:
    """Encrypt specific fields in a dictionary"""
    if not ENCRYPTION_AVAILABLE:
        return data
    result = data.copy()
    for field in fields:
        if field in result and result[field]:
            result[field] = encrypt(str(result[field]))
    return result

def decrypt_sensitive_fields(data: dict, fields: list) -> dict:
    """Decrypt specific fields in a dictionary"""
    if not ENCRYPTION_AVAILABLE:
        return data
    result = data.copy()
    for field in fields:
        if field in result and result[field]:
            result[field] = decrypt(str(result[field]))
    return result

# ============================================================================
# CONFIGURATION
# ============================================================================

DB_PATH = "warehouse.db"
API_VERSION = "1.0.0"

# Use faster JSON response if available
default_response_class = ORJSONResponse if FAST_JSON else JSONResponse

app = FastAPI(
    title="Warehouse Manager API",
    description="Warehouse Management System",
    version=API_VERSION,
    default_response_class=default_response_class
)

# GZip compression for responses > 500 bytes (faster network transfer)
app.add_middleware(GZipMiddleware, minimum_size=500)

# Accept any HTTPS origin (LAN clients) but reject plain HTTP.
# allow_origins=["*"] is invalid when allow_credentials=True per CORS spec,
# so we use allow_origin_regex instead.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Get base directory (used later for static files)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ============================================================================
# IN-MEMORY CACHE (Fast lookups)
# ============================================================================

from functools import lru_cache
import threading
import time

class SimpleCache:
    """Thread-safe TTL cache for API responses."""
    def __init__(self):
        self._cache = {}
        self._timestamps = {}
        self._lock = threading.Lock()

    def get(self, key: str, ttl: int = 30):
        with self._lock:
            if key in self._cache:
                if time.time() - self._timestamps[key] < ttl:
                    return self._cache[key]
                del self._cache[key]
                del self._timestamps[key]
        return None

    def set(self, key: str, value):
        with self._lock:
            self._cache[key] = value
            self._timestamps[key] = time.time()

    def invalidate(self, pattern: str = None):
        with self._lock:
            if pattern:
                keys_to_delete = [k for k in self._cache if pattern in k]
                for k in keys_to_delete:
                    del self._cache[k]
                    del self._timestamps[k]
            else:
                self._cache.clear()
                self._timestamps.clear()

# Global cache instance
cache = SimpleCache()


# ============================================================================
# DATABASE CONNECTION (Optimized)
# ============================================================================

# Connection pool settings
DB_POOL_SIZE = 5
_connection_pool: list = []
_pool_lock = threading.Lock()


def _make_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA cache_size=-10000")
    conn.execute("PRAGMA mmap_size=268435456")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db_pool():
    """Initialize connection pool (idempotent, thread-safe)."""
    with _pool_lock:
        if _connection_pool:
            return  # already initialized
        try:
            from utils.schema import ensure_schema
            ensure_schema(DB_PATH)
        except Exception as exc:
            _log.warning("Schema check failed: %s", exc)
        for _ in range(DB_POOL_SIZE):
            _connection_pool.append(_make_conn())
    _log.info("Connection pool initialized (%d connections)", DB_POOL_SIZE)


@contextmanager
def get_db():
    """Borrow a connection from the pool (thread-safe)."""
    if not _connection_pool:
        init_db_pool()
    with _pool_lock:
        conn = _connection_pool.pop() if _connection_pool else None
    if conn is None:
        conn = _make_conn()
    try:
        yield conn
    finally:
        with _pool_lock:
            if len(_connection_pool) < DB_POOL_SIZE:
                _connection_pool.append(conn)
            else:
                conn.close()


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class Product(BaseModel):
    name: str
    brand: str
    model: str
    category: str
    description: Optional[str] = None
    purchase_price: float
    sale_price: float
    sku: Optional[str] = None
    stock_quantity: int = 0
    image_url: Optional[str] = None  # [OK] ADDED - URL for product image


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    purchase_price: Optional[float] = None
    sale_price: Optional[float] = None
    sku: Optional[str] = None
    stock_quantity: Optional[int] = None
    image_url: Optional[str] = None  # [OK] ADDED - URL for product image


class Customer(BaseModel):
    code: str
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None


class Supplier(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    status: str = "Ενεργός"


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[str] = None


class Serial(BaseModel):
    serial_number: str
    product_id: int
    manufacturer: str
    supplier_id: Optional[int] = None
    customer_id: Optional[int] = None
    status: str = "Available"
    color: str = "White"
    notes: Optional[str] = None
    purchase_date: Optional[str] = None
    installation_date: Optional[str] = None
    location: Optional[str] = None


class SerialUpdate(BaseModel):
    product_id: Optional[int] = None
    manufacturer: Optional[str] = None
    supplier_id: Optional[int] = None
    customer_id: Optional[int] = None
    status: Optional[str] = None
    color: Optional[str] = None
    notes: Optional[str] = None
    purchase_date: Optional[str] = None
    installation_date: Optional[str] = None
    location: Optional[str] = None


class Quotation(BaseModel):
    quote_number: str
    customer_id: Optional[int] = None
    customer_name: str
    attention_to: Optional[str] = None
    subject: Optional[str] = None
    coverage: Optional[str] = None
    requirements: Optional[str] = None
    date: str
    notes: Optional[str] = None
    total_amount: float = 0.0
    status: str = "active"
    kls_visible: int = 0  # 1 = visible to KLS role, 0 = not visible


class QuotationItem(BaseModel):
    quotation_id: int
    product_id: int
    product_code: str
    product_name: str
    description: Optional[str] = None
    colors: Optional[str] = None
    quantity: int
    unit_price: float
    line_total: float
    sort_order: int = 0


# Auth & User Models
class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    full_name: str
    password: str
    role: str  # admin, manager, apothikarios, technician, kls


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


# ============================================================================
# ROOT & HEALTH
# ============================================================================

@app.get("/")
def root():
    """API root endpoint"""
    return {
        "message": "Warehouse Manager API Server",
        "version": API_VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health"
    }


# ============================================================================
# CERTIFICATE DOWNLOAD & INSTALLATION
# ============================================================================

from fastapi.responses import FileResponse, HTMLResponse

@app.get("/certificate", response_class=HTMLResponse)
def certificate_page():
    """Page with certificate download and installation instructions"""
    cert_path = os.path.join(BASE_DIR, "certs", "server.crt")
    
    html = """
    <!DOCTYPE html>
    <html lang="el">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Warehouse Manager - Εγκατασταση Certificate</title>
        <style>
            * { box-sizing: border-box; margin: 0; padding: 0; }
            body { 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: linear-gradient(135deg, #0a1929 0%, #1a3a52 100%);
                color: #fff;
                min-height: 100vh;
                padding: 20px;
            }
            .container { max-width: 600px; margin: 0 auto; }
            h1 { 
                text-align: center; 
                margin-bottom: 30px;
                color: #ffd700;
            }
            .card {
                background: rgba(255,255,255,0.1);
                border-radius: 16px;
                padding: 20px;
                margin-bottom: 20px;
            }
            .card h2 {
                color: #ffd700;
                margin-bottom: 15px;
                font-size: 18px;
            }
            .card p, .card li {
                color: #b0bec5;
                line-height: 1.6;
                margin-bottom: 10px;
            }
            .card ol, .card ul { padding-left: 20px; }
            .btn {
                display: block;
                width: 100%;
                padding: 15px;
                background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                color: #fff;
                text-align: center;
                text-decoration: none;
                border-radius: 10px;
                font-size: 18px;
                font-weight: bold;
                margin: 20px 0;
            }
            .btn:hover { opacity: 0.9; }
            .warning {
                background: rgba(255, 152, 0, 0.2);
                border-left: 4px solid #ff9800;
                padding: 15px;
                border-radius: 8px;
                margin: 15px 0;
            }
            .success {
                background: rgba(76, 175, 80, 0.2);
                border-left: 4px solid #4caf50;
                padding: 15px;
                border-radius: 8px;
            }
            code {
                background: rgba(0,0,0,0.3);
                padding: 2px 8px;
                border-radius: 4px;
                font-family: monospace;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Warehouse Manager</h1>
            <h1 style="font-size: 20px; color: #fff;">Εγκατασταση Certificate</h1>
            
            <a href="/certificate/download" class="btn">
                Κατεβασε το Certificate
            </a>
            
            <div class="card">
                <h2>Android</h2>
                <ol>
                    <li>Πατα το κουμπι παραπανω για να κατεβασεις το certificate</li>
                    <li>Ανοιξε το αρχειο που κατεβηκε</li>
                    <li>Δωσε ενα ονομα (π.χ. "Warehouse Manager")</li>
                    <li>Επελεξε "VPN και εφαρμογες" ή "Wi-Fi"</li>
                    <li>Πατα OK</li>
                    <li>Ισως χρειαστει να βαλεις PIN/Password</li>
                </ol>
                <div class="warning">
                    <strong>Αν δεν δουλεψει:</strong><br>
                    Ρυθμισεις → Ασφαλεια → Εγκατασταση απο αποθηκευτικο χωρο
                </div>
            </div>
            
            <div class="card">
                <h2>iPhone / iPad</h2>
                <ol>
                    <li>Πατα το κουμπι παραπανω για να κατεβασεις</li>
                    <li>Θα ανοιξει popup - πατα "Να επιτραπει"</li>
                    <li>Πηγαινε: <code>Ρυθμισεις → Γενικα → VPN & Διαχ. Συσκευων</code></li>
                    <li>Πατα στο "Warehouse Manager Server" profile</li>
                    <li>Πατα "Εγκατασταση" (2-3 φορες)</li>
                    <li>Μετα πηγαινε: <code>Ρυθμισεις → Γενικα → Πληροφοριες → Εμπιστοσυνη πιστοποιητικων</code></li>
                    <li>Ενεργοποιησε το "Warehouse Manager Server"</li>
                </ol>
            </div>
            
            <div class="card">
                <h2>Windows PC</h2>
                <ol>
                    <li>Κατεβασε το certificate</li>
                    <li>Διπλο κλικ στο αρχειο</li>
                    <li>Πατα "Εγκατασταση πιστοποιητικου"</li>
                    <li>Επελεξε "Τοπικος υπολογιστης"</li>
                    <li>Επελεξε "Τοποθετηση σε συγκεκριμενο χωρο"</li>
                    <li>Επελεξε "Αξιοπιστες αρχες πιστοποιησης ριζας"</li>
                    <li>Πατα Τελος</li>
                </ol>
            </div>
            
            <div class="success">
                <strong>Μετα την εγκατασταση:</strong><br>
                Κλεισε και ξαναανοιξε τον browser, μετα πηγαινε στο:<br>
                <a href="/mobile/" style="color: #4caf50;">https://""" + str(os.environ.get('SERVER_IP', 'IP')) + """:8443/mobile/</a>
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


@app.get("/certificate/download")
def download_certificate():
    """Download the SSL certificate file"""
    cert_path = os.path.join(BASE_DIR, "certs", "server.crt")
    
    if not os.path.exists(cert_path):
        raise HTTPException(status_code=404, detail="Certificate not found")
    
    return FileResponse(
        cert_path,
        media_type="application/x-x509-ca-cert",
        filename="warehouse_manager.crt"
    )


@app.get("/api/health")
def health_check():
    """Health check endpoint"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM products")
            products_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM customers")
            customers_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM serials")
            serials_count = cursor.fetchone()[0]

            return {
                "status": "healthy",
                "database": "connected",
                "version": API_VERSION,
                "counts": {
                    "products": products_count,
                    "customers": customers_count,
                    "serials": serials_count
                }
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


# ============================================================================
# PRODUCTS ENDPOINTS
# ============================================================================

@app.get("/api/products")
def get_all_products():
    """Get all products with proper image URLs (CACHED)"""
    # Check cache first
    cached = cache.get("products_all", ttl=60)
    if cached:
        return cached
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products ORDER BY created_at DESC")
            products = []
            for row in cursor.fetchall():
                product = dict(row)
                # Convert image_path to image_url for web access
                if product.get('image_path'):
                    # Extract filename from path
                    image_path = product['image_path']
                    # Handle both Windows and Unix paths
                    if '\\' in image_path:
                        filename = image_path.split('\\')[-1]
                    else:
                        filename = image_path.split('/')[-1]
                    # Create web-accessible URL
                    product['image_url'] = f'/assets/images/products/{filename}'
                else:
                    product['image_url'] = None
                products.append(product)
            
            result = {"products": products, "count": len(products)}
            cache.set("products_all", result)
            return result
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    """Get single product by ID"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()

            if not product:
                raise HTTPException(status_code=404, detail="Product not found")

            return {"product": dict(product)}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/products")
def create_product(product: Product):
    """Create new product"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            cursor.execute("""
                INSERT INTO products (
                    name, brand, model, category, description,
                    purchase_price, sale_price, sku, stock_quantity,
                    image_url, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product.name, product.brand, product.model, product.category,
                product.description, product.purchase_price, product.sale_price,
                product.sku, product.stock_quantity, product.image_url, now, now
            ))

            product_id = cursor.lastrowid
            conn.commit()
            
            # Invalidate cache
            cache.invalidate("products")
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='create',
                    entity_type='product',
                    entity_id=product_id,
                    entity_name=product.name,
                    details={'brand': product.brand, 'category': product.category}
                )

            return {"message": "Product created", "id": product_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/products/{product_id}")
def update_product(product_id: int, product: ProductUpdate):
    """Update existing product"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Check if product exists
            cursor.execute("SELECT id FROM products WHERE id = ?", (product_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Product not found")

            # Build update query
            updates = []
            values = []

            if product.name is not None:
                updates.append("name = ?")
                values.append(product.name)
            if product.brand is not None:
                updates.append("brand = ?")
                values.append(product.brand)
            if product.model is not None:
                updates.append("model = ?")
                values.append(product.model)
            if product.category is not None:
                updates.append("category = ?")
                values.append(product.category)
            if product.description is not None:
                updates.append("description = ?")
                values.append(product.description)
            if product.purchase_price is not None:
                updates.append("purchase_price = ?")
                values.append(product.purchase_price)
            if product.sale_price is not None:
                updates.append("sale_price = ?")
                values.append(product.sale_price)
            if product.sku is not None:
                updates.append("sku = ?")
                values.append(product.sku)
            if product.stock_quantity is not None:
                updates.append("stock_quantity = ?")
                values.append(product.stock_quantity)
            if product.image_url is not None:  # [OK] ADDED
                updates.append("image_url = ?")
                values.append(product.image_url)

            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(product_id)

            query = f"UPDATE products SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

            return {"message": "Product updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/products/{product_id}")
def delete_product(product_id: int):
    """Delete product"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get product name for audit log
            cursor.execute("SELECT name FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()
            product_name = product['name'] if product else None
            
            cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Product not found")

            conn.commit()
            
            # Invalidate cache
            cache.invalidate("products")
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='delete',
                    entity_type='product',
                    entity_id=product_id,
                    entity_name=product_name
                )
            
            return {"message": "Product deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# CUSTOMERS ENDPOINTS
# ============================================================================

@app.get("/api/customers")
def get_all_customers():
    """Get all customers - DECRYPTED (CACHED)"""
    # Check cache first
    cached = cache.get("customers_all", ttl=30)
    if cached:
        return cached
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM customers ORDER BY created_at DESC")
            customers = []
            for row in cursor.fetchall():
                customer = dict(row)
                # Decrypt sensitive fields
                customer = decrypt_sensitive_fields(customer, SENSITIVE_CUSTOMER_FIELDS)
                customers.append(customer)
            
            result = {"customers": customers, "count": len(customers)}
            cache.set("customers_all", result)
            return result
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/customers/{customer_id}")
def get_customer(customer_id: int):
    """Get single customer by ID - DECRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
            customer = cursor.fetchone()

            if not customer:
                raise HTTPException(status_code=404, detail="Customer not found")

            # Decrypt sensitive fields
            customer_dict = decrypt_sensitive_fields(dict(customer), SENSITIVE_CUSTOMER_FIELDS)
            return {"customer": customer_dict}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/customers")
def create_customer(customer: Customer):
    """Create new customer - ENCRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Encrypt sensitive fields
            enc_phone = encrypt(customer.phone) if customer.phone else None
            enc_email = encrypt(customer.email) if customer.email else None
            enc_address = encrypt(customer.address) if customer.address else None
            enc_notes = encrypt(customer.notes) if customer.notes else None

            cursor.execute("""
                INSERT INTO customers (
                    code, name, address, phone, email, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                customer.code, customer.name, enc_address,
                enc_phone, enc_email, enc_notes, now, now
            ))

            customer_id = cursor.lastrowid
            conn.commit()
            
            # Invalidate cache
            cache.invalidate("customers")
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='create',
                    entity_type='customer',
                    entity_id=customer_id,
                    entity_name=customer.name,
                    details={'code': customer.code}
                )

            return {"message": "Customer created", "id": customer_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/customers/{customer_id}")
def update_customer(customer_id: int, customer: CustomerUpdate):
    """Update existing customer - ENCRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Check if customer exists
            cursor.execute("SELECT id FROM customers WHERE id = ?", (customer_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Customer not found")

            # Build update query with encryption for sensitive fields
            updates = []
            values = []

            if customer.code is not None:
                updates.append("code = ?")
                values.append(customer.code)
            if customer.name is not None:
                updates.append("name = ?")
                values.append(customer.name)
            if customer.address is not None:
                updates.append("address = ?")
                values.append(encrypt(customer.address))  # ENCRYPTED
            if customer.phone is not None:
                updates.append("phone = ?")
                values.append(encrypt(customer.phone))  # ENCRYPTED
            if customer.email is not None:
                updates.append("email = ?")
                values.append(encrypt(customer.email))  # ENCRYPTED
            if customer.notes is not None:
                updates.append("notes = ?")
                values.append(encrypt(customer.notes))  # ENCRYPTED

            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(customer_id)

            query = f"UPDATE customers SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

            return {"message": "Customer updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/customers/{customer_id}")
def delete_customer(customer_id: int):
    """Delete customer"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get customer name for audit log
            cursor.execute("SELECT name FROM customers WHERE id = ?", (customer_id,))
            customer = cursor.fetchone()
            customer_name = customer['name'] if customer else None
            
            cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Customer not found")

            conn.commit()
            
            # Invalidate cache
            cache.invalidate("customers")
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='delete',
                    entity_type='customer',
                    entity_id=customer_id,
                    entity_name=customer_name
                )
            
            return {"message": "Customer deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# SUPPLIERS ENDPOINTS
# ============================================================================

@app.get("/api/suppliers")
def get_all_suppliers():
    """Get all suppliers"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM suppliers ORDER BY created_at DESC")
            suppliers = [dict(row) for row in cursor.fetchall()]
            return {"suppliers": suppliers, "count": len(suppliers)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/suppliers/{supplier_id}")
def get_supplier(supplier_id: int):
    """Get single supplier by ID"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,))
            supplier = cursor.fetchone()

            if not supplier:
                raise HTTPException(status_code=404, detail="Supplier not found")

            return {"supplier": dict(supplier)}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/suppliers")
def create_supplier(supplier: Supplier):
    """Create new supplier"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            cursor.execute("""
                INSERT INTO suppliers (
                    name, contact_person, phone, email, address,
                    notes, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                supplier.name, supplier.contact_person, supplier.phone,
                supplier.email, supplier.address, supplier.notes,
                supplier.status, now, now
            ))

            supplier_id = cursor.lastrowid
            conn.commit()

            return {"message": "Supplier created", "id": supplier_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/suppliers/{supplier_id}")
def update_supplier(supplier_id: int, supplier: SupplierUpdate):
    """Update existing supplier"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Check if supplier exists
            cursor.execute("SELECT id FROM suppliers WHERE id = ?", (supplier_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Supplier not found")

            # Build update query
            updates = []
            values = []

            if supplier.name is not None:
                updates.append("name = ?")
                values.append(supplier.name)
            if supplier.contact_person is not None:
                updates.append("contact_person = ?")
                values.append(supplier.contact_person)
            if supplier.phone is not None:
                updates.append("phone = ?")
                values.append(supplier.phone)
            if supplier.email is not None:
                updates.append("email = ?")
                values.append(supplier.email)
            if supplier.address is not None:
                updates.append("address = ?")
                values.append(supplier.address)
            if supplier.notes is not None:
                updates.append("notes = ?")
                values.append(supplier.notes)
            if supplier.status is not None:
                updates.append("status = ?")
                values.append(supplier.status)

            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(supplier_id)

            query = f"UPDATE suppliers SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

            return {"message": "Supplier updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/suppliers/{supplier_id}")
def delete_supplier(supplier_id: int):
    """Delete supplier"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Supplier not found")

            conn.commit()
            return {"message": "Supplier deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# SERIALS ENDPOINTS
# ============================================================================

@app.get("/api/serials")
def get_all_serials():
    """Get all serials with product info - DECRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.*, p.name as product_name, c.name as customer_name
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                LEFT JOIN customers c ON s.customer_id = c.id
                ORDER BY s.created_at DESC
            """)
            serials = []
            for row in cursor.fetchall():
                serial = dict(row)
                # Decrypt sensitive fields
                serial = decrypt_sensitive_fields(serial, SENSITIVE_SERIAL_FIELDS)
                serials.append(serial)
            return {"serials": serials, "count": len(serials)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/serials/{serial_id}")
def get_serial(serial_id: int):
    """Get single serial by ID - DECRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.*, p.name as product_name, c.name as customer_name
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                LEFT JOIN customers c ON s.customer_id = c.id
                WHERE s.id = ?
            """, (serial_id,))
            serial = cursor.fetchone()

            if not serial:
                raise HTTPException(status_code=404, detail="Serial not found")

            # Decrypt sensitive fields
            serial_dict = decrypt_sensitive_fields(dict(serial), SENSITIVE_SERIAL_FIELDS)
            return {"serial": serial_dict}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/serials")
def create_serial(serial: Serial):
    """Create new serial - ENCRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Encrypt sensitive fields
            enc_notes = encrypt(serial.notes) if serial.notes else None
            enc_location = encrypt(serial.location) if serial.location else None

            cursor.execute("""
                INSERT INTO serials (
                    serial_number, product_id, manufacturer,
                    supplier_id, customer_id, status, color, notes,
                    purchase_date, installation_date, location,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                serial.serial_number, serial.product_id, serial.manufacturer,
                serial.supplier_id, serial.customer_id, serial.status,
                serial.color, enc_notes, serial.purchase_date,
                serial.installation_date, enc_location, now, now
            ))

            serial_id = cursor.lastrowid
            conn.commit()

            return {"message": "Serial created", "id": serial_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/serials/{serial_id}")
def update_serial(serial_id: int, serial: SerialUpdate):
    """Update existing serial"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Check if serial exists
            cursor.execute("SELECT id FROM serials WHERE id = ?", (serial_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Serial not found")

            # Build update query
            updates = []
            values = []

            if serial.product_id is not None:
                updates.append("product_id = ?")
                values.append(serial.product_id)
            if serial.manufacturer is not None:
                updates.append("manufacturer = ?")
                values.append(serial.manufacturer)
            if serial.supplier_id is not None:
                updates.append("supplier_id = ?")
                values.append(serial.supplier_id)
            if serial.customer_id is not None:
                updates.append("customer_id = ?")
                values.append(serial.customer_id)
            if serial.status is not None:
                updates.append("status = ?")
                values.append(serial.status)
            if serial.color is not None:
                updates.append("color = ?")
                values.append(serial.color)
            if serial.notes is not None:
                updates.append("notes = ?")
                values.append(encrypt(serial.notes) if ENCRYPTION_AVAILABLE else serial.notes)
            if serial.purchase_date is not None:
                updates.append("purchase_date = ?")
                values.append(serial.purchase_date)
            if serial.installation_date is not None:
                updates.append("installation_date = ?")
                values.append(serial.installation_date)
            if serial.location is not None:
                updates.append("location = ?")
                values.append(encrypt(serial.location) if ENCRYPTION_AVAILABLE else serial.location)

            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(serial_id)

            query = f"UPDATE serials SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

            return {"message": "Serial updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/serials/{serial_id}")
def delete_serial(serial_id: int):
    """Delete serial"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM serials WHERE id = ?", (serial_id,))

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Serial not found")

            conn.commit()
            return {"message": "Serial deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# QUOTATIONS ENDPOINTS
# ============================================================================

@app.get("/api/quotations")
def get_all_quotations():
    """Get all quotations - DECRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, c.name as customer_name_full
                FROM quotations q
                LEFT JOIN customers c ON q.customer_id = c.id
                ORDER BY q.date DESC
            """)
            quotations = []
            for row in cursor.fetchall():
                q = dict(row)
                # Decrypt sensitive fields
                q = decrypt_sensitive_fields(q, SENSITIVE_QUOTATION_FIELDS)
                quotations.append(q)
            return {"quotations": quotations, "count": len(quotations)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/quotations/{quotation_id}")
def get_quotation(quotation_id: int):
    """Get single quotation with items - DECRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Get quotation
            cursor.execute("SELECT * FROM quotations WHERE id = ?", (quotation_id,))
            quotation = cursor.fetchone()

            if not quotation:
                raise HTTPException(status_code=404, detail="Quotation not found")

            # Get items
            cursor.execute("""
                SELECT * FROM quotation_items 
                WHERE quotation_id = ? 
                ORDER BY sort_order
            """, (quotation_id,))
            items = [dict(row) for row in cursor.fetchall()]

            # Decrypt sensitive fields
            result = decrypt_sensitive_fields(dict(quotation), SENSITIVE_QUOTATION_FIELDS)
            result["items"] = items

            return {"quotation": result}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/quotations")
def create_quotation(quotation: Quotation):
    """Create new quotation - ENCRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Encrypt sensitive fields
            enc_notes = encrypt(quotation.notes) if quotation.notes else None

            cursor.execute("""
                INSERT INTO quotations (
                    quote_number, customer_id, customer_name, attention_to,
                    subject, coverage, requirements, date, notes,
                    total_amount, status, kls_visible, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                quotation.quote_number, quotation.customer_id, quotation.customer_name,
                quotation.attention_to, quotation.subject, quotation.coverage,
                quotation.requirements, quotation.date, enc_notes,
                quotation.total_amount, quotation.status, quotation.kls_visible, now, now
            ))

            quotation_id = cursor.lastrowid
            conn.commit()

            return {"message": "Quotation created", "id": quotation_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/quotations/{quotation_id}/items")
def add_quotation_item(quotation_id: int, item: QuotationItem):
    """Add item to quotation"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Verify quotation exists
            cursor.execute("SELECT id FROM quotations WHERE id = ?", (quotation_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Quotation not found")

            cursor.execute("""
                INSERT INTO quotation_items (
                    quotation_id, product_id, product_code, product_name,
                    description, colors, quantity, unit_price, line_total,
                    sort_order, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                quotation_id, item.product_id, item.product_code, item.product_name,
                item.description, item.colors, item.quantity, item.unit_price,
                item.line_total, item.sort_order, now
            ))

            item_id = cursor.lastrowid
            conn.commit()

            return {"message": "Item added", "id": item_id}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/quotations/{quotation_id}")
def delete_quotation(quotation_id: int):
    """Delete quotation (cascade deletes items)"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM quotations WHERE id = ?", (quotation_id,))

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Quotation not found")

            conn.commit()
            return {"message": "Quotation deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/quotations/{quotation_id}")
def update_quotation(quotation_id: int, quotation: Quotation):
    """Update existing quotation - ENCRYPTED"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()

            # Check if quotation exists
            cursor.execute("SELECT id FROM quotations WHERE id = ?", (quotation_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Quotation not found")

            # Encrypt sensitive fields
            enc_notes = encrypt(quotation.notes) if quotation.notes else None

            cursor.execute("""
                UPDATE quotations SET
                    customer_id = ?, customer_name = ?, attention_to = ?,
                    subject = ?, coverage = ?, requirements = ?, 
                    date = ?, notes = ?, total_amount = ?, 
                    status = ?, kls_visible = ?, updated_at = ?
                WHERE id = ?
            """, (
                quotation.customer_id, quotation.customer_name, quotation.attention_to,
                quotation.subject, quotation.coverage, quotation.requirements,
                quotation.date, enc_notes, quotation.total_amount,
                quotation.status, quotation.kls_visible, now, quotation_id
            ))

            conn.commit()
            return {"message": "Quotation updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# AUTHENTICATION ENDPOINTS
# ============================================================================

# In-memory session storage (for simplicity - use Redis in production)
active_sessions = {}

# ── Token extraction dependency ──────────────────────────────────────────────
def _require_token(request: Request, token: Optional[str] = None) -> str:
    """Read the bearer token from the Authorization header, falling back to
    the ?token= query parameter for backward-compat with older mobile calls."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    if token:
        return token
    raise HTTPException(status_code=401, detail="Authentication required")
# ─────────────────────────────────────────────────────────────────────────────

SESSION_TIMEOUT_SECONDS = 8 * 3600  # 8 hours — matches config.py SESSION_TIMEOUT


def _session_valid(session: dict) -> bool:
    """Return True if the session exists and has not expired."""
    from datetime import datetime, timezone
    expires_at = session.get('expires_at')
    if not expires_at:
        return False
    return datetime.fromisoformat(expires_at) > datetime.now()


def _purge_expired_sessions():
    """Remove all expired sessions from active_sessions."""
    expired = [t for t, s in list(active_sessions.items()) if not _session_valid(s)]
    for t in expired:
        active_sessions.pop(t, None)


# Login rate-limiting — matches config.py MAX_LOGIN_ATTEMPTS / LOCKOUT_DURATION
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = 300  # seconds

# {username: {"count": int, "first_fail": float, "locked_until": float}}
_login_attempts: dict = {}


def _check_rate_limit(username: str):
    """Raise HTTP 429 if the username is currently locked out."""
    now = time.time()
    # Purge stale entries whose lockout window has fully expired
    stale = [u for u, e in list(_login_attempts.items())
             if e.get('locked_until', 0) < now and e.get('first_fail', 0) < now - LOCKOUT_DURATION]
    for u in stale:
        _login_attempts.pop(u, None)
    entry = _login_attempts.get(username)
    if not entry:
        return
    if entry.get('locked_until', 0) > now:
        remaining = int(entry['locked_until'] - now)
        raise HTTPException(
            status_code=429,
            detail=f"Πολλές αποτυχημένες προσπάθειες. Δοκιμάστε ξανά σε {remaining}δλ."
        )


def _record_failed_login(username: str):
    """Count a failed attempt; lock the account after MAX_LOGIN_ATTEMPTS."""
    entry = _login_attempts.setdefault(username, {"count": 0, "first_fail": time.time()})
    entry["count"] += 1
    if entry["count"] >= MAX_LOGIN_ATTEMPTS:
        entry["locked_until"] = time.time() + LOCKOUT_DURATION
        entry["count"] = 0  # reset counter after locking


def _clear_login_attempts(username: str):
    """Clear failed-attempt state after a successful login."""
    _login_attempts.pop(username, None)

def hash_password(password: str) -> str:
    """Hash new password using PBKDF2-HMAC-SHA256 with a random salt.
    Format: pbkdf2:<salt_hex>:<key_hex>
    Mirrors auth_manager.py _hash_password — keep in sync.
    """
    salt = secrets.token_bytes(32)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 260_000)
    return f"pbkdf2:{salt.hex()}:{key.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored hash.
    Handles legacy SHA-256 (plain 64-char hex) and new PBKDF2 format.
    Mirrors auth_manager.py _verify_password — keep in sync.
    """
    if stored_hash.startswith('pbkdf2:'):
        _, salt_hex, key_hex = stored_hash.split(':', 2)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(key_hex)
        actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 260_000)
        return secrets.compare_digest(actual, expected)
    # Legacy plain SHA-256
    return secrets.compare_digest(
        hashlib.sha256(password.encode('utf-8')).hexdigest(),
        stored_hash
    )


def generate_token() -> str:
    """Generate secure random token"""
    return secrets.token_hex(32)


@app.post("/api/auth/login")
def login(request: LoginRequest, req: Request):
    """Login and get session token"""
    try:
        # Check rate limit before hitting the DB
        _check_rate_limit(request.username)

        with get_db() as conn:
            cursor = conn.cursor()

            # Find user by username
            cursor.execute(
                "SELECT id, username, full_name, password_hash, role FROM users WHERE username = ?",
                (request.username,)
            )
            user = cursor.fetchone()

            if not user:
                _record_failed_login(request.username)
                if AUDIT_AVAILABLE:
                    log_action(
                        action='login_failed',
                        username=request.username,
                        details={'reason': 'User not found'},
                        ip_address=req.client.host if req.client else None
                    )
                raise HTTPException(status_code=401, detail="Invalid credentials")

            # Verify password
            if not verify_password(request.password, user['password_hash']):
                _record_failed_login(request.username)
                if AUDIT_AVAILABLE:
                    log_action(
                        action='login_failed',
                        user_id=user['id'],
                        username=user['username'],
                        details={'reason': 'Wrong password'},
                        ip_address=req.client.host if req.client else None
                    )
                raise HTTPException(status_code=401, detail="Invalid credentials")

            _clear_login_attempts(request.username)
            
            # Upgrade legacy SHA-256 hash to PBKDF2 on login
            if not user['password_hash'].startswith('pbkdf2:'):
                cursor.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (hash_password(request.password), datetime.now().isoformat(), user['id'])
                )
                conn.commit()

            # Generate session token
            token = generate_token()

            # Store session with expiry
            _purge_expired_sessions()
            from datetime import timedelta
            now = datetime.now()
            active_sessions[token] = {
                "user_id": user['id'],
                "username": user['username'],
                "full_name": user['full_name'],
                "role": user['role'],
                "created_at": now.isoformat(),
                "expires_at": (now + timedelta(seconds=SESSION_TIMEOUT_SECONDS)).isoformat(),
            }
            
            # Log successful login
            if AUDIT_AVAILABLE:
                log_action(
                    action='login',
                    user_id=user['id'],
                    username=user['username'],
                    details={'role': user['role']},
                    ip_address=req.client.host if req.client else None
                )
            
            return {
                "token": token,
                "user": {
                    "id": user['id'],
                    "username": user['username'],
                    "full_name": user['full_name'],
                    "role": user['role']
                }
            }
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/auth/me")
def get_current_user(token: str = Depends(_require_token)):
    """Get current user from session token"""
    session = active_sessions.get(token)
    if not session or not _session_valid(session):
        active_sessions.pop(token, None)
        raise HTTPException(status_code=401, detail="Invalid or expired session")

    return {
        "user": {
            "id": session['user_id'],
            "username": session['username'],
            "full_name": session['full_name'],
            "role": session['role']
        }
    }


@app.post("/api/auth/logout")
def logout(token: str = Depends(_require_token)):
    """Logout and invalidate session"""
    if token in active_sessions:
        del active_sessions[token]
    return {"message": "Logged out successfully"}


@app.post("/api/auth/validate")
def validate_token(token: str = Depends(_require_token)):
    """Validate if token is still active"""
    session = active_sessions.get(token)
    if session and _session_valid(session):
        return {"valid": True, "user": session}
    active_sessions.pop(token, None)
    return {"valid": False}


# ============================================================================
# AUDIT LOG ENDPOINTS
# ============================================================================

@app.get("/api/audit")
def get_audit_log_entries(
    limit: int = 100,
    offset: int = 0,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None
):
    """Get audit log entries with filters (Admin only)"""
    if not AUDIT_AVAILABLE:
        raise HTTPException(status_code=503, detail="Audit log not available")
    
    try:
        logs = get_audit_logs(
            limit=limit,
            offset=offset,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            from_date=from_date,
            to_date=to_date
        )
        return {"logs": logs, "count": len(logs)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/audit/user/{user_id}")
def get_user_audit_activity(user_id: int, days: int = 30):
    """Get activity summary for a specific user"""
    if not AUDIT_AVAILABLE:
        raise HTTPException(status_code=503, detail="Audit log not available")
    
    try:
        activity = get_user_activity(user_id, days)
        return activity
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/audit/entity/{entity_type}/{entity_id}")
def get_entity_audit_history(entity_type: str, entity_id: int):
    """Get change history for a specific entity"""
    if not AUDIT_AVAILABLE:
        raise HTTPException(status_code=503, detail="Audit log not available")
    
    try:
        history = get_entity_history(entity_type, entity_id)
        return {"history": history, "count": len(history)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/audit/stats")
def get_audit_stats():
    """Get audit log statistics"""
    if not AUDIT_AVAILABLE:
        raise HTTPException(status_code=503, detail="Audit log not available")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Total entries
            cursor.execute("SELECT COUNT(*) FROM audit_log")
            total = cursor.fetchone()[0]
            
            # Entries by action
            cursor.execute("""
                SELECT action, COUNT(*) as count 
                FROM audit_log 
                GROUP BY action 
                ORDER BY count DESC
            """)
            by_action = {row[0]: row[1] for row in cursor.fetchall()}
            
            # Entries today
            today = datetime.now().strftime('%Y-%m-%d')
            cursor.execute(
                "SELECT COUNT(*) FROM audit_log WHERE timestamp LIKE ?",
                (f"{today}%",)
            )
            today_count = cursor.fetchone()[0]
            
            # Recent logins
            cursor.execute("""
                SELECT username, timestamp 
                FROM audit_log 
                WHERE action = 'login' 
                ORDER BY timestamp DESC 
                LIMIT 5
            """)
            recent_logins = [{"username": row[0], "timestamp": row[1]} for row in cursor.fetchall()]
            
            return {
                "total_entries": total,
                "today_entries": today_count,
                "by_action": by_action,
                "recent_logins": recent_logins
            }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# USERS MANAGEMENT ENDPOINTS
# ============================================================================

# Role hierarchy for permission checks
ROLE_HIERARCHY = {
    'admin': 5,
    'manager': 4,
    'apothikarios': 3,
    'technician': 2,
    'kls': 1
}

def get_user_from_token(token: str) -> dict:
    """Get user info from token, raise 401 if missing or expired."""
    session = active_sessions.get(token) if token else None
    if not session or not _session_valid(session):
        active_sessions.pop(token, None)
        raise HTTPException(status_code=401, detail="Authentication required")
    return session

def can_manage_role(manager_role: str, target_role: str) -> bool:
    """Check if manager_role can manage target_role"""
    if manager_role == 'admin':
        return True
    if manager_role == 'manager':
        return target_role not in ['admin', 'manager']
    return False


@app.get("/api/users/list")
def get_users_list(token: str = Depends(_require_token)):
    """Get basic user list for messaging."""
    get_user_from_token(token)  # validates the session
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, full_name, role 
                FROM users 
                WHERE role != 'inactive'
                ORDER BY full_name
            """)
            users = [dict(row) for row in cursor.fetchall()]
            return {"users": users, "count": len(users)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/users")
def get_all_users(token: str = Depends(_require_token)):
    """Get all users (admin/manager only)"""
    user = get_user_from_token(token)
    
    if user['role'] not in ['admin', 'manager']:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, full_name, role, created_at, updated_at 
                FROM users ORDER BY created_at DESC
            """)
            users = [dict(row) for row in cursor.fetchall()]
            return {"users": users, "count": len(users)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/users/{user_id}")
def get_user(user_id: int, token: str = Depends(_require_token)):
    """Get single user"""
    current_user = get_user_from_token(token)
    
    # Users can view their own profile, admins/managers can view all
    if current_user['user_id'] != user_id and current_user['role'] not in ['admin', 'manager']:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, full_name, role, created_at, updated_at 
                FROM users WHERE id = ?
            """, (user_id,))
            user = cursor.fetchone()
            
            if not user:
                raise HTTPException(status_code=404, detail="User not found")
            
            return {"user": dict(user)}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/users")
def create_user(new_user: UserCreate, token: str = Depends(_require_token)):
    """Create new user (admin/manager only)"""
    current_user = get_user_from_token(token)
    
    if current_user['role'] not in ['admin', 'manager']:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    # Check role permission
    if not can_manage_role(current_user['role'], new_user.role):
        raise HTTPException(status_code=403, detail=f"Cannot create user with role '{new_user.role}'")
    
    # Validate role
    valid_roles = ['admin', 'manager', 'apothikarios', 'technician', 'kls']
    if new_user.role not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {valid_roles}")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            # Check if username exists
            cursor.execute("SELECT id FROM users WHERE username = ?", (new_user.username,))
            if cursor.fetchone():
                raise HTTPException(status_code=400, detail="Username already exists")
            
            # Create user
            cursor.execute("""
                INSERT INTO users (username, full_name, password_hash, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                new_user.username,
                new_user.full_name,
                hash_password(new_user.password),
                new_user.role,
                now, now
            ))
            
            user_id = cursor.lastrowid
            conn.commit()
            
            return {"message": "User created", "id": user_id}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/users/{user_id}")
def update_user(user_id: int, user_update: UserUpdate, token: str = Depends(_require_token)):
    """Update user (self or admin/manager)"""
    current_user = get_user_from_token(token)
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get target user
            cursor.execute("SELECT id, role FROM users WHERE id = ?", (user_id,))
            target_user = cursor.fetchone()
            
            if not target_user:
                raise HTTPException(status_code=404, detail="User not found")
            
            # Permission check
            is_self = current_user['user_id'] == user_id
            can_manage = can_manage_role(current_user['role'], target_user['role'])
            
            if not is_self and not can_manage:
                raise HTTPException(status_code=403, detail="Permission denied")
            
            # If not admin/manager, can only update own name and password (not role)
            if not can_manage and user_update.role is not None:
                raise HTTPException(status_code=403, detail="Cannot change own role")
            
            # If changing role, check permission
            if user_update.role and not can_manage_role(current_user['role'], user_update.role):
                raise HTTPException(status_code=403, detail=f"Cannot assign role '{user_update.role}'")
            
            # Build update query
            updates = []
            values = []
            
            if user_update.full_name is not None:
                updates.append("full_name = ?")
                values.append(user_update.full_name)
            if user_update.password is not None:
                updates.append("password_hash = ?")
                values.append(hash_password(user_update.password))
            if user_update.role is not None:
                updates.append("role = ?")
                values.append(user_update.role)
            
            if not updates:
                return {"message": "Nothing to update"}
            
            updates.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(user_id)
            
            query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            
            return {"message": "User updated"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, token: str = Depends(_require_token)):
    """Delete user (admin/manager only)"""
    current_user = get_user_from_token(token)
    
    if current_user['role'] not in ['admin', 'manager']:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get target user
            cursor.execute("SELECT id, role, username FROM users WHERE id = ?", (user_id,))
            target_user = cursor.fetchone()
            
            if not target_user:
                raise HTTPException(status_code=404, detail="User not found")
            
            # Check permission
            if not can_manage_role(current_user['role'], target_user['role']):
                raise HTTPException(status_code=403, detail="Cannot delete this user")
            
            # Cannot delete self
            if current_user['user_id'] == user_id:
                raise HTTPException(status_code=400, detail="Cannot delete your own account")
            
            # Delete user
            cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
            
            # Invalidate all sessions for this user
            deleted_username = target_user['username']
            tokens_to_remove = [
                t for t, s in active_sessions.items() 
                if s['username'] == deleted_username
            ]
            for t in tokens_to_remove:
                del active_sessions[t]
            
            return {"message": "User deleted", "sessions_invalidated": len(tokens_to_remove)}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/users/{user_id}/password")
def change_password(user_id: int, password_data: PasswordChange, token: str = Depends(_require_token)):
    """Change own password"""
    current_user = get_user_from_token(token)
    
    # Can only change own password this way
    if current_user['user_id'] != user_id:
        raise HTTPException(status_code=403, detail="Can only change your own password")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Verify old password
            cursor.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,))
            user = cursor.fetchone()
            
            if not user:
                raise HTTPException(status_code=404, detail="User not found")
            
            if not verify_password(password_data.old_password, user['password_hash']):
                raise HTTPException(status_code=400, detail="Current password is incorrect")
            
            # Update password
            cursor.execute("""
                UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?
            """, (hash_password(password_data.new_password), datetime.now().isoformat(), user_id))
            conn.commit()
            
            return {"message": "Password changed successfully"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# IMAGE MANAGEMENT ENDPOINTS
# ============================================================================

from fastapi import File, UploadFile
from fastapi.responses import FileResponse
import shutil

# Images directory
IMAGES_DIR = os.path.join(BASE_DIR, "assets", "images", "products")
os.makedirs(IMAGES_DIR, exist_ok=True)


@app.post("/api/images/upload")
async def upload_image(file: UploadFile = File(...)):
    """
    Upload product image to server
    
    POST /api/images/upload
    Body: multipart/form-data with 'file' field
    
    Returns:
    {
        "filename": "image.jpg",
        "path": "assets/images/products/image.jpg",
        "url": "/assets/images/products/image.jpg",
        "size": 12345
    }
    """
    try:
        # Validate file type
        allowed_types = ['image/jpeg', 'image/png', 'image/webp', 'image/jpg']
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid file type. Allowed: {allowed_types}"
            )
        
        # Save file
        file_path = os.path.join(IMAGES_DIR, file.filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Get file size
        file_size = os.path.getsize(file_path)
        
        return {
            "message": "Image uploaded successfully",
            "filename": file.filename,
            "path": f"assets/images/products/{file.filename}",
            "url": f"/assets/images/products/{file.filename}",
            "size": file_size
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.get("/api/images/{filename}")
async def get_image(filename: str):
    """
    Download/serve image file
    
    GET /api/images/filename.jpg
    
    Returns: Image file (direct download)
    """
    try:
        file_path = os.path.join(IMAGES_DIR, filename)
        
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Image not found")
        
        return FileResponse(file_path)
        
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/images")
async def list_images():
    """
    List all available images on server
    
    GET /api/images
    
    Returns:
    {
        "images": [
            {
                "filename": "image.jpg",
                "path": "assets/images/products/image.jpg",
                "url": "/assets/images/products/image.jpg",
                "size": 12345
            },
            ...
        ],
        "count": 10
    }
    """
    try:
        images = []
        
        if not os.path.exists(IMAGES_DIR):
            return {"images": [], "count": 0}
        
        for filename in os.listdir(IMAGES_DIR):
            file_path = os.path.join(IMAGES_DIR, filename)
            
            if os.path.isfile(file_path):
                images.append({
                    "filename": filename,
                    "path": f"assets/images/products/{filename}",
                    "url": f"/assets/images/products/{filename}",
                    "size": os.path.getsize(file_path)
                })
        
        return {
            "images": images,
            "count": len(images)
        }
        
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/images/check/{filename}")
async def check_image_exists(filename: str):
    """
    Check if image exists on server (for sync)
    
    GET /api/images/check/filename.jpg
    
    Returns:
    {
        "exists": true,
        "filename": "image.jpg",
        "size": 12345,
        "url": "/assets/images/products/image.jpg"
    }
    """
    try:
        file_path = os.path.join(IMAGES_DIR, filename)
        exists = os.path.exists(file_path)
        
        if exists:
            return {
                "exists": True,
                "filename": filename,
                "size": os.path.getsize(file_path),
                "url": f"/assets/images/products/{filename}"
            }
        else:
            return {
                "exists": False,
                "filename": filename
            }
            
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# SYNC ENDPOINTS
# ============================================================================

# Import backup manager
try:
    from utils.backup import BackupManager
    BACKUP_MANAGER_AVAILABLE = True
    backup_manager = BackupManager(DB_PATH)
    print("Backup Manager loaded successfully")
except ImportError as e:
    BACKUP_MANAGER_AVAILABLE = False
    backup_manager = None
    print(f"Backup Manager not available: {e}")


@app.post("/api/sync/backup")
async def create_backup():
    """
    Create database backup
    
    POST /api/sync/backup
    
    Returns:
    {
        "success": true,
        "message": "Backup created (123.4 KB)"
    }
    """
    if not BACKUP_MANAGER_AVAILABLE:
        raise HTTPException(status_code=500, detail="Backup manager not available")
    
    try:
        success, message = backup_manager.create_backup(reason="api_request")
        return {
            "success": success,
            "message": message
        }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/sync/backup/info")
async def get_backup_info():
    """
    Get backup information
    
    GET /api/sync/backup/info
    
    Returns:
    {
        "exists": true,
        "path": "backups/warehouse_backup.db",
        "size": 123456,
        "modified": "2024-11-15T10:30:00"
    }
    """
    if not BACKUP_MANAGER_AVAILABLE:
        raise HTTPException(status_code=500, detail="Backup manager not available")
    
    try:
        info = backup_manager.get_backup_info()
        return info if info else {"exists": False}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/sync/backup/restore")
async def restore_backup():
    """
    Restore database from backup
    
    POST /api/sync/backup/restore
    
    Returns:
    {
        "success": true,
        "message": "Database restored from backup"
    }
    """
    if not BACKUP_MANAGER_AVAILABLE:
        raise HTTPException(status_code=500, detail="Backup manager not available")
    
    try:
        success, message = backup_manager.restore_backup()
        if not success:
            raise HTTPException(status_code=400, detail=message)
        return {
            "success": success,
            "message": message
        }
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/sync/status")
async def get_sync_status():
    """
    Get sync status and statistics
    
    GET /api/sync/status
    
    Returns:
    {
        "server_time": "2024-11-15T10:30:00",
        "database": {
            "suppliers": 10,
            "customers": 25,
            "products": 50,
            "serials": 200
        },
        "backup": {
            "exists": true,
            "last_backup": "2024-11-15T09:00:00"
        }
    }
    """
    try:
        # Get counts
        with get_db() as conn:
            cursor = conn.cursor()
            
            counts = {}
            for table in ['suppliers', 'customers', 'products', 'serials', 'quotations']:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    counts[table] = cursor.fetchone()[0]
                except:
                    counts[table] = 0
        
        # Get backup info
        backup_info = {}
        if BACKUP_MANAGER_AVAILABLE:
            info = backup_manager.get_backup_info()
            backup_info = {
                "exists": info.get("exists", False),
                "last_backup": info.get("modified")
            }
        
        return {
            "server_time": datetime.now().isoformat(),
            "database": counts,
            "backup": backup_info
        }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# MESSAGES ENDPOINTS
# ============================================================================

class Message(BaseModel):
    sender_id: Optional[int] = None
    sender_name: str
    recipient_id: Optional[int] = None  # None = broadcast to all
    subject: str
    content: str
    priority: str = "normal"  # low, normal, high, urgent


class MessageUpdate(BaseModel):
    is_read: Optional[bool] = None
    is_archived: Optional[bool] = None


@app.get("/api/messages")
def get_messages(user_id: Optional[int] = None, unread_only: bool = False):
    """Get messages for a user"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Ensure messages table exists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_id INTEGER,
                    sender_name TEXT NOT NULL,
                    recipient_id INTEGER,
                    subject TEXT NOT NULL,
                    content TEXT,
                    priority TEXT DEFAULT 'normal',
                    is_read INTEGER DEFAULT 0,
                    is_archived INTEGER DEFAULT 0,
                    created_at TEXT,
                    read_at TEXT
                )
            """)
            conn.commit()
            
            # Build query
            query = "SELECT * FROM messages WHERE is_archived = 0"
            params = []
            
            if user_id:
                query += " AND (recipient_id = ? OR recipient_id IS NULL)"
                params.append(user_id)
            
            if unread_only:
                query += " AND is_read = 0"
            
            query += " ORDER BY created_at DESC"
            
            cursor.execute(query, params)
            messages = [dict(row) for row in cursor.fetchall()]
            
            # Count unread
            cursor.execute("""
                SELECT COUNT(*) FROM messages 
                WHERE is_read = 0 AND is_archived = 0
                AND (recipient_id = ? OR recipient_id IS NULL)
            """, (user_id or 0,))
            unread_count = cursor.fetchone()[0]
            
            return {
                "messages": messages,
                "count": len(messages),
                "unread_count": unread_count
            }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/messages/unread-count")
def get_unread_count(user_id: Optional[int] = None):
    """Get count of unread messages"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Ensure table exists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_id INTEGER,
                    sender_name TEXT NOT NULL,
                    recipient_id INTEGER,
                    subject TEXT NOT NULL,
                    content TEXT,
                    priority TEXT DEFAULT 'normal',
                    is_read INTEGER DEFAULT 0,
                    is_archived INTEGER DEFAULT 0,
                    created_at TEXT,
                    read_at TEXT
                )
            """)
            conn.commit()
            
            if user_id:
                cursor.execute("""
                    SELECT COUNT(*) FROM messages 
                    WHERE is_read = 0 AND is_archived = 0
                    AND (recipient_id = ? OR recipient_id IS NULL)
                """, (user_id,))
            else:
                cursor.execute("""
                    SELECT COUNT(*) FROM messages 
                    WHERE is_read = 0 AND is_archived = 0
                """)
            
            count = cursor.fetchone()[0]
            return {"unread_count": count}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/messages")
def create_message(message: Message):
    """Create new message"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            cursor.execute("""
                INSERT INTO messages (
                    sender_id, sender_name, recipient_id, subject,
                    content, priority, is_read, is_archived, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?)
            """, (
                message.sender_id, message.sender_name, message.recipient_id,
                message.subject, message.content, message.priority, now
            ))
            
            message_id = cursor.lastrowid
            conn.commit()
            
            return {"message": "Message created", "id": message_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/messages/{message_id}")
def update_message(message_id: int, update: MessageUpdate):
    """Update message (mark as read/archived)"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            updates = []
            values = []
            
            if update.is_read is not None:
                updates.append("is_read = ?")
                values.append(1 if update.is_read else 0)
                if update.is_read:
                    updates.append("read_at = ?")
                    values.append(datetime.now().isoformat())
            
            if update.is_archived is not None:
                updates.append("is_archived = ?")
                values.append(1 if update.is_archived else 0)
            
            if not updates:
                return {"message": "No updates"}
            
            values.append(message_id)
            query = f"UPDATE messages SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            
            return {"message": "Message updated"}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/messages/mark-all-read")
def mark_all_read(user_id: Optional[int] = None):
    """Mark all messages as read"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            if user_id:
                cursor.execute("""
                    UPDATE messages SET is_read = 1, read_at = ?
                    WHERE is_read = 0 AND (recipient_id = ? OR recipient_id IS NULL)
                """, (now, user_id))
            else:
                cursor.execute("""
                    UPDATE messages SET is_read = 1, read_at = ?
                    WHERE is_read = 0
                """, (now,))
            
            count = cursor.rowcount
            conn.commit()
            
            return {"message": f"{count} messages marked as read"}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/messages/{message_id}")
def delete_message(message_id: int):
    """Delete message"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM messages WHERE id = ?", (message_id,))
            
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Message not found")
            
            conn.commit()
            return {"message": "Message deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# CONVERSATIONS ENDPOINTS (DMs & Groups)
# ============================================================================

class ConversationCreate(BaseModel):
    name: str
    is_group: bool = False
    creator_id: Optional[int] = None
    member_ids: List[int] = []


class ConversationMessage(BaseModel):
    sender_id: int
    sender_name: str
    content: str


def ensure_conversations_tables():
    """Create conversations tables if they don't exist"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                is_group INTEGER DEFAULT 0,
                creator_id INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # Conversation members table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                joined_at TEXT,
                last_read_at TEXT,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)
        
        # Conversation messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                sender_id INTEGER,
                sender_name TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)
        
        conn.commit()


@app.get("/api/conversations")
def get_conversations(user_id: Optional[int] = None):
    """Get all conversations for a user"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            
            if user_id:
                # Get conversations where user is a member
                cursor.execute("""
                    SELECT DISTINCT c.*, 
                           (SELECT content FROM conversation_messages 
                            WHERE conversation_id = c.id 
                            ORDER BY created_at DESC LIMIT 1) as last_message,
                           (SELECT created_at FROM conversation_messages 
                            WHERE conversation_id = c.id 
                            ORDER BY created_at DESC LIMIT 1) as last_message_at,
                           (SELECT COUNT(*) FROM conversation_members 
                            WHERE conversation_id = c.id) as member_count,
                           (SELECT COUNT(*) FROM conversation_messages cm
                            WHERE cm.conversation_id = c.id 
                            AND cm.created_at > COALESCE(
                                (SELECT last_read_at FROM conversation_members 
                                 WHERE conversation_id = c.id AND user_id = ?), 
                                '1970-01-01'
                            )) as unread_count
                    FROM conversations c
                    JOIN conversation_members m ON c.id = m.conversation_id
                    WHERE m.user_id = ?
                    ORDER BY last_message_at DESC NULLS LAST
                """, (user_id, user_id))
            else:
                cursor.execute("""
                    SELECT c.*, 
                           (SELECT content FROM conversation_messages 
                            WHERE conversation_id = c.id 
                            ORDER BY created_at DESC LIMIT 1) as last_message,
                           (SELECT created_at FROM conversation_messages 
                            WHERE conversation_id = c.id 
                            ORDER BY created_at DESC LIMIT 1) as last_message_at,
                           (SELECT COUNT(*) FROM conversation_members 
                            WHERE conversation_id = c.id) as member_count,
                           0 as unread_count
                    FROM conversations c
                    ORDER BY last_message_at DESC NULLS LAST
                """)
            
            conversations = []
            for row in cursor.fetchall():
                conv = dict(row)
                # Decrypt last_message if encrypted
                if ENCRYPTION_AVAILABLE and conv.get('last_message'):
                    conv['last_message'] = decrypt(conv['last_message'])
                conversations.append(conv)
            return {"conversations": conversations, "count": len(conversations)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/conversations")
def create_conversation(conv: ConversationCreate):
    """Create new conversation (DM or Group)"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            # For DMs, check if conversation already exists between these users
            if not conv.is_group and len(conv.member_ids) == 2:
                cursor.execute("""
                    SELECT c.id FROM conversations c
                    WHERE c.is_group = 0
                    AND (SELECT COUNT(*) FROM conversation_members 
                         WHERE conversation_id = c.id) = 2
                    AND EXISTS (SELECT 1 FROM conversation_members 
                                WHERE conversation_id = c.id AND user_id = ?)
                    AND EXISTS (SELECT 1 FROM conversation_members 
                                WHERE conversation_id = c.id AND user_id = ?)
                """, (conv.member_ids[0], conv.member_ids[1]))
                
                existing = cursor.fetchone()
                if existing:
                    return {"message": "Conversation exists", "id": existing[0]}
            
            # Create conversation
            cursor.execute("""
                INSERT INTO conversations (name, is_group, creator_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (conv.name, 1 if conv.is_group else 0, conv.creator_id, now, now))
            
            conversation_id = cursor.lastrowid
            
            # Add members
            for user_id in conv.member_ids:
                cursor.execute("""
                    INSERT INTO conversation_members (conversation_id, user_id, joined_at)
                    VALUES (?, ?, ?)
                """, (conversation_id, user_id, now))
            
            conn.commit()
            return {"message": "Conversation created", "id": conversation_id}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: int):
    """Get conversation details"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
            conv = cursor.fetchone()
            
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found")
            
            # Get members
            cursor.execute("""
                SELECT cm.user_id, u.username, u.full_name
                FROM conversation_members cm
                LEFT JOIN users u ON cm.user_id = u.id
                WHERE cm.conversation_id = ?
            """, (conversation_id,))
            members = [dict(row) for row in cursor.fetchall()]
            
            result = dict(conv)
            result["members"] = members
            
            return {"conversation": result}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: int, limit: int = 100):
    """Get messages for a conversation - DECRYPTED"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM conversation_messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                LIMIT ?
            """, (conversation_id, limit))
            
            messages = []
            for row in cursor.fetchall():
                msg = dict(row)
                # DECRYPT content before returning
                if ENCRYPTION_AVAILABLE and msg.get('content'):
                    msg['content'] = decrypt(msg['content'])
                messages.append(msg)
            
            return {"messages": messages, "count": len(messages)}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/conversations/{conversation_id}/messages")
def send_conversation_message(conversation_id: int, msg: ConversationMessage):
    """Send message to conversation - ENCRYPTED"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            # Check conversation exists
            cursor.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Conversation not found")
            
            # ENCRYPT content before storing
            encrypted_content = encrypt(msg.content) if ENCRYPTION_AVAILABLE else msg.content
            
            # Insert message with encrypted content
            cursor.execute("""
                INSERT INTO conversation_messages (conversation_id, sender_id, sender_name, content, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (conversation_id, msg.sender_id, msg.sender_name, encrypted_content, now))
            
            message_id = cursor.lastrowid
            
            # Update conversation updated_at
            cursor.execute("""
                UPDATE conversations SET updated_at = ? WHERE id = ?
            """, (now, conversation_id))
            
            conn.commit()
            return {"message": "Message sent", "id": message_id}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.put("/api/conversations/{conversation_id}/read")
def mark_conversation_read(conversation_id: int, user_id: Optional[int] = None):
    """Mark conversation as read for a user"""
    try:
        ensure_conversations_tables()
        
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            
            if user_id:
                cursor.execute("""
                    UPDATE conversation_members 
                    SET last_read_at = ?
                    WHERE conversation_id = ? AND user_id = ?
                """, (now, conversation_id, user_id))
            else:
                cursor.execute("""
                    UPDATE conversation_members 
                    SET last_read_at = ?
                    WHERE conversation_id = ?
                """, (now, conversation_id))
            
            conn.commit()
            return {"message": "Marked as read"}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: int):
    """Delete conversation"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Delete messages first
            cursor.execute("DELETE FROM conversation_messages WHERE conversation_id = ?", (conversation_id,))
            
            # Delete members
            cursor.execute("DELETE FROM conversation_members WHERE conversation_id = ?", (conversation_id,))
            
            # Delete conversation
            cursor.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Conversation not found")
            
            conn.commit()
            return {"message": "Conversation deleted"}
    except HTTPException:
        raise
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# PDF GENERATION ENDPOINTS
# ============================================================================

# Import PDF generator
try:
    from utils.quotation_pdf_generator import QuotationPDFGenerator, get_quotations_dir
    PDF_GENERATOR_AVAILABLE = True
    print("[OK] PDF Generator loaded successfully")
except ImportError as e:
    PDF_GENERATOR_AVAILABLE = False
    print(f"[!] PDF Generator not available: {e}")


@app.get("/api/quotations/{quotation_id}/pdf")
async def generate_quotation_pdf(quotation_id: int, hide_prices: bool = False):
    """
    Generate and return quotation PDF
    
    GET /api/quotations/{quotation_id}/pdf
    GET /api/quotations/{quotation_id}/pdf?hide_prices=true
    
    Query Parameters:
        hide_prices: If true, generates PDF without prices (default: false)
    
    Returns:
        PDF file download
    """
    if not PDF_GENERATOR_AVAILABLE:
        raise HTTPException(
            status_code=500, 
            detail="PDF Generator not available. Install reportlab: pip install reportlab"
        )
    
    try:
        # Check if quotation exists
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT quote_number FROM quotations WHERE id = ?", (quotation_id,))
            row = cursor.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail="Quotation not found")
            
            quote_number = row['quote_number']
        
        # Generate PDF
        generator = QuotationPDFGenerator(DB_PATH)
        
        # Create output path
        output_dir = get_quotations_dir()
        clean_number = quote_number.replace('/', '-').replace('\\', '-').replace("'", "")
        
        # Add suffix if hiding prices
        suffix = "_no_prices" if hide_prices else ""
        output_path = output_dir / f"Προσφορά_{clean_number}{suffix}.pdf"
        
        # Generate PDF
        success = generator.create_quotation_pdf(quotation_id, str(output_path), hide_prices=hide_prices)
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to generate PDF")
        
        # Update pdf_path in database
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE quotations SET pdf_path = ?, updated_at = ? WHERE id = ?",
                (str(output_path), datetime.now().isoformat(), quotation_id)
            )
            conn.commit()
        
        # Return PDF file
        return FileResponse(
            path=str(output_path),
            filename=f"Προσφορά_{clean_number}.pdf",
            media_type="application/pdf"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")


@app.get("/api/quotations/{quotation_id}/pdf/url")
async def get_quotation_pdf_url(quotation_id: int, hide_prices: bool = False):
    """
    Generate PDF and return URL to download it
    
    GET /api/quotations/{quotation_id}/pdf/url
    GET /api/quotations/{quotation_id}/pdf/url?hide_prices=true
    
    Returns:
    {
        "success": true,
        "pdf_url": "/exports/quotations/Προσφορά_XXX.pdf",
        "filename": "Προσφορά_XXX.pdf",
        "quotation_id": 1
    }
    """
    if not PDF_GENERATOR_AVAILABLE:
        raise HTTPException(
            status_code=500, 
            detail="PDF Generator not available"
        )
    
    try:
        # Check if quotation exists
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT quote_number FROM quotations WHERE id = ?", (quotation_id,))
            row = cursor.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail="Quotation not found")
            
            quote_number = row['quote_number']
        
        # Generate PDF
        generator = QuotationPDFGenerator(DB_PATH)
        
        # Create output path
        output_dir = get_quotations_dir()
        clean_number = quote_number.replace('/', '-').replace('\\', '-').replace("'", "")
        suffix = "_no_prices" if hide_prices else ""
        filename = f"Προσφορά_{clean_number}{suffix}.pdf"
        output_path = output_dir / filename
        
        # Generate PDF
        success = generator.create_quotation_pdf(quotation_id, str(output_path), hide_prices=hide_prices)
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to generate PDF")
        
        # Update pdf_path in database
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE quotations SET pdf_path = ?, updated_at = ? WHERE id = ?",
                (str(output_path), datetime.now().isoformat(), quotation_id)
            )
            conn.commit()
        
        return {
            "success": True,
            "pdf_url": f"/exports/quotations/{filename}",
            "filename": filename,
            "quotation_id": quotation_id,
            "hide_prices": hide_prices
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")


# ============================================================================
# ERROR HANDLER
# ============================================================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "path": str(request.url)
        }
    )


# ============================================================================
# DASHBOARD CHARTS DATA
# ============================================================================

@app.get("/api/dashboard/charts")
def get_dashboard_charts():
    """Get data for dashboard charts"""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Sales by month (based on quotations accepted)
            cursor.execute("""
                SELECT strftime('%m', created_at) as month, COUNT(*) as count
                FROM quotations
                WHERE status = 'accepted' AND created_at >= date('now', '-6 months')
                GROUP BY month
                ORDER BY month
            """)
            months_gr = ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μάι', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ']
            sales = []
            for row in cursor.fetchall():
                month_idx = int(row['month']) - 1
                sales.append({'month': months_gr[month_idx], 'value': row['count']})
            
            # Stock status
            cursor.execute("""
                SELECT status, COUNT(*) as count
                FROM serials
                GROUP BY status
            """)
            stock = {}
            for row in cursor.fetchall():
                stock[row['status']] = row['count']
            
            # Quotations by status
            cursor.execute("""
                SELECT status, COUNT(*) as count
                FROM quotations
                GROUP BY status
            """)
            quotations = {}
            for row in cursor.fetchall():
                quotations[row['status']] = row['count']
            
            # Top categories
            cursor.execute("""
                SELECT category, COUNT(*) as count
                FROM products
                WHERE category IS NOT NULL AND category != ''
                GROUP BY category
                ORDER BY count DESC
                LIMIT 5
            """)
            categories = [{'name': row['category'], 'count': row['count']} for row in cursor.fetchall()]
            
            return {
                'sales': sales,
                'stock': stock,
                'quotations': quotations,
                'categories': categories
            }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# EXPORT ENDPOINTS (Excel, PDF)
# ============================================================================

@app.get("/api/export/{entity_type}")
def export_data(entity_type: str, format: str = "excel"):
    """Export data to Excel or CSV"""
    import csv
    import io
    from fastapi.responses import StreamingResponse
    
    valid_types = ['customers', 'products', 'serials', 'quotations']
    if entity_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid entity type")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get data based on entity type
            if entity_type == 'customers':
                cursor.execute("SELECT id, code, name, phone, email, address, created_at FROM customers ORDER BY name")
                headers = ['ID', 'Κωδικός', 'Επωνυμία', 'Τηλέφωνο', 'Email', 'Διεύθυνση', 'Ημ/νία']
            elif entity_type == 'products':
                cursor.execute("SELECT id, sku, name, brand, category, sale_price, stock_quantity FROM products ORDER BY name")
                headers = ['ID', 'SKU', 'Όνομα', 'Μάρκα', 'Κατηγορία', 'Τιμή', 'Απόθεμα']
            elif entity_type == 'serials':
                cursor.execute("""
                    SELECT s.id, s.serial_number, p.name, s.status, c.name as customer, s.created_at
                    FROM serials s
                    LEFT JOIN products p ON s.product_id = p.id
                    LEFT JOIN customers c ON s.customer_id = c.id
                    ORDER BY s.created_at DESC
                """)
                headers = ['ID', 'Serial', 'Προϊόν', 'Κατάσταση', 'Πελάτης', 'Ημ/νία']
            elif entity_type == 'quotations':
                cursor.execute("""
                    SELECT q.id, q.quotation_number, c.name, q.total_amount, q.status, q.created_at
                    FROM quotations q
                    LEFT JOIN customers c ON q.customer_id = c.id
                    ORDER BY q.created_at DESC
                """)
                headers = ['ID', 'Αριθμός', 'Πελάτης', 'Σύνολο', 'Κατάσταση', 'Ημ/νία']
            
            rows = cursor.fetchall()
            
            # Create CSV
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(headers)
            
            for row in rows:
                writer.writerow([row[i] if row[i] is not None else '' for i in range(len(headers))])
            
            output.seek(0)
            
            # Return as downloadable file
            filename = f"{entity_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename={filename}"}
            )
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/export/{entity_type}/pdf")
def export_pdf(entity_type: str):
    """Export data to PDF"""
    from fastapi.responses import FileResponse
    import os
    
    valid_types = ['customers', 'products', 'serials', 'quotations']
    if entity_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid entity type")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get data
            if entity_type == 'customers':
                cursor.execute("SELECT code, name, phone, email FROM customers ORDER BY name LIMIT 100")
                title = "Κατάλογος Πελατών"
                headers = ['Κωδικός', 'Επωνυμία', 'Τηλέφωνο', 'Email']
            elif entity_type == 'products':
                cursor.execute("SELECT sku, name, brand, sale_price, stock_quantity FROM products ORDER BY name LIMIT 100")
                title = "Κατάλογος Προϊόντων"
                headers = ['SKU', 'Όνομα', 'Μάρκα', 'Τιμή', 'Απόθεμα']
            elif entity_type == 'serials':
                cursor.execute("""
                    SELECT s.serial_number, p.name, s.status, c.name
                    FROM serials s
                    LEFT JOIN products p ON s.product_id = p.id
                    LEFT JOIN customers c ON s.customer_id = c.id
                    ORDER BY s.created_at DESC LIMIT 100
                """)
                title = "Κατάλογος Serials"
                headers = ['Serial', 'Προϊόν', 'Κατάσταση', 'Πελάτης']
            elif entity_type == 'quotations':
                cursor.execute("""
                    SELECT q.quotation_number, c.name, q.total_amount, q.status
                    FROM quotations q
                    LEFT JOIN customers c ON q.customer_id = c.id
                    ORDER BY q.created_at DESC LIMIT 100
                """)
                title = "Κατάλογος Προσφορών"
                headers = ['Αριθμός', 'Πελάτης', 'Σύνολο', 'Κατάσταση']
            
            rows = cursor.fetchall()
            
            # Generate simple HTML for PDF
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    body {{ font-family: Arial, sans-serif; padding: 20px; }}
                    h1 {{ color: #1a1a2e; border-bottom: 2px solid #ffd700; padding-bottom: 10px; }}
                    table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                    th {{ background: #1a1a2e; color: white; padding: 12px; text-align: left; }}
                    td {{ padding: 10px; border-bottom: 1px solid #ddd; }}
                    tr:nth-child(even) {{ background: #f5f5f5; }}
                    .footer {{ margin-top: 30px; text-align: center; color: #888; font-size: 12px; }}
                </style>
            </head>
            <body>
                <h1>My Company</h1>
                <h2>{title}</h2>
                <p>Ημερομηνία: {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>
                <table>
                    <tr>{''.join(f'<th>{h}</th>' for h in headers)}</tr>
            """
            
            for row in rows:
                html += '<tr>'
                for i in range(len(headers)):
                    val = row[i] if row[i] is not None else '-'
                    html += f'<td>{val}</td>'
                html += '</tr>'
            
            html += f"""
                </table>
                <div class="footer">
                    <p>Σύνολο εγγραφών: {len(rows)}</p>
                    <p>Warehouse Management System</p>
                </div>
            </body>
            </html>
            """
            
            # Save as HTML (browsers can print to PDF)
            filename = f"{entity_type}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            filepath = os.path.join(BASE_DIR, "exports", filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html)
            
            return FileResponse(
                filepath,
                media_type="text/html",
                filename=filename
            )
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# GLOBAL SEARCH ENDPOINT
# ============================================================================

@app.get("/api/search")
def global_search(q: str, limit: int = 20):
    """
    Global search across all entities
    Searches: customers, products, serials, quotations
    """
    if not q or len(q) < 2:
        return {"results": [], "count": 0}
    
    search_term = f"%{q}%"
    results = []
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Search Customers
            cursor.execute("""
                SELECT id, code, name, 'customer' as type
                FROM customers 
                WHERE name LIKE ? OR code LIKE ?
                LIMIT ?
            """, (search_term, search_term, limit))
            for row in cursor.fetchall():
                results.append({
                    "id": row["id"],
                    "type": "customer",
                    "title": row["name"],
                    "subtitle": row["code"] or "",
                    "icon": "user"
                })
            
            # Search Products
            cursor.execute("""
                SELECT id, name, brand, category, 'product' as type
                FROM products 
                WHERE name LIKE ? OR brand LIKE ? OR category LIKE ? OR sku LIKE ?
                LIMIT ?
            """, (search_term, search_term, search_term, search_term, limit))
            for row in cursor.fetchall():
                results.append({
                    "id": row["id"],
                    "type": "product",
                    "title": row["name"],
                    "subtitle": f"{row['brand']} - {row['category']}",
                    "icon": "box"
                })
            
            # Search Serials
            cursor.execute("""
                SELECT s.id, s.serial_number, p.name as product_name, 'serial' as type
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                WHERE s.serial_number LIKE ?
                LIMIT ?
            """, (search_term, limit))
            for row in cursor.fetchall():
                results.append({
                    "id": row["id"],
                    "type": "serial",
                    "title": row["serial_number"],
                    "subtitle": row["product_name"] or "",
                    "icon": "tag"
                })
            
            # Search Quotations
            cursor.execute("""
                SELECT q.id, q.quotation_number, c.name as customer_name, 'quotation' as type
                FROM quotations q
                LEFT JOIN customers c ON q.customer_id = c.id
                WHERE q.quotation_number LIKE ? OR c.name LIKE ?
                LIMIT ?
            """, (search_term, search_term, limit))
            for row in cursor.fetchall():
                results.append({
                    "id": row["id"],
                    "type": "quotation",
                    "title": row["quotation_number"],
                    "subtitle": row["customer_name"] or "",
                    "icon": "clipboard"
                })
            
            return {
                "results": results[:limit],
                "count": len(results),
                "query": q
            }
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# BULK OPERATIONS ENDPOINTS
# ============================================================================

class BulkDeleteRequest(BaseModel):
    entity_type: str
    ids: List[int]


class BulkUpdateRequest(BaseModel):
    entity_type: str
    ids: List[int]
    updates: dict


@app.post("/api/bulk/delete")
def bulk_delete(request: BulkDeleteRequest):
    """Delete multiple items at once"""
    valid_types = ['customer', 'product', 'serial', 'quotation']
    
    if request.entity_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid entity type")
    
    if not request.ids:
        raise HTTPException(status_code=400, detail="No IDs provided")
    
    table_map = {
        'customer': 'customers',
        'product': 'products',
        'serial': 'serials',
        'quotation': 'quotations'
    }
    
    table = table_map[request.entity_type]
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Get names for audit log
            names = []
            placeholders = ','.join(['?' for _ in request.ids])
            cursor.execute(f"SELECT id, name FROM {table} WHERE id IN ({placeholders})", request.ids)
            for row in cursor.fetchall():
                names.append({"id": row["id"], "name": row["name"]})
            
            # Delete
            cursor.execute(f"DELETE FROM {table} WHERE id IN ({placeholders})", request.ids)
            deleted = cursor.rowcount
            conn.commit()
            
            # Invalidate cache
            cache.invalidate(request.entity_type)
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='bulk_delete',
                    entity_type=request.entity_type,
                    details={'count': deleted, 'ids': request.ids}
                )
            
            return {"message": f"Deleted {deleted} items", "count": deleted}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/api/bulk/update")
def bulk_update(request: BulkUpdateRequest):
    """Update multiple items at once"""
    valid_types = ['customer', 'product', 'serial', 'quotation']
    
    if request.entity_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid entity type")
    
    if not request.ids or not request.updates:
        raise HTTPException(status_code=400, detail="No IDs or updates provided")
    
    table_map = {
        'customer': 'customers',
        'product': 'products',
        'serial': 'serials',
        'quotation': 'quotations'
    }
    
    # Allowed fields per entity type
    allowed_fields = {
        'customer': ['name', 'code', 'phone', 'email', 'address'],
        'product': ['name', 'brand', 'category', 'sale_price', 'stock_quantity'],
        'serial': ['status', 'customer_id', 'notes'],
        'quotation': ['status', 'notes']
    }
    
    table = table_map[request.entity_type]
    
    # Filter updates to only allowed fields
    safe_updates = {k: v for k, v in request.updates.items() if k in allowed_fields[request.entity_type]}
    
    if not safe_updates:
        raise HTTPException(status_code=400, detail="No valid fields to update")
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Build update query
            set_clause = ', '.join([f"{k} = ?" for k in safe_updates.keys()])
            values = list(safe_updates.values())
            
            placeholders = ','.join(['?' for _ in request.ids])
            query = f"UPDATE {table} SET {set_clause}, updated_at = ? WHERE id IN ({placeholders})"
            
            from datetime import datetime
            values.append(datetime.now().isoformat())
            values.extend(request.ids)
            
            cursor.execute(query, values)
            updated = cursor.rowcount
            conn.commit()
            
            # Invalidate cache
            cache.invalidate(request.entity_type)
            
            # Audit log
            if AUDIT_AVAILABLE:
                log_action(
                    action='bulk_update',
                    entity_type=request.entity_type,
                    details={'count': updated, 'ids': request.ids, 'fields': list(safe_updates.keys())}
                )
            
            return {"message": f"Updated {updated} items", "count": updated}
    except Exception as e:
        _log.error("Unhandled error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# ATTACHMENTS ENDPOINTS (Photos - ENCRYPTED)
# ============================================================================

# Import attachments module
try:
    from utils.attachments import (
        save_attachment, get_attachment, get_attachment_file,
        get_entity_attachments, delete_attachment
    )
    ATTACHMENTS_AVAILABLE = True
    print("[OK] Attachments module loaded")
except ImportError as e:
    ATTACHMENTS_AVAILABLE = False
    print(f"[WARN] Attachments not available: {e}")


class AttachmentUpload(BaseModel):
    entity_type: str
    entity_id: int
    file_data: str  # Base64
    original_name: str
    mime_type: str = "image/jpeg"
    description: Optional[str] = None
    uploaded_by: Optional[int] = None
    uploaded_by_name: Optional[str] = None
    gps_latitude: Optional[float] = None
    gps_longitude: Optional[float] = None


@app.post("/api/attachments")
def upload_attachment(data: AttachmentUpload):
    """Upload attachment (photo) with encryption"""
    if not ATTACHMENTS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Attachments not available")
    
    result = save_attachment(
        entity_type=data.entity_type,
        entity_id=data.entity_id,
        file_data=data.file_data,
        original_name=data.original_name,
        mime_type=data.mime_type,
        description=data.description,
        uploaded_by=data.uploaded_by,
        uploaded_by_name=data.uploaded_by_name,
        gps_latitude=data.gps_latitude,
        gps_longitude=data.gps_longitude
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Upload failed"))
    
    # Audit log
    if AUDIT_AVAILABLE:
        log_action(
            action='create',
            entity_type='attachment',
            entity_id=result.get("id"),
            details={'for': data.entity_type, 'entity_id': data.entity_id}
        )
    
    return result


@app.get("/api/attachments/{attachment_id}")
def get_attachment_info(attachment_id: int):
    """Get attachment metadata"""
    if not ATTACHMENTS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Attachments not available")
    
    attachment = get_attachment(attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")
    
    return {"attachment": attachment}


@app.get("/api/attachments/{attachment_id}/download")
def download_attachment(attachment_id: int):
    """Download attachment file (decrypted)"""
    if not ATTACHMENTS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Attachments not available")
    
    from fastapi.responses import Response
    
    attachment = get_attachment(attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")
    
    file_data = get_attachment_file(attachment_id)
    if not file_data:
        raise HTTPException(status_code=404, detail="File not found")
    
    return Response(
        content=file_data,
        media_type=attachment.get('mime_type', 'application/octet-stream'),
        headers={"Content-Disposition": f"inline; filename={attachment.get('original_name', 'file')}"}
    )


@app.get("/api/attachments/entity/{entity_type}/{entity_id}")
def get_attachments_for_entity(entity_type: str, entity_id: int):
    """Get all attachments for an entity"""
    if not ATTACHMENTS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Attachments not available")
    
    attachments = get_entity_attachments(entity_type, entity_id)
    return {"attachments": attachments, "count": len(attachments)}


@app.delete("/api/attachments/{attachment_id}")
def remove_attachment(attachment_id: int):
    """Delete attachment"""
    if not ATTACHMENTS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Attachments not available")
    
    # Get info for audit log
    attachment = get_attachment(attachment_id)
    
    if not delete_attachment(attachment_id):
        raise HTTPException(status_code=404, detail="Attachment not found")
    
    # Audit log
    if AUDIT_AVAILABLE and attachment:
        log_action(
            action='delete',
            entity_type='attachment',
            entity_id=attachment_id,
            details={'for': attachment.get('entity_type'), 'entity_id': attachment.get('entity_id')}
        )
    
    return {"message": "Attachment deleted"}


# ============================================================================
# GPS TRACKING ENDPOINTS (ENCRYPTED)
# ============================================================================

# Import GPS module
try:
    from utils.gps_tracking import (
        update_location, get_current_locations, get_user_location,
        get_user_history, set_user_status
    )
    GPS_AVAILABLE = True
    print("[OK] GPS tracking module loaded")
except ImportError as e:
    GPS_AVAILABLE = False
    print(f"[WARN] GPS tracking not available: {e}")


class GPSUpdate(BaseModel):
    user_id: int
    latitude: float
    longitude: float
    username: Optional[str] = None
    accuracy: Optional[float] = None
    altitude: Optional[float] = None
    speed: Optional[float] = None
    heading: Optional[float] = None
    address: Optional[str] = None
    note: Optional[str] = None
    battery_level: Optional[int] = None


@app.post("/api/gps/update")
def update_gps_location(data: GPSUpdate):
    """Update user's GPS location (ENCRYPTED)"""
    if not GPS_AVAILABLE:
        raise HTTPException(status_code=503, detail="GPS tracking not available")
    
    result = update_location(
        user_id=data.user_id,
        latitude=data.latitude,
        longitude=data.longitude,
        username=data.username,
        accuracy=data.accuracy,
        altitude=data.altitude,
        speed=data.speed,
        heading=data.heading,
        address=data.address,
        note=data.note,
        battery_level=data.battery_level
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Update failed"))
    
    return result


@app.get("/api/gps/current")
def get_all_current_locations():
    """Get current location of all active users (DECRYPTED)"""
    if not GPS_AVAILABLE:
        raise HTTPException(status_code=503, detail="GPS tracking not available")
    
    locations = get_current_locations()
    return {"locations": locations, "count": len(locations)}


@app.get("/api/gps/user/{user_id}")
def get_user_current_location(user_id: int):
    """Get current location of specific user (DECRYPTED)"""
    if not GPS_AVAILABLE:
        raise HTTPException(status_code=503, detail="GPS tracking not available")
    
    location = get_user_location(user_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    return {"location": location}


@app.get("/api/gps/user/{user_id}/history")
def get_user_location_history(
    user_id: int,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    limit: int = 100
):
    """Get location history for a user (DECRYPTED)"""
    if not GPS_AVAILABLE:
        raise HTTPException(status_code=503, detail="GPS tracking not available")
    
    history = get_user_history(user_id, from_date, to_date, limit)
    return {"history": history, "count": len(history)}


@app.put("/api/gps/user/{user_id}/status")
def update_user_status(user_id: int, status: str):
    """Update user status (active, inactive, busy, break)"""
    if not GPS_AVAILABLE:
        raise HTTPException(status_code=503, detail="GPS tracking not available")
    
    if status not in ['active', 'inactive', 'busy', 'break']:
        raise HTTPException(status_code=400, detail="Invalid status")
    
    if not set_user_status(user_id, status):
        raise HTTPException(status_code=500, detail="Failed to update status")
    
    return {"message": "Status updated", "status": status}


# ============================================================================
# BACKUP ENDPOINTS
# ============================================================================

# Import backup module
try:
    from utils.backup import backup_manager, init_backup_scheduler
    BACKUP_AVAILABLE = True
    # Start backup scheduler
    init_backup_scheduler()
    print("[OK] Backup system loaded & scheduler started")
except ImportError as e:
    BACKUP_AVAILABLE = False
    print(f"[WARN] Backup system not available: {e}")


@app.get("/api/backup/list")
def list_backups():
    """List all available backups"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    backups = backup_manager.list_backups()
    return {"backups": backups, "count": len(backups)}


@app.post("/api/backup/create")
def create_backup():
    """Create a new backup manually"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    result = backup_manager.create_backup(manual=True)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Backup failed"))
    
    # Audit log
    if AUDIT_AVAILABLE:
        log_action(
            action='backup_create',
            entity_type='system',
            details={'backup_name': result.get('backup_name')}
        )
    
    return result


@app.post("/api/backup/restore/{backup_name}")
def restore_backup(backup_name: str):
    """Restore from a backup"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    result = backup_manager.restore_backup(backup_name)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Restore failed"))
    
    # Audit log
    if AUDIT_AVAILABLE:
        log_action(
            action='backup_restore',
            entity_type='system',
            details={'backup_name': backup_name}
        )
    
    return result


@app.delete("/api/backup/{backup_name}")
def delete_backup(backup_name: str):
    """Delete a backup"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    if not backup_manager.delete_backup(backup_name):
        raise HTTPException(status_code=404, detail="Backup not found")
    
    return {"message": "Backup deleted", "backup_name": backup_name}


@app.get("/api/backup/config")
def get_backup_config():
    """Get backup configuration"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    return backup_manager.config


@app.put("/api/backup/config")
def update_backup_config(config: dict):
    """Update backup configuration"""
    if not BACKUP_AVAILABLE:
        raise HTTPException(status_code=503, detail="Backup system not available")
    
    # Update only allowed fields
    allowed = ['enabled', 'interval_hours', 'keep_days', 'compress', 'encrypt']
    for key in allowed:
        if key in config:
            backup_manager.config[key] = config[key]
    
    backup_manager.save_config()
    
    return backup_manager.config


# ============================================================================
# STATIC FILES - Mount AFTER API routes
# ============================================================================

# Mount assets folder - accessible at /assets/
if os.path.exists(os.path.join(BASE_DIR, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(BASE_DIR, "assets")), name="assets")
    print(f"[DIR] Static files: /assets -> {os.path.join(BASE_DIR, 'assets')}")

# Mount exports folder - accessible at /exports/ (for PDF downloads)
if os.path.exists(os.path.join(BASE_DIR, "exports")):
    app.mount("/exports", StaticFiles(directory=os.path.join(BASE_DIR, "exports")), name="exports")
    print(f"[DIR] Exports: /exports -> {os.path.join(BASE_DIR, 'exports')}")
else:
    # Create exports directory if it doesn't exist
    os.makedirs(os.path.join(BASE_DIR, "exports", "quotations"), exist_ok=True)
    app.mount("/exports", StaticFiles(directory=os.path.join(BASE_DIR, "exports")), name="exports")
    print(f"[DIR] Exports: /exports -> {os.path.join(BASE_DIR, 'exports')} (created)")

# Mount mobile app - accessible at /mobile/
if os.path.exists(os.path.join(BASE_DIR, "ui", "mobile")):
    app.mount("/mobile", StaticFiles(directory=os.path.join(BASE_DIR, "ui", "mobile"), html=True), name="mobile")
    print(f"[MOBILE] Mobile app: /mobile -> {os.path.join(BASE_DIR, 'ui', 'mobile')}")


# ============================================================================
# ============================================================================
# BACKGROUND SESSION PURGE
# ============================================================================

def _start_session_purge_daemon():
    """Evict expired sessions every 10 minutes so active_sessions doesn't grow unbounded."""
    def _loop():
        while True:
            time.sleep(600)
            _purge_expired_sessions()
    t = threading.Thread(target=_loop, daemon=True, name="session-purge")
    t.start()

_start_session_purge_daemon()
_purge_expired_sessions()  # immediate purge on startup


# ============================================================================
# MAIN - HTTPS ENABLED
# ============================================================================

if __name__ == "__main__":
    import ssl
    from pathlib import Path
    
    # SSL Certificate paths
    CERTS_DIR = Path(BASE_DIR) / "certs"
    CERT_FILE = CERTS_DIR / "server.crt"
    KEY_FILE = CERTS_DIR / "server.key"
    
    # Generate self-signed certificate if not exists
    if not CERT_FILE.exists() or not KEY_FILE.exists():
        print("[SSL] Generating self-signed certificate...")
        CERTS_DIR.mkdir(exist_ok=True)
        
        try:
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.backends import default_backend
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.hazmat.primitives import serialization
            import datetime as _dt  # aliased: a bare 'import datetime' here shadowed datetime.now() for the whole server
            import socket
            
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
                local_ip = "192.168.1.100"
            
            # Build certificate
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "GR"),
                x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Greece"),
                x509.NameAttribute(NameOID.LOCALITY_NAME, "City"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "My Company"),
                x509.NameAttribute(NameOID.COMMON_NAME, "Warehouse Manager"),
            ])
            
            cert = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(issuer)
                .public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(_dt.datetime.now(_dt.timezone.utc))
                .not_valid_after(_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=3650))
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
            
            # Save certificate
            with open(CERT_FILE, "wb") as f:
                f.write(cert.public_bytes(serialization.Encoding.PEM))
            
            # Save key
            with open(KEY_FILE, "wb") as f:
                f.write(key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.TraditionalOpenSSL,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            
            print(f"[SSL] Certificate generated for: localhost, {hostname}, 127.0.0.1, {local_ip}")
        except Exception as e:
            print(f"[SSL] Error generating certificate: {e}")
            print("[SSL] Server cannot start without SSL certificate!")
            sys.exit(1)
    
    # Get local IP for display
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except:
        local_ip = "YOUR-IP"
    
    print("=" * 70)
    print("[WMS] Starting Warehouse Manager API Server (HTTPS)")
    print("=" * 70)
    print(f"[OK] HTTPS Server: https://0.0.0.0:8443")
    print(f"[OK] API Docs: https://localhost:8443/docs")
    print(f"[OK] Mobile App: https://{local_ip}:8443/mobile/")
    print(f"[OK] SSL Certificate: {CERT_FILE}")
    print(f"[DB] Database: {DB_PATH}")
    print("=" * 70)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8443,
        ssl_keyfile=str(KEY_FILE),
        ssl_certfile=str(CERT_FILE),
        log_level="info"
    )