# Warehouse Manager
**Desktop + mobile warehouse system with per-serial tracking**

A Windows desktop app (CustomTkinter) with a built-in HTTPS API (FastAPI) and an
installable mobile web app, built for a small company that sells and installs
equipment. Everything runs on one PC on the local network; phones connect to it
over Wi-Fi.

- **Products & serials:** every unit has its own serial with a status
  (Available / Assigned / Faulty), supplier, customer and install location.
  Stock counts are kept by database triggers.
- **Barcode / QR scanning** from the desktop (webcam) and from the phone camera.
- **Quotations** with line items and a generated PDF.
- **Customers & suppliers** with full history; customer contact details are
  encrypted at rest.
- **Roles** (admin, manager, storekeeper, technician, monitoring centre) with
  per-tab permissions, audit log, task board, internal messaging, backups.
- **Mobile app** that works offline and syncs when back online.

> Your company's name, address and registration numbers for the quotation PDF go
> in `utils/quotation_pdf_generator.py` (`COMPANY_*` constants) and in
> **Settings → Company** inside the app.

---

## Quick Start

```
Double-click START.bat
```

Or from a terminal:
```bash
py -3.11 main.py
```

The desktop app and mobile/API servers start automatically together.

---

## First-Time Setup

If `warehouse.db` doesn't exist yet, run setup once:
```bash
py -3.11 setup.py
```

This creates the database, default directories, and the admin account.

**Default login:** `admin` / `admin123` — change it after first login.

---

## System Requirements

- **Python 3.11** (required — 3.13 has a tkinter incompatibility)
- **Windows 10/11** 64-bit
- **RAM:** 4 GB minimum, 8 GB recommended

Install dependencies:
```bash
py -3.11 -m pip install -r requirements.txt
```

---

## User Roles

| Tab | admin | manager | apothikarios | technician | kls |
|-----|-------|---------|--------------|------------|-----|
| Αποθήκη | ✓ | ✓ | ✓ | ✓ | — |
| Πελάτες | ✓ | ✓ | ✓ | ✓ | ✓ |
| Προμηθευτές | ✓ | ✓ | ✓ | — | — |
| Προσφορές | ✓ | ✓ | ✓ | — | ✓* |
| Αναφορές | ✓ | ✓ | ✓ | — | — |
| Σαρωτής | ✓ | ✓ | ✓ | ✓ | — |
| Ρυθμίσεις | ✓ | ✓ | ✓ | ✓ | ✓ |

*kls sees only quotations with `kls_visible = 1`.

**Role hierarchy:** admin > manager > apothikarios > technician > kls  
Each role can only manage users with lower roles than itself.

---

## Mobile App

The mobile web app runs at `https://<local-ip>:8443/mobile/` when the desktop app is running.  
Accept the self-signed certificate warning on first visit.  
A self-signed certificate is generated into `certs/` on first run (that folder is git-ignored).

---

## Database Schema

**File:** `warehouse.db` (SQLite 3)  
**PII encryption:** customer `phone`, `email`, `address`, `notes` are Fernet-encrypted at rest (`utils/encryption.py`). SQL LIKE won't work on encrypted fields — search is done in Python after decryption.

### `products`
| Column | Notes |
|--------|-------|
| id, name, brand, model, category | |
| purchase_price, sale_price | `sale_price` → accessed as `product.selling_price` in code |
| sku, stock_quantity | `stock_quantity` is auto-maintained by triggers on `serials` — do not set manually |
| image_path | Relative path under `assets/images/products/` |

### `serials`
| Column | Notes |
|--------|-------|
| id, serial_number UNIQUE | |
| product_id, supplier_id, customer_id | FKs |
| status | `Available` / `Assigned` / `Faulty` |
| color, manufacturer, location, notes, purchase_date, installation_date | |

### `customers`
| Column | Notes |
|--------|-------|
| id, code UNIQUE, name | Plain text |
| phone, email, address, notes | **Encrypted** |

### `suppliers`
| Column | Notes |
|--------|-------|
| id, name, contact_person, phone, email, address | |
| status | `Ενεργός` / `Ανενεργός` |

### `quotations`
| Column | Notes |
|--------|-------|
| id, quote_number UNIQUE | e.g. `PRO-2024-123` |
| customer_id, customer_name | FK + denormalized |
| date, total_amount, status | `Draft` / `Sent` / `Accepted` / `Cancelled` |
| kls_visible | 0/1 — controls visibility for kls role |
| pdf_path | Path to generated PDF |

### `quotation_items`
Line items belonging to a quotation (`quotation_id` FK, cascades on delete).

### `tasks`
Kanban board items in the Reports tab.  
`status`: `ΕΚΚΡΕΜΗΣ` / `ΣΕ ΕΞΕΛΙΞΗ` / `ΟΛΟΚΛΗΡΩΜΕΝΗ`  
`priority`: `HIGH` / `MEDIUM` / `LOW`

### `users`
| Column | Notes |
|--------|-------|
| id, username UNIQUE, full_name | |
| password_hash | SHA-256 hex digest |
| role | `admin` / `manager` / `apothikarios` / `technician` / `kls` |

### Supporting tables
| Table | Purpose |
|-------|---------|
| `audit_log` | Every significant action — who did what, when |
| `attachments` | Files attached to any entity (serial, customer, product, quotation) |
| `metadata` | Key-value app settings (company info, last backup, etc.) |
| `messages` / `conversations` / `conversation_members` / `conversation_messages` | Internal messaging (desktop + mobile) |
| `reports` / `report_history` / `report_comments` | Extended project/report tracking |
| `gps_locations` / `gps_current` | Mobile technician GPS history and current position |

---

## Backups

Backups are created from **Settings → Αντίγραφα**. The last 5 backups are kept automatically — the oldest is deleted when a new one is created. Backup files live in `backups/`.

---

## Troubleshooting

**App won't start / tkinter circular import error**  
Use Python 3.11 specifically. Python 3.13 has a known tkinter incompatibility.
```bash
py -3.11 main.py
```

**"ModuleNotFoundError"**  
```bash
py -3.11 -m pip install -r requirements.txt
```

**"Port already in use" (8000 or 8443)**  
Find and kill the conflicting process:
```bash
netstat -ano | findstr :8000
taskkill /F /PID <PID>
```

**App is already running / lock file stale**  
Delete the lock file:
```bash
del %TEMP%\warehouse_manager.lock
```

**Database locked**  
Close all app instances and any SQLite browsers, then restart.

**Slow performance**  
```bash
py -3.11 -c "import sqlite3; c=sqlite3.connect('warehouse.db'); c.execute('VACUUM'); c.close()"
```

**Forgot admin password**  
Reset it directly in the DB (SHA-256 of new password):
```bash
py -3.11 -c "
import sqlite3, hashlib
h = hashlib.sha256(b'newpassword').hexdigest()
c = sqlite3.connect('warehouse.db')
c.execute('UPDATE users SET password_hash=? WHERE username=?', (h,'admin'))
c.commit()
"
```

**pip SSL error**  
```bash
py -3.11 -m pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
```

---

## Security

- Passwords are SHA-256 hashed — never stored in plain text
- Customer PII (phone, email, address, notes) is Fernet-encrypted at rest
- Sessions are stored in an encrypted file (`.session.enc`)
- Change the default `admin`/`admin123` password immediately after first login
- SSL certificate for the mobile server is self-signed — replace with a real cert for production
