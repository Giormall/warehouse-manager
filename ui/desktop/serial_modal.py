"""
Serial Modal Window for Warehouse Manager
COMPREHENSIVE modal with FULL CRUD operations + BULK ACTIONS + HISTORY

Features:
[OK] Add Serial (with Supplier + Color selection)
[OK] Edit Serial
[OK] Delete Serial
[OK] Search serials
[OK] Filter by status (All/Available/Assigned/Faulty)
[OK] Pagination
[OK] BULK OPERATIONS with checkboxes:
   - Assign to Customer
   - Mark as Faulty
   - Return to Warehouse
[OK] View History (Timeline of all serial movements)
[OK] Export to CSV
[OK] Professional UI matching the app theme
[OK] AUTOMATIC MANUFACTURER INHERITANCE from parent product
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import Optional, List, Tuple, Callable
import sqlite3
from utils.db import get_conn
from datetime import datetime
import csv
from ui.desktop.icons import ICONS
from pathlib import Path

try:
    from utils.serial_history import log_serial_action, get_serial_history
    _HISTORY_AVAILABLE = True
except Exception as _e:
    import logging as _logging
    _logging.getLogger(__name__).error("serial_history unavailable — history will not be recorded: %s", _e)
    _HISTORY_AVAILABLE = False
    def log_serial_action(*_a, **_kw): pass
    def get_serial_history(_db, _sid): return []

# Import QR Scanner
try:
    from utils.qr_scanner import open_qr_scanner

    QR_SCANNER_AVAILABLE = True
except Exception:
    QR_SCANNER_AVAILABLE = False
    print("WARNING: QR Scanner not available")
# ============================================================================
# COLORS (App Theme)
# ============================================================================

COLORS = {
    "bg_primary":   "#0d1b2a",
    "bg_secondary": "#162436",
    "bg_modal":     "#1a2a3a",
    "bg_elevated":  "#1f3347",
    "accent":       "#1565c0",
    "accent_hover": "#0d47a1",
    "accent_blue":  "#1976d2",
    "accent_blue_hover": "#1565c0",
    "text_primary":   "#ffffff",
    "text_secondary": "#90caf9",
    "border":       "#1e3a5a",
    "border_light": "#2d5a82",
    "success":      "#2e7d32",
    "success_hover":"#1b5e20",
    "error":        "#c62828",
    "error_hover":  "#b71c1c",
    "warning":      "#f57c00",
}


# ============================================================================
# DATA MODELS
# ============================================================================

class Serial:
    """Serial number data model"""

    def __init__(self, id=None, serial_number="", product_id=0,
                 manufacturer="", supplier_id=None, customer_id=None,
                 status="Available", color="White",
                 purchase_date=None, installation_date=None, location="",
                 notes="",
                 created_at=None, updated_at=None, **_extra):
        self.id = id
        self.serial_number = serial_number
        self.product_id = product_id
        self.manufacturer = manufacturer  # Brand/Κατασκευαστής - INHERITED FROM PRODUCT
        self.supplier_id = supplier_id
        self.customer_id = customer_id
        self.status = status
        self.color = color
        self.purchase_date = purchase_date
        self.installation_date = installation_date
        self.location = location
        self.notes = notes
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()


class Supplier:
    """Supplier data model"""

    def __init__(self, id=None, name="", **_extra):
        self.id = id
        self.name = name


class Customer:
    """Customer data model"""

    def __init__(self, id=None, name="", code="", **_extra):
        self.id = id
        self.name = name
        self.code = code


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class SerialDatabaseManager:
    """Database manager for serials with history tracking"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_product_serials(self, product_id: int, status_filter: str = "",
                            search_term: str = "") -> List[Serial]:
        """Get serials for a product. Pass status_filter='' to return all statuses."""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM serials WHERE product_id = ?"
            params = [product_id]

            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            if search_term:
                query += " AND serial_number LIKE ?"
                params.append(f"%{search_term}%")

            query += " ORDER BY created_at DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()

            return [Serial(**dict(row)) for row in rows]

    def get_suppliers(self) -> List[Supplier]:
        """Get all suppliers"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM suppliers ORDER BY name")
            rows = cursor.fetchall()
            return [Supplier(**dict(row)) for row in rows]

    def get_customers(self) -> List[Customer]:
        """Get all customers"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, code FROM customers ORDER BY name")
            rows = cursor.fetchall()
            return [Customer(**dict(row)) for row in rows]

    def add_serial(self, serial: Serial) -> Tuple[bool, str]:
        """Add new serial"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                # Check for duplicate serial number
                cursor.execute("SELECT id FROM serials WHERE serial_number = ?",
                               (serial.serial_number,))
                if cursor.fetchone():
                    return False, "Ο σειριακός αριθμός υπάρχει ήδη"

                cursor.execute('''
                    INSERT INTO serials (
                        serial_number, product_id, manufacturer, supplier_id, customer_id,
                        status, color, purchase_date, installation_date,
                        location, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    serial.serial_number, serial.product_id, serial.manufacturer,
                    serial.supplier_id, serial.customer_id, serial.status, serial.color,
                    serial.purchase_date, serial.installation_date, serial.location,
                    serial.notes, serial.created_at, serial.updated_at
                ))

                serial_id = cursor.lastrowid
                log_serial_action(cursor, serial_id, "Εισαγωγή",
                                  to_status=serial.status or "Available")
                conn.commit()
                return True, "Ο σειριακός προστέθηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def update_serial(self, serial: Serial) -> Tuple[bool, str]:
        """Update existing serial"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                # Check for duplicate serial number (excluding current)
                cursor.execute(
                    "SELECT id FROM serials WHERE serial_number = ? AND id != ?",
                    (serial.serial_number, serial.id)
                )
                if cursor.fetchone():
                    return False, "Ο σειριακός αριθμός υπάρχει ήδη"

                serial.updated_at = datetime.now().isoformat()

                cursor.execute('''
                    UPDATE serials SET
                        serial_number = ?, manufacturer = ?, supplier_id = ?, customer_id = ?,
                        status = ?, color = ?, purchase_date = ?,
                        installation_date = ?, location = ?, notes = ?, updated_at = ?
                    WHERE id = ?
                ''', (
                    serial.serial_number, serial.manufacturer, serial.supplier_id,
                    serial.customer_id, serial.status, serial.color, serial.purchase_date,
                    serial.installation_date, serial.location, serial.notes,
                    serial.updated_at, serial.id
                ))

                conn.commit()
                return True, "Ο σειριακός ενημερώθηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def delete_serial(self, serial_id: int) -> Tuple[bool, str]:
        """Delete serial"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM serials WHERE id = ?", (serial_id,))
                conn.commit()
                return True, "Ο σειριακός διαγράφηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def assign_serials_to_customer(self, serial_ids: List[int], customer_id: int,
                                   customer_name: str, installation_date: str,
                                   location: str, notes: str) -> Tuple[bool, str]:
        """Assign multiple serials to a customer"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                for serial_id in serial_ids:
                    # Get old status
                    cursor.execute("SELECT status FROM serials WHERE id = ?", (serial_id,))
                    row = cursor.fetchone()
                    old_status = row[0] if row else "Unknown"

                    # Update serial
                    cursor.execute('''
                        UPDATE serials
                        SET status = 'Assigned',
                            customer_id = ?,
                            installation_date = ?,
                            location = ?,
                            notes = ?,
                            updated_at = ?
                        WHERE id = ?
                    ''', (customer_id, installation_date, location, notes,
                          datetime.now().isoformat(), serial_id))

                    log_serial_action(cursor, serial_id, "Ανάθεση",
                                      from_status=old_status, to_status="Assigned",
                                      to_customer_id=customer_id,
                                      location=location, notes=notes)

                conn.commit()
                return True, f"{len(serial_ids)} σειριακοί αντιστοιχίστηκαν επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def mark_serials_faulty(self, serial_ids: List[int], notes: str) -> Tuple[bool, str]:
        """Mark multiple serials as faulty"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                for serial_id in serial_ids:
                    # Get old status
                    cursor.execute("SELECT status FROM serials WHERE id = ?", (serial_id,))
                    row = cursor.fetchone()
                    old_status = row[0] if row else "Unknown"

                    # Update serial
                    cursor.execute('''
                        UPDATE serials
                        SET status = 'Faulty',
                            notes = ?,
                            updated_at = ?
                        WHERE id = ?
                    ''', (notes, datetime.now().isoformat(), serial_id))

                    log_serial_action(cursor, serial_id, "Σήμανση Χαλασμένου",
                                      from_status=old_status, to_status="Faulty",
                                      notes=notes)

                conn.commit()
                return True, f"{len(serial_ids)} σειριακοί σημειώθηκαν ως χαλασμένοι"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def return_serials_to_warehouse(self, serial_ids: List[int],
                                    return_reason: str) -> Tuple[bool, str]:
        """Return multiple serials to warehouse"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                for serial_id in serial_ids:
                    cursor.execute("SELECT status, customer_id FROM serials WHERE id = ?", (serial_id,))
                    row = cursor.fetchone()
                    old_status = row[0] if row else "Unknown"
                    old_customer_id = row[1] if row else None

                    cursor.execute('''
                        UPDATE serials
                        SET status = 'Available',
                            customer_id = NULL,
                            installation_date = NULL,
                            location = '',
                            notes = ?,
                            updated_at = ?
                        WHERE id = ?
                    ''', (return_reason, datetime.now().isoformat(), serial_id))

                    log_serial_action(cursor, serial_id, "Επιστροφή",
                                      from_status=old_status, to_status="Available",
                                      from_customer_id=old_customer_id,
                                      notes=return_reason)

                conn.commit()
                return True, f"{len(serial_ids)} σειριακοί επέστρεψαν στην αποθήκη"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def export_serials_to_csv(self, serials: List[Serial], filepath: str) -> Tuple[bool, str]:
        """Export serials to CSV"""
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Serial Number', 'Manufacturer', 'Status', 'Color',
                    'Customer ID', 'Installation Date', 'Location', 'Notes'
                ])

                for serial in serials:
                    writer.writerow([
                        serial.serial_number,
                        serial.manufacturer,
                        serial.status,
                        serial.color,
                        serial.customer_id or '',
                        serial.installation_date or '',
                        serial.location or '',
                        serial.notes or ''
                    ])

            return True, f"Εξαγωγή ολοκληρώθηκε: {len(serials)} serials"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def import_serials_from_csv(self, filepath: str, default_product_id: Optional[int] = None) -> Tuple[
        bool, str, int, int]:
        """
        Import serials from CSV
        Returns: (success, message, imported_count, skipped_count)
        """
        try:
            imported = 0
            skipped = 0
            errors = []

            with open(filepath, 'r', encoding='utf-8-sig') as csvfile:
                reader = csv.DictReader(csvfile)

                # Expected fieldnames
                required_fields = ['Serial Number', 'Manufacturer']

                # Check if required fields exist
                if not all(field in reader.fieldnames for field in required_fields):
                    return False, f"Το CSV πρέπει να έχει τουλάχιστον: {', '.join(required_fields)}", 0, 0

                conn = get_conn(self.db_path)
                cursor = conn.cursor()

                for row_num, row in enumerate(reader, start=2):  # Start from 2 (header is 1)
                    try:
                        # Extract and clean data
                        serial_number = row.get('Serial Number', '').strip()
                        manufacturer = row.get('Manufacturer', '').strip()

                        if not serial_number or not manufacturer:
                            skipped += 1
                            errors.append(f"Γραμμή {row_num}: Απαιτούνται Serial Number και Manufacturer")
                            continue

                        # Check if serial already exists
                        cursor.execute('SELECT id FROM serials WHERE serial_number = ?', (serial_number,))
                        if cursor.fetchone():
                            skipped += 1
                            errors.append(f"Γραμμή {row_num}: Serial {serial_number} υπάρχει ήδη")
                            continue

                        status = row.get('Status', 'Available').strip()
                        color = row.get('Color', 'White').strip()
                        location = row.get('Location', '').strip() or None
                        notes = row.get('Notes', '').strip() or None
                        installation_date = row.get('Installation Date', '').strip() or None

                        # Parse customer_id if exists
                        customer_id = None
                        customer_id_str = row.get('Customer ID', '').strip()
                        if customer_id_str:
                            try:
                                customer_id = int(customer_id_str)
                            except:
                                pass

                        # Use default product_id if not provided in CSV
                        product_id = default_product_id
                        if not product_id:
                            # Try to find product by manufacturer (brand)
                            cursor.execute('SELECT id FROM products WHERE brand = ? LIMIT 1', (manufacturer,))
                            result = cursor.fetchone()
                            if result:
                                product_id = result[0]
                            else:
                                skipped += 1
                                errors.append(f"Γραμμή {row_num}: Δεν βρέθηκε προϊόν για manufacturer {manufacturer}")
                                continue

                        now = datetime.now().isoformat()

                        # Insert new serial
                        cursor.execute('''
                            INSERT INTO serials 
                            (serial_number, product_id, manufacturer, status, color,
                             customer_id, installation_date, location, notes, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (serial_number, product_id, manufacturer, status, color,
                              customer_id, installation_date, location, notes, now, now))

                        imported += 1

                    except Exception as e:
                        skipped += 1
                        errors.append(f"Γραμμή {row_num}: {str(e)}")

                conn.commit()
                conn.close()

            message = f"Εισήχθησαν {imported} serials"
            if skipped > 0:
                message += f", παραλείφθηκαν {skipped}"
            if errors:
                message += f"\n\nΣφάλματα:\n" + "\n".join(errors[:5])  # Show first 5 errors
                if len(errors) > 5:
                    message += f"\n... και {len(errors) - 5} ακόμα"

            return True, message, imported, skipped

        except Exception as e:
            return False, f"Σφάλμα εισαγωγής: {str(e)}", 0, 0

    def get_serial_by_number(self, serial_number: str) -> Optional["Serial"]:
        """Get a single serial by its serial number"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM serials WHERE serial_number = ?", (serial_number,))
            row = cursor.fetchone()
            return Serial(**dict(row)) if row else None

    def bulk_import_serials(self, product_id: int, manufacturer: str,
                            serial_numbers: List[str], supplier_id: Optional[int],
                            color: str) -> Tuple[bool, str, int]:
        """Bulk import serials"""
        try:
            imported = 0
            duplicates = []

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                for serial_num in serial_numbers:
                    serial_num = serial_num.strip()
                    if not serial_num:
                        continue

                    # Check for duplicate
                    cursor.execute("SELECT id FROM serials WHERE serial_number = ?",
                                   (serial_num,))
                    if cursor.fetchone():
                        duplicates.append(serial_num)
                        continue

                    # Insert serial
                    now = datetime.now().isoformat()
                    cursor.execute('''
                        INSERT INTO serials (
                            serial_number, product_id, manufacturer, supplier_id,
                            status, color, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, 'Available', ?, ?, ?)
                    ''', (serial_num, product_id, manufacturer, supplier_id, color, now, now))

                    serial_id = cursor.lastrowid
                    imported += 1

                    # Log history

                conn.commit()

            message = f"Εισήχθησαν {imported} σειριακοί"
            if duplicates:
                message += f"\n\nΔιπλότυπα που παραλείφθηκαν ({len(duplicates)}): {', '.join(duplicates[:5])}"
                if len(duplicates) > 5:
                    message += f" και {len(duplicates) - 5} ακόμα..."

            return True, message, imported

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}", 0


# ============================================================================
# ASSIGN TO CUSTOMER DIALOG
# ============================================================================

class AssignCustomerDialog(ctk.CTkToplevel):
    """Dialog for assigning serials to customer"""

    def __init__(self, parent, db_manager: SerialDatabaseManager,
                 serial_ids: List[int], on_assign_callback=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.serial_ids = serial_ids
        self.on_assign_callback = on_assign_callback

        self.title(f"Αντιστοίχιση {len(serial_ids)} Σειριακών σε Πελάτη")
        self.geometry("800x850")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()

        self._create_ui()

    def _create_ui(self):
        """Create UI"""
        # Main container
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        ctk.CTkLabel(
            container,
            text=f" Αντιστοίχιση σε Πελάτη",
            font=("Roboto", 20, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=20)

        ctk.CTkLabel(
            container,
            text=f"Επιλέξτε πελάτη για {len(self.serial_ids)} σειριακούς",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"]
        ).pack(pady=(0, 20))

        # Form
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20)

        # Customer dropdown
        ctk.CTkLabel(
            form,
            text="Πελάτης:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        customers = self.db_manager.get_customers()
        customer_names = [f"{c.name} ({c.code})" if c.code else c.name for c in customers]

        self.customer_var = ctk.StringVar(value="Επιλέξτε πελάτη...")
        self.customer_dropdown = ctk.CTkOptionMenu(
            form,
            variable=self.customer_var,
            values=customer_names if customer_names else ["Δεν υπάρχουν πελάτες"],
            fg_color=COLORS["bg_modal"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["bg_modal"],
            font=("Roboto", 13)
        )
        self.customer_dropdown.pack(fill="x", pady=(0, 15))

        # Installation Date
        ctk.CTkLabel(
            form,
            text="Ημερομηνία Εγκατάστασης:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.date_entry = ctk.CTkEntry(
            form,
            placeholder_text=datetime.now().strftime("%Y-%m-%d"),
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.date_entry.pack(fill="x", pady=(0, 15))
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # Location
        ctk.CTkLabel(
            form,
            text="Τοποθεσία:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.location_entry = ctk.CTkEntry(
            form,
            placeholder_text="π.χ. Reception, Parking Lot",
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.location_entry.pack(fill="x", pady=(0, 15))

        # Notes
        ctk.CTkLabel(
            form,
            text="Σημειώσεις Εγκατάστασης:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.notes_text = ctk.CTkTextbox(
            form,
            height=80,
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.notes_text.pack(fill="x", pady=(0, 15))

        # Buttons
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Ακύρωση",
            width=120,
            height=40,
            fg_color=COLORS["bg_modal"],
            hover_color=COLORS["border"],
            command=self.destroy
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            btn_frame,
            text=" Αντιστοίχιση",
            width=150,
            height=40,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._assign
        ).pack(side="right", padx=5)

    def _assign(self):
        """Assign serials to customer"""
        # Validate
        if self.customer_var.get() == "Επιλέξτε πελάτη..." or not self.customer_var.get():
            messagebox.showerror("Σφάλμα", "Επιλέξτε πελάτη", parent=self)
            return

        # Get customer ID
        customers = self.db_manager.get_customers()
        customer_name = self.customer_var.get().split(" (")[0]
        customer = next((c for c in customers if c.name == customer_name), None)

        if not customer:
            messagebox.showerror("Σφάλμα", "Δεν βρέθηκε ο πελάτης", parent=self)
            return

        # Get data
        installation_date = self.date_entry.get().strip()
        location = self.location_entry.get().strip()
        notes = self.notes_text.get("1.0", "end-1c").strip()

        # Assign serials
        success, message = self.db_manager.assign_serials_to_customer(
            self.serial_ids, customer.id, customer.name,
            installation_date, location, notes
        )

        if success:
            messagebox.showinfo("Επιτυχία", message, parent=self)
            if self.on_assign_callback:
                self.on_assign_callback()
            self.destroy()
        else:
            messagebox.showerror("Σφάλμα", message, parent=self)


# ============================================================================
# MARK FAULTY DIALOG
# ============================================================================

class MarkFaultyDialog(ctk.CTkToplevel):
    """Dialog for marking serials as faulty"""

    def __init__(self, parent, db_manager: SerialDatabaseManager,
                 serial_ids: List[int], on_mark_callback=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.serial_ids = serial_ids
        self.on_mark_callback = on_mark_callback

        self.title(f"Σήμανση {len(serial_ids)} Σειριακών ως Χαλασμένων")
        self.geometry("700x750")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()

        self._create_ui()

    def _create_ui(self):
        """Create UI"""
        # Main container
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        ctk.CTkLabel(
            container,
            text=f"{ICONS['cross']}  Σήμανση ως Χαλασμένο",
            font=("Roboto", 20, "bold"),
            text_color=COLORS["error"]
        ).pack(pady=20)

        ctk.CTkLabel(
            container,
            text=f"Σήμανση {len(self.serial_ids)} σειριακών ως χαλασμένων",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"]
        ).pack(pady=(0, 20))

        # Form
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20)

        # Notes
        ctk.CTkLabel(
            form,
            text="Περιγραφή Προβλήματος:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.notes_text = ctk.CTkTextbox(
            form,
            height=120,
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.notes_text.pack(fill="x", pady=(0, 15))

        # Buttons
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Ακύρωση",
            width=120,
            height=40,
            fg_color=COLORS["bg_modal"],
            hover_color=COLORS["border"],
            command=self.destroy
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            btn_frame,
            text=" Σήμανση",
            width=150,
            height=40,
            fg_color=COLORS["error"],
            hover_color="#b71c1c",
            command=self._mark_faulty
        ).pack(side="right", padx=5)

    def _mark_faulty(self):
        """Mark serials as faulty"""
        notes = self.notes_text.get("1.0", "end-1c").strip()

        if not notes:
            messagebox.showerror("Σφάλμα", "Εισάγετε περιγραφή του προβλήματος", parent=self)
            return

        # Mark serials
        success, message = self.db_manager.mark_serials_faulty(self.serial_ids, notes)

        if success:
            messagebox.showinfo("Επιτυχία", message, parent=self)
            if self.on_mark_callback:
                self.on_mark_callback()
            self.destroy()
        else:
            messagebox.showerror("Σφάλμα", message, parent=self)


# ============================================================================
# RETURN TO WAREHOUSE DIALOG
# ============================================================================

class ReturnToWarehouseDialog(ctk.CTkToplevel):
    """Dialog for returning serials to warehouse"""

    def __init__(self, parent, db_manager: SerialDatabaseManager,
                 serial_ids: List[int], on_return_callback=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.serial_ids = serial_ids
        self.on_return_callback = on_return_callback

        self.title(f"Επιστροφή {len(serial_ids)} Σειριακών στην Αποθήκη")
        self.geometry("700x750")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()

        self._create_ui()

    def _create_ui(self):
        """Create UI"""
        # Main container
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        ctk.CTkLabel(
            container,
            text=" Επιστροφή στην Αποθήκη",
            font=("Roboto", 20, "bold"),
            text_color=COLORS["success"]
        ).pack(pady=20)

        ctk.CTkLabel(
            container,
            text=f"Επιστροφή {len(self.serial_ids)} σειριακών στην αποθήκη",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"]
        ).pack(pady=(0, 20))

        # Form
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20)

        # Return reason
        ctk.CTkLabel(
            form,
            text="Λόγος Επιστροφής:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.reason_text = ctk.CTkTextbox(
            form,
            height=120,
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.reason_text.pack(fill="x", pady=(0, 15))

        # Buttons
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Ακύρωση",
            width=120,
            height=40,
            fg_color=COLORS["bg_modal"],
            hover_color=COLORS["border"],
            command=self.destroy
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            btn_frame,
            text=" Επιστροφή",
            width=150,
            height=40,
            fg_color=COLORS["success"],
            hover_color="#1b5e20",
            command=self._return
        ).pack(side="right", padx=5)

    def _return(self):
        """Return serials to warehouse"""
        reason = self.reason_text.get("1.0", "end-1c").strip()

        if not reason:
            messagebox.showerror("Σφάλμα", "Εισάγετε λόγο επιστροφής", parent=self)
            return

        # Return serials
        success, message = self.db_manager.return_serials_to_warehouse(
            self.serial_ids, reason
        )

        if success:
            messagebox.showinfo("Επιτυχία", message, parent=self)
            if self.on_return_callback:
                self.on_return_callback()
            self.destroy()
        else:
            messagebox.showerror("Σφάλμα", message, parent=self)


# ============================================================================
# VIEW HISTORY DIALOG
# ============================================================================

class SerialDialog(ctk.CTkToplevel):
    """Dialog for adding/editing a serial"""

    def __init__(self, parent, db_manager: SerialDatabaseManager,
                 product_id: int, product_brand: str,
                 serial: Optional[Serial] = None, on_save_callback=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.product_id = product_id
        self.product_brand = product_brand  # Brand = Manufacturer
        self.serial = serial
        self.on_save_callback = on_save_callback

        self.is_edit = serial is not None

        self.title("Επεξεργασία Σειριακού" if self.is_edit else "Νέος Σειριακός")
        self.geometry("750x850")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()

        self._create_ui()

    def _create_ui(self):
        """Create UI"""
        # Main container
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        title_text = "️ Επεξεργασία Σειριακού" if self.is_edit else " Νέος Σειριακός"
        ctk.CTkLabel(
            container,
            text=title_text,
            font=("Roboto", 20, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=20)

        # Form
        form = ctk.CTkScrollableFrame(container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20)

        # Serial Number
        ctk.CTkLabel(
            form,
            text="Σειριακός Αριθμός: *",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.serial_entry = ctk.CTkEntry(
            form,
            placeholder_text="Εισάγετε σειριακό αριθμό",
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.serial_entry.pack(fill="x", pady=(0, 15))

        # Manufacturer (Read-only, inherited from product)
        ctk.CTkLabel(
            form,
            text="Κατασκευαστής:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        manufacturer_frame = ctk.CTkFrame(form, fg_color=COLORS["bg_modal"], height=40)
        manufacturer_frame.pack(fill="x", pady=(0, 15))
        manufacturer_frame.pack_propagate(False)

        ctk.CTkLabel(
            manufacturer_frame,
            text=f" {self.product_brand} (αυτόματο από το προϊόν)",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"],
            anchor="w"
        ).pack(side="left", padx=10)

        # Supplier dropdown
        ctk.CTkLabel(
            form,
            text="Προμηθευτής:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        suppliers = self.db_manager.get_suppliers()
        supplier_names = ["Κανένας"] + [s.name for s in suppliers]

        self.supplier_var = ctk.StringVar(value="Κανένας")
        self.supplier_dropdown = ctk.CTkOptionMenu(
            form,
            variable=self.supplier_var,
            values=supplier_names,
            fg_color=COLORS["bg_modal"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["bg_modal"],
            font=("Roboto", 13)
        )
        self.supplier_dropdown.pack(fill="x", pady=(0, 15))

        # Color dropdown
        ctk.CTkLabel(
            form,
            text="Χρώμα: *",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.color_var = ctk.StringVar(value="White")
        self.color_dropdown = ctk.CTkOptionMenu(
            form,
            variable=self.color_var,
            values=["White", "Black", "Universal"],
            fg_color=COLORS["bg_modal"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["bg_modal"],
            font=("Roboto", 13)
        )
        self.color_dropdown.pack(fill="x", pady=(0, 15))

        # Status (only in edit mode)
        if self.is_edit:
            ctk.CTkLabel(
                form,
                text="Κατάσταση:",
                font=("Roboto", 13),
                text_color=COLORS["text_primary"],
                anchor="w"
            ).pack(fill="x", pady=(0, 5))

            self.status_var = ctk.StringVar(value="Available")
            self.status_dropdown = ctk.CTkOptionMenu(
                form,
                variable=self.status_var,
                values=["Available", "Faulty"],
                fg_color=COLORS["bg_modal"],
                button_color=COLORS["accent"],
                button_hover_color=COLORS["accent_hover"],
                dropdown_fg_color=COLORS["bg_modal"],
                font=("Roboto", 13)
            )
            self.status_dropdown.pack(fill="x", pady=(0, 15))

        # Purchase Date
        ctk.CTkLabel(
            form,
            text="Ημερομηνία Αγοράς:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.purchase_date_entry = ctk.CTkEntry(
            form,
            placeholder_text="YYYY-MM-DD (προαιρετικό)",
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.purchase_date_entry.pack(fill="x", pady=(0, 15))

        # Location
        ctk.CTkLabel(
            form,
            text="Τοποθεσία:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.location_entry = ctk.CTkEntry(
            form,
            placeholder_text="Προαιρετικό",
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.location_entry.pack(fill="x", pady=(0, 15))

        # Notes
        ctk.CTkLabel(
            form,
            text="Σημειώσεις:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.notes_text = ctk.CTkTextbox(
            form,
            height=80,
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.notes_text.pack(fill="x", pady=(0, 15))

        # Load existing data
        if self.is_edit:
            self._load_serial_data()

        # Attachments (edit mode only — serial must exist to have an id)
        if self.is_edit:
            ctk.CTkFrame(form, fg_color=COLORS["border"], height=1).pack(fill="x", pady=(5, 8))
            from ui.desktop.attachments_panel import AttachmentsPanel
            AttachmentsPanel(
                form,
                entity_type="serial",
                entity_id=self.serial.id,
                db_path=self.db_manager.db_path,
            ).pack(fill="x", pady=(0, 10))

        # Buttons
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Ακύρωση",
            width=120,
            height=40,
            fg_color=COLORS["bg_modal"],
            hover_color=COLORS["border"],
            command=self.destroy
        ).pack(side="left", padx=5)

        save_text = " Ενημέρωση" if self.is_edit else " Προσθήκη"
        ctk.CTkButton(
            btn_frame,
            text=save_text,
            width=150,
            height=40,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._save
        ).pack(side="right", padx=5)

    def _load_serial_data(self):
        """Load serial data for editing"""
        self.serial_entry.insert(0, self.serial.serial_number)

        # Set supplier
        suppliers = self.db_manager.get_suppliers()
        if self.serial.supplier_id:
            supplier = next((s for s in suppliers if s.id == self.serial.supplier_id), None)
            if supplier:
                self.supplier_var.set(supplier.name)

        # Set color
        self.color_var.set(self.serial.color)

        # Set status
        if hasattr(self, 'status_var'):
            self.status_var.set(self.serial.status)

        # Set dates and location
        if self.serial.purchase_date:
            self.purchase_date_entry.insert(0, self.serial.purchase_date)
        if self.serial.location:
            self.location_entry.insert(0, self.serial.location)
        if self.serial.notes:
            self.notes_text.insert("1.0", self.serial.notes)

    def _save(self):
        """Save serial"""
        # Validate
        serial_number = self.serial_entry.get().strip()
        if not serial_number:
            messagebox.showerror("Σφάλμα", "Εισάγετε σειριακό αριθμό", parent=self)
            return

        # Get supplier ID
        supplier_id = None
        if self.supplier_var.get() != "Κανένας":
            suppliers = self.db_manager.get_suppliers()
            supplier = next((s for s in suppliers if s.name == self.supplier_var.get()), None)
            if supplier:
                supplier_id = supplier.id

        # Create/update serial object
        if self.is_edit:
            serial = self.serial
            serial.serial_number = serial_number
            serial.manufacturer = self.product_brand  # Always use product brand
            serial.supplier_id = supplier_id
            serial.color = self.color_var.get()
            serial.status = self.status_var.get() if hasattr(self, 'status_var') else serial.status
            serial.purchase_date = self.purchase_date_entry.get().strip() or None
            serial.location = self.location_entry.get().strip()
            serial.notes = self.notes_text.get("1.0", "end-1c").strip()

            success, message = self.db_manager.update_serial(serial)
        else:
            serial = Serial(
                serial_number=serial_number,
                product_id=self.product_id,
                manufacturer=self.product_brand,  # INHERIT FROM PRODUCT
                supplier_id=supplier_id,
                color=self.color_var.get(),
                status="Available",
                purchase_date=self.purchase_date_entry.get().strip() or None,
                location=self.location_entry.get().strip(),
                notes=self.notes_text.get("1.0", "end-1c").strip()
            )

            success, message = self.db_manager.add_serial(serial)

        if success:
            messagebox.showinfo("Επιτυχία", message, parent=self)
            if self.on_save_callback:
                self.on_save_callback()
            self.destroy()
        else:
            messagebox.showerror("Σφάλμα", message, parent=self)


# ============================================================================
# BULK IMPORT DIALOG
# ============================================================================

class BulkImportDialog(ctk.CTkToplevel):
    """Dialog for bulk importing serials"""

    def __init__(self, parent, db_manager: SerialDatabaseManager,
                 product_id: int, product_brand: str, on_import_callback=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.product_id = product_id
        self.product_brand = product_brand
        self.on_import_callback = on_import_callback

        self.title("Μαζική Εισαγωγή Σειριακών")
        self.geometry("800x800")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()

        self._create_ui()

    def _create_ui(self):
        """Create UI"""
        # Main container
        container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        ctk.CTkLabel(
            container,
            text=f"{ICONS['package']}  Μαζική Εισαγωγή Σειριακών",
            font=("Roboto", 20, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=20)

        # Instructions
        instructions = ctk.CTkFrame(container, fg_color=COLORS["bg_modal"])
        instructions.pack(fill="x", padx=20, pady=(0, 15))

        ctk.CTkLabel(
            instructions,
            text="Εισάγετε σειριακούς αριθμούς (έναν ανά γραμμή):",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"],
            anchor="w"
        ).pack(anchor="w", padx=15, pady=10)

        # Form
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20)

        # Manufacturer info
        manufacturer_frame = ctk.CTkFrame(form, fg_color=COLORS["bg_modal"], height=40)
        manufacturer_frame.pack(fill="x", pady=(0, 10))
        manufacturer_frame.pack_propagate(False)

        ctk.CTkLabel(
            manufacturer_frame,
            text=f" Κατασκευαστής: {self.product_brand} (αυτόματο)",
            font=("Roboto", 13),
            text_color=COLORS["text_secondary"],
            anchor="w"
        ).pack(side="left", padx=10)

        # Supplier
        ctk.CTkLabel(
            form,
            text="Προμηθευτής:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        suppliers = self.db_manager.get_suppliers()
        supplier_names = ["Κανένας"] + [s.name for s in suppliers]

        self.supplier_var = ctk.StringVar(value="Κανένας")
        self.supplier_dropdown = ctk.CTkOptionMenu(
            form,
            variable=self.supplier_var,
            values=supplier_names,
            fg_color=COLORS["bg_modal"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["bg_modal"],
            font=("Roboto", 13)
        )
        self.supplier_dropdown.pack(fill="x", pady=(0, 10))

        # Color
        ctk.CTkLabel(
            form,
            text="Χρώμα:",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.color_var = ctk.StringVar(value="White")
        self.color_dropdown = ctk.CTkOptionMenu(
            form,
            variable=self.color_var,
            values=["White", "Black", "Universal"],
            fg_color=COLORS["bg_modal"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["bg_modal"],
            font=("Roboto", 13)
        )
        self.color_dropdown.pack(fill="x", pady=(0, 15))

        # Serial numbers textbox
        ctk.CTkLabel(
            form,
            text="Σειριακοί Αριθμοί (1 ανά γραμμή):",
            font=("Roboto", 13),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.serials_text = ctk.CTkTextbox(
            form,
            height=200,
            fg_color=COLORS["bg_modal"],
            border_color=COLORS["border"],
            font=("Roboto", 13)
        )
        self.serials_text.pack(fill="both", expand=True, pady=(0, 15))

        # Buttons
        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Ακύρωση",
            width=120,
            height=40,
            fg_color=COLORS["bg_modal"],
            hover_color=COLORS["border"],
            command=self.destroy
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            btn_frame,
            text=" Εισαγωγή",
            width=150,
            height=40,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._import
        ).pack(side="right", padx=5)

    def _import(self):
        """Import serials"""
        # Get serial numbers
        text = self.serials_text.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showerror("Σφάλμα", "Εισάγετε σειριακούς αριθμούς", parent=self)
            return

        serial_numbers = [line.strip() for line in text.split('\n') if line.strip()]

        if not serial_numbers:
            messagebox.showerror("Σφάλμα", "Δεν βρέθηκαν έγκυροι σειριακοί αριθμοί", parent=self)
            return

        # Get supplier ID
        supplier_id = None
        if self.supplier_var.get() != "Κανένας":
            suppliers = self.db_manager.get_suppliers()
            supplier = next((s for s in suppliers if s.name == self.supplier_var.get()), None)
            if supplier:
                supplier_id = supplier.id

        # Import
        success, message, imported = self.db_manager.bulk_import_serials(
            self.product_id,
            self.product_brand,  # Pass brand as manufacturer
            serial_numbers,
            supplier_id,
            self.color_var.get()
        )

        if success or imported > 0:
            messagebox.showinfo("Επιτυχία", message, parent=self)
            if self.on_import_callback:
                self.on_import_callback()
            self.destroy()
        else:
            messagebox.showerror("Σφάλμα", message, parent=self)


# ============================================================================
# SERIAL MODAL WINDOW (MAIN)
# ============================================================================


# ============================================================================
# STATS CARD COMPONENT
# ============================================================================

class StatsCard(ctk.CTkFrame):
    """Compact stats card with top accent bar"""

    def __init__(self, parent, label: str, value: str, color: str, **kwargs):
        super().__init__(parent, **kwargs)
        self.configure(
            fg_color=COLORS["bg_modal"], corner_radius=8,
            border_width=1, border_color=COLORS["border"]
        )
        ctk.CTkFrame(self, fg_color=color, height=3, corner_radius=0).pack(fill="x")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8, pady=8)
        self.value_label = ctk.CTkLabel(
            body, text=value,
            font=("Roboto", 22, "bold"), text_color=color, anchor="center"
        )
        self.value_label.pack(fill="x")
        ctk.CTkLabel(
            body, text=label,
            font=("Roboto", 10), text_color=COLORS["text_secondary"], anchor="center"
        ).pack(fill="x")

    def update_value(self, value: str):
        self.value_label.configure(text=value)


class SerialModal(ctk.CTkToplevel):
    """Main serial management modal"""

    def __init__(self, parent, product_id: int, product_name: str, product_brand: str,
                 db_path: str = "warehouse.db", on_change_callback: Optional[Callable] = None):
        super().__init__(parent)

        self.product_id = product_id
        self.product_name = product_name
        self.product_brand = product_brand  # Brand = Manufacturer
        self.db_path = db_path
        self.on_change_callback = on_change_callback

        self.db_manager = SerialDatabaseManager(db_path)

        # Data
        self.serials: List[Serial] = []
        self.selected_serial: Optional[Serial] = None
        self.selected_serials: List[int] = []  # For bulk operations

        # Pagination
        self.current_page = 1
        self.per_page = 10

        # Filters
        self.status_filter = ctk.StringVar(value="Διαθέσιμα")
        self.search_term = ctk.StringVar()

        # Configure window
        self.title(f"Serials: {product_name}")
        self.geometry("1280x860")
        self.minsize(1280, 620)
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda e: self.destroy())

        self._create_ui()
        self._load_serials()

    def _get_product_info(self):
        """Get complete product info"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT name, brand, model, category, sale_price 
                    FROM products WHERE id = ?
                """, (self.product_id,))
                row = cursor.fetchone()
                if row:
                    return {
                        'name': row['name'],
                        'brand': row['brand'],
                        'model': row['model'] or '-',
                        'category': row['category'] or '-',
                        'sale_price': row['sale_price'] or 0
                    }
        except Exception as e:
            print(f"Error getting product info: {e}")

        return {
            'name': self.product_name,
            'brand': self.product_brand,
            'model': '-',
            'category': '-',
            'sale_price': 0
        }

    def _create_ui(self):
        product_info = self._get_product_info()

        # ── HEADER (info only — no buttons) ─────────────────────────────
        header = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"])
        header.pack(fill="x")

        hinner = ctk.CTkFrame(header, fg_color="transparent")
        hinner.pack(fill="x", padx=20, pady=12)

        icon_bg = ctk.CTkFrame(hinner, fg_color=COLORS["accent"],
                               width=46, height=46, corner_radius=10)
        icon_bg.pack(side="left", padx=(0, 12))
        icon_bg.pack_propagate(False)
        ctk.CTkLabel(icon_bg, text="📷", font=("Roboto", 20)).place(
            relx=0.5, rely=0.5, anchor="center")

        name_col = ctk.CTkFrame(hinner, fg_color="transparent")
        name_col.pack(side="left", fill="y", pady=2)
        ctk.CTkLabel(name_col, text=self.product_name,
                     font=("Roboto", 17, "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(
            name_col,
            text=(f"{product_info['brand']}  ·  {product_info['model']}"
                  f"  ·  {product_info['category']}"
                  f"  ·  €{product_info['sale_price']:.2f}"),
            font=("Roboto", 11), text_color=COLORS["text_secondary"], anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkLabel(
            hinner,
            text="Esc  για κλείσιμο",
            font=("Roboto", 9), text_color=COLORS["border"],
        ).pack(side="right")

        ctk.CTkFrame(self, fg_color=COLORS["border"], height=1).pack(fill="x")

        # ── STATS ROW ────────────────────────────────────────────────────
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=20, pady=(10, 0))
        stats_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="stats")

        self.total_card     = StatsCard(stats_frame, label="Σύνολο",    value="0",  color=COLORS["text_primary"])
        self.available_card = StatsCard(stats_frame, label="Διαθέσιμα", value="0",  color=COLORS["success"])
        self.assigned_card  = StatsCard(stats_frame, label="Σε Πελάτη", value="0",  color=COLORS["accent_blue"])
        self.faulty_card    = StatsCard(stats_frame, label="Χρησιμοπ.", value="0",  color=COLORS["error"])
        self.value_card     = StatsCard(stats_frame, label="Αξία",      value="€0", color=COLORS["warning"])
        for col, card in enumerate([self.total_card, self.available_card,
                                    self.assigned_card, self.faulty_card, self.value_card]):
            px = (0, 4) if col == 0 else (2, 4) if col < 4 else (2, 0)
            card.grid(row=0, column=col, sticky="nsew", padx=px)

        # ── SINGLE TOOLBAR ───────────────────────────────────────────────
        toolbar = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=8)
        toolbar.pack(fill="x", padx=20, pady=(8, 0))

        tb = ctk.CTkFrame(toolbar, fg_color="transparent")
        tb.pack(fill="x", padx=10, pady=8)

        # Filter pills
        pill_bg = ctk.CTkFrame(tb, fg_color=COLORS["bg_elevated"], corner_radius=6)
        pill_bg.pack(side="left")
        self.filter_buttons = {}
        active_filter = self.status_filter.get()
        for key, lbl in [("Όλα", "Όλα"), ("Διαθέσιμα", "Διαθέσιμα"), ("Χρησιμοποιημένα", "Χρησιμοπ.")]:
            is_active = (key == active_filter)
            btn = ctk.CTkButton(
                pill_bg, text=lbl, width=88, height=30, corner_radius=5,
                font=("Roboto", 11, "bold" if is_active else "normal"),
                fg_color=COLORS["accent"] if is_active else "transparent",
                hover_color=COLORS["accent_hover"], text_color=COLORS["text_primary"],
                command=lambda k=key: self._set_filter(k),
            )
            btn.pack(side="left", padx=2, pady=2)
            self.filter_buttons[key] = btn

        # Search
        search_entry = ctk.CTkEntry(
            tb, textvariable=self.search_term,
            placeholder_text="🔍  αναζήτηση...",
            height=32, width=180,
            fg_color=COLORS["bg_elevated"], border_color=COLORS["border"],
            font=("Roboto", 11),
        )
        search_entry.pack(side="left", padx=(8, 0))
        search_entry.bind("<Return>", lambda e: self._on_search())

        # Selection counter (shown when items are checked)
        self._sel_counter = ctk.CTkLabel(
            tb, text="",
            font=("Roboto", 11, "bold"),
            text_color=COLORS["accent_blue"],
        )
        self._sel_counter.pack(side="left", padx=(10, 0))

        # Right: all actions + import/export
        right = ctk.CTkFrame(tb, fg_color="transparent")
        right.pack(side="right")

        _sep = lambda: ctk.CTkFrame(right, fg_color=COLORS["border"],
                                     width=1, height=22).pack(side="left", padx=5)

        for txt, fg, hv, cmd, w in [
            ("+ Νέος",   COLORS["accent"],      COLORS["accent_hover"],      self._add_serial,    78),
            ("✏ Επεξ.",  COLORS["accent_blue"], COLORS["accent_blue_hover"], self._edit_serial,   70),
            ("✕ Δια.",   COLORS["error"],        COLORS["error_hover"],       self._delete_serial, 70),
        ]:
            ctk.CTkButton(right, text=txt, width=w, height=30,
                          fg_color=fg, hover_color=hv,
                          font=("Roboto", 11), command=cmd).pack(side="left", padx=1)
        _sep()
        for txt, fg, hv, cmd, w in [
            ("→ Ανάθεση",  COLORS["success"],    COLORS["success_hover"], self._bulk_assign,       84),
            ("⚠ Χαλ.",     COLORS["error"],       COLORS["error_hover"],   self._bulk_mark_faulty,  68),
            ("↺ Επιστ.",   COLORS["bg_elevated"], COLORS["border_light"],  self._bulk_return,       74),
        ]:
            ctk.CTkButton(right, text=txt, width=w, height=30,
                          fg_color=fg, hover_color=hv,
                          font=("Roboto", 11), command=cmd).pack(side="left", padx=1)
        _sep()
        for txt, cmd, w in [
            ("↓ Bulk", self._bulk_import_serials, 62),
            ("↑ CSV",  self._export_csv,           54),
            ("↓ CSV",  self._import_csv,            54),
        ]:
            ctk.CTkButton(right, text=txt, width=w, height=30,
                          fg_color=COLORS["bg_elevated"], hover_color=COLORS["border_light"],
                          font=("Roboto", 10), command=cmd).pack(side="left", padx=1)
        if QR_SCANNER_AVAILABLE:
            _sep()
            ctk.CTkButton(
                right, text="📷 Scan", width=70, height=30,
                fg_color=COLORS["success"], hover_color=COLORS["success_hover"],
                font=("Roboto", 11), command=self._open_qr_scanner,
            ).pack(side="left", padx=1)

        # ── TABLE ─────────────────────────────────────────────────────────
        table_wrap = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=8)
        table_wrap.pack(fill="both", expand=True, padx=20, pady=(8, 0))

        col_header = ctk.CTkFrame(table_wrap, fg_color=COLORS["bg_elevated"],
                                   height=34, corner_radius=0)
        col_header.pack(fill="x")
        col_header.pack_propagate(False)

        self.select_all_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            col_header, text="", variable=self.select_all_var, width=28,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=self._toggle_select_all,
        ).place(relx=0.015, rely=0.5, anchor="w")

        for text, relx, relwidth in [
            ("ΣΕΙΡΙΑΚΟΣ ΑΡΙΘΜΟΣ", 0.07, 0.29),
            ("ΚΑΤΑΣΚΕΥΑΣΤΗΣ",     0.37, 0.15),
            ("ΠΡΟΜΗΘΕΥΤΗΣ",       0.53, 0.14),
            ("ΚΑΤΑΣΤΑΣΗ",         0.68, 0.12),
            ("ΧΡΩΜΑ",             0.81, 0.08),
            ("ΕΝΕΡΓΕΙΕΣ",         0.90, 0.10),
        ]:
            ctk.CTkLabel(
                col_header, text=text,
                font=("Roboto", 9, "bold"),
                text_color=COLORS["text_secondary"], anchor="w",
            ).place(relx=relx, rely=0.5, anchor="w", relwidth=relwidth)

        self.serials_scroll = ctk.CTkScrollableFrame(table_wrap, fg_color="transparent")
        self.serials_scroll.pack(fill="both", expand=True, padx=4, pady=4)

        # ── FOOTER ────────────────────────────────────────────────────────
        footer = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], height=44)
        footer.pack(fill="x", padx=20, pady=(4, 10))
        footer.pack_propagate(False)

        foot_inner = ctk.CTkFrame(footer, fg_color="transparent")
        foot_inner.pack(expand=True)

        ctk.CTkButton(
            foot_inner, text="◀ Προηγ.", width=96, height=30,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=("Roboto", 11), command=self._prev_page,
        ).pack(side="left", padx=10)

        self.page_label = ctk.CTkLabel(
            foot_inner, text="0-0 of 0",
            font=("Roboto", 12), text_color=COLORS["text_secondary"],
        )
        self.page_label.pack(side="left", padx=20)

        ctk.CTkButton(
            foot_inner, text="Επόμ. ►", width=96, height=30,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=("Roboto", 11), command=self._next_page,
        ).pack(side="left", padx=10)

    _FILTER_MAP = {"Όλα": "", "Διαθέσιμα": "Available", "Χρησιμοποιημένα": "Faulty"}

    def _load_serials(self):
        """Load serials from database"""
        db_filter = self._FILTER_MAP.get(self.status_filter.get(), "")
        self.serials = self.db_manager.get_product_serials(
            self.product_id,
            db_filter,
            self.search_term.get()
        )

        self.current_page = 1
        self.selected_serials = []
        self.select_all_var.set(False)
        self._update_selection_counter()

        self._display_serials()
        self._update_stats()

    def _display_serials(self):
        """Display current page of serials"""
        # Clear existing
        for widget in self.serials_scroll.winfo_children():
            widget.destroy()

        # Calculate pagination
        start_idx = (self.current_page - 1) * self.per_page
        end_idx = start_idx + self.per_page
        page_serials = self.serials[start_idx:end_idx]

        if not page_serials:
            ctk.CTkLabel(
                self.serials_scroll,
                text="Δεν βρέθηκαν σειριακοί αριθμοί",
                font=("Roboto", 14),
                text_color=COLORS["text_secondary"]
            ).pack(pady=50)
            return

        for idx, serial in enumerate(page_serials):
            self._create_serial_row(serial, idx)

    def _create_serial_row(self, serial: Serial, idx: int = 0):
        """Create a serial row"""
        row_bg = COLORS["bg_modal"] if idx % 2 == 0 else COLORS["bg_elevated"]
        row_frame = ctk.CTkFrame(
            self.serials_scroll,
            fg_color=row_bg,
            height=46,
        )
        row_frame.pack(fill="x", pady=1)
        row_frame.pack_propagate(False)

        # Left status color strip
        strip_color = {
            "Available": COLORS["success"],
            "Assigned":  COLORS["accent_blue"],
            "Faulty":    COLORS["error"],
        }.get(serial.status, COLORS["border"])
        ctk.CTkFrame(row_frame, fg_color=strip_color, width=4,
                     corner_radius=0).place(x=0, y=0, relheight=1.0)

        row_frame.bind("<Button-1>", lambda e: self._select_serial(serial))
        row_frame.bind("<Double-Button-1>", lambda e: self._edit_serial_direct(serial))
        row_frame.configure(cursor="hand2")

        # Checkbox
        is_checked = serial.id in self.selected_serials
        check_var = ctk.BooleanVar(value=is_checked)

        checkbox = ctk.CTkCheckBox(
            row_frame,
            text="",
            variable=check_var,
            width=30,
            command=lambda: self._toggle_serial_selection(serial.id, check_var.get()),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"]
        )
        checkbox.place(relx=0.02, rely=0.5, anchor="w")

        # Serial Number
        serial_label = ctk.CTkLabel(
            row_frame,
            text=serial.serial_number,
            font=("Roboto", 12, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w"
        )
        serial_label.place(relx=0.08, rely=0.5, anchor="w", relwidth=0.28)
        serial_label.bind("<Button-1>", lambda e, s=serial: self._select_serial(s))

        # Manufacturer
        manuf_label = ctk.CTkLabel(
            row_frame,
            text=serial.manufacturer or "-",
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"],
            anchor="w"
        )
        manuf_label.place(relx=0.38, rely=0.5, anchor="w", relwidth=0.16)
        manuf_label.bind("<Button-1>", lambda e, s=serial: self._select_serial(s))

        # Supplier (get name from DB)
        supplier_text = "-"
        if serial.supplier_id:
            suppliers = self.db_manager.get_suppliers()
            supplier = next((s for s in suppliers if s.id == serial.supplier_id), None)
            if supplier:
                supplier_text = supplier.name

        supplier_label = ctk.CTkLabel(
            row_frame,
            text=supplier_text,
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"],
            anchor="w"
        )
        supplier_label.place(relx=0.56, rely=0.5, anchor="w", relwidth=0.12)
        supplier_label.bind("<Button-1>", lambda e, s=serial: self._select_serial(s))

        # Status badge
        status_colors = {
            "Available": COLORS["success"],
            "Assigned": COLORS["accent"],
            "Faulty": COLORS["error"]
        }
        status_display = {"Available": "Διαθέσιμο", "Faulty": "Χρησιμοπ.", "Assigned": "Σε Πελάτη"}
        status_label = ctk.CTkLabel(
            row_frame,
            text=status_display.get(serial.status, serial.status),
            font=("Roboto", 10, "bold"),
            text_color="white",
            fg_color=status_colors.get(serial.status, COLORS["text_secondary"]),
            corner_radius=4,
            width=80,
            height=25
        )
        status_label.place(relx=0.70, rely=0.5, anchor="w")
        status_label.bind("<Button-1>", lambda e, s=serial: self._select_serial(s))

        # Color badge with appropriate text color
        color_value = serial.color

        # Determine bg and text colors based on color value
        if color_value == "Black":
            bg_color = "#333333"
            text_color = "#ffffff"
        elif color_value == "White":
            bg_color = "#f5f5f5"
            text_color = "#1a1a1a"
        else:
            # For Universal, Gray, Silver, etc.
            bg_color = "#e0e0e0"
            text_color = "#1a1a1a"

        color_label = ctk.CTkLabel(
            row_frame,
            text=color_value,
            font=("Roboto", 10, "bold"),
            text_color=text_color,
            fg_color=bg_color,
            corner_radius=4,
            width=60,
            height=24
        )
        color_label.place(relx=0.82, rely=0.5, anchor="w")
        color_label.bind("<Button-1>", lambda e, s=serial: self._select_serial(s))

        # Actions — per-row Edit / Delete / Assign / History buttons
        actions_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
        actions_frame.place(relx=0.88, rely=0.5, anchor="w")

        ctk.CTkButton(
            actions_frame,
            text="✏",
            width=28, height=28,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            corner_radius=4,
            font=("Roboto", 13),
            command=lambda s=serial: self._edit_serial_direct(s),
        ).grid(row=0, column=0, padx=1)

        ctk.CTkButton(
            actions_frame,
            text="🗑",
            width=28, height=28,
            fg_color=COLORS["error"],
            hover_color="#b71c1c",
            corner_radius=4,
            font=("Roboto", 13),
            command=lambda s=serial: self._delete_serial_direct(s),
        ).grid(row=0, column=1, padx=1)

        ctk.CTkButton(
            actions_frame,
            text="→",
            width=28, height=28,
            fg_color=COLORS["success"],
            hover_color="#1b5e20",
            corner_radius=4,
            font=("Roboto", 13),
            command=lambda s=serial: self._assign_serial_direct(s),
        ).grid(row=0, column=2, padx=1)

        ctk.CTkButton(
            actions_frame,
            text="📋",
            width=28, height=28,
            fg_color=COLORS["bg_secondary"],
            hover_color=COLORS["border_light"],
            corner_radius=4,
            font=("Roboto", 13),
            command=lambda s=serial: self._view_serial_history(s),
        ).grid(row=0, column=3, padx=1)

    def _view_serial_history(self, serial: "Serial"):
        """Open serial history dialog for a specific serial"""
        dialog = SerialHistoryDialog(self, serial, self.db_path)
        self.wait_window(dialog)

    def _edit_serial_direct(self, serial: "Serial"):
        """Open edit dialog directly for a specific serial row"""
        self._select_serial(serial)
        dialog = SerialDialog(
            self, self.db_manager, self.product_id, self.product_brand,
            serial=serial, on_save_callback=self._on_serial_changed,
        )
        self.wait_window(dialog)

    def _delete_serial_direct(self, serial: "Serial"):
        """Delete a specific serial directly from its row button"""
        if messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            f"Διαγραφή σειριακού '{serial.serial_number}';\nΑυτή η ενέργεια δεν αναιρείται.",
            parent=self,
        ):
            success, message = self.db_manager.delete_serial(serial.id)
            if success:
                self.selected_serial = None
                self._on_serial_changed()
            else:
                messagebox.showerror("Σφάλμα", message, parent=self)

    def _assign_serial_direct(self, serial: "Serial"):
        """Quick-assign a single serial to a customer directly from its row button"""
        if serial.status != "Available":
            messagebox.showwarning(
                "Μη διαθέσιμος",
                f"Ο σειριακός '{serial.serial_number}' δεν είναι Available (status: {serial.status}).",
                parent=self,
            )
            return
        dialog = AssignCustomerDialog(
            self, self.db_manager, [serial.id],
            on_assign_callback=self._on_serial_changed,
        )
        self.wait_window(dialog)

    def _update_selection_counter(self):
        n = len(self.selected_serials)
        if n == 0:
            self._sel_counter.configure(text="")
        else:
            self._sel_counter.configure(text=f"{n} επιλεγμέν{'ος' if n == 1 else 'οι'}")

    def _toggle_serial_selection(self, serial_id: int, is_checked: bool):
        if is_checked:
            if serial_id not in self.selected_serials:
                self.selected_serials.append(serial_id)
            serial_obj = next((s for s in self.serials if s.id == serial_id), None)
            if serial_obj:
                self.selected_serial = serial_obj
        else:
            if serial_id in self.selected_serials:
                self.selected_serials.remove(serial_id)
            if self.selected_serial and self.selected_serial.id == serial_id:
                self.selected_serial = None
        self._update_selection_counter()

    def _toggle_select_all(self):
        if self.select_all_var.get():
            start_idx = (self.current_page - 1) * self.per_page
            end_idx = start_idx + self.per_page
            self.selected_serials = [s.id for s in self.serials[start_idx:end_idx]]
        else:
            self.selected_serials = []
        self._update_selection_counter()
        self._display_serials()

    def _select_serial(self, serial: Serial):
        """Select a serial (for edit/delete)"""
        self.selected_serial = serial

    def _set_filter(self, status: str):
        """Set status filter"""
        self.status_filter.set(status)

        # Update button colors
        for btn_status, btn in self.filter_buttons.items():
            if btn_status == status:
                btn.configure(fg_color=COLORS["accent"], font=("Roboto", 12, "bold"))
            else:
                btn.configure(fg_color="transparent", font=("Roboto", 12, "normal"))

        self._load_serials()

    def _on_search(self):
        """Handle search"""
        self._load_serials()

    def _prev_page(self):
        """Go to previous page"""
        if self.current_page > 1:
            self.current_page -= 1
            self._display_serials()
            self._update_stats()

    def _next_page(self):
        """Go to next page"""
        total_pages = max(1, (len(self.serials) + self.per_page - 1) // self.per_page)
        if self.current_page < total_pages:
            self.current_page += 1
            self._display_serials()
            self._update_stats()

    def _update_stats(self):
        """Update statistics labels and cards"""
        # Stats always reflect ALL serials for this product, ignoring the active filter
        all_serials = self.db_manager.get_product_serials(self.product_id, "", "")
        total_all  = len(all_serials)
        available  = sum(1 for s in all_serials if s.status == "Available")
        assigned   = sum(1 for s in all_serials if s.status == "Assigned")
        faulty     = sum(1 for s in all_serials if s.status == "Faulty")

        product_info = self._get_product_info()
        sale_price   = product_info['sale_price']
        total_value  = total_all * sale_price

        self.total_card.update_value(str(total_all))
        self.available_card.update_value(str(available))
        self.assigned_card.update_value(str(assigned))
        self.faulty_card.update_value(str(faulty))
        self.value_card.update_value(f"€{total_value:,.0f}")

        # Pagination is based on the filtered list
        filtered_total = len(self.serials)
        total_pages = max(1, (filtered_total + self.per_page - 1) // self.per_page)
        start_idx   = (self.current_page - 1) * self.per_page + 1
        end_idx     = min(start_idx + self.per_page - 1, filtered_total)

        if filtered_total > 0:
            self.page_label.configure(text=f"{start_idx}-{end_idx} of {filtered_total}")
        else:
            self.page_label.configure(text="0-0 of 0")

    def _add_serial(self):
        """Add new serial"""
        dialog = SerialDialog(
            self,
            self.db_manager,
            self.product_id,
            self.product_brand,
            serial=None,
            on_save_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _edit_serial(self):
        """Edit selected serial"""
        if not self.selected_serial:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Επιλέξτε έναν σειριακό για επεξεργασία",
                parent=self
            )
            return

        dialog = SerialDialog(
            self,
            self.db_manager,
            self.product_id,
            self.product_brand,
            serial=self.selected_serial,
            on_save_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _delete_serial(self):
        """Delete selected serial"""
        if not self.selected_serial:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Επιλέξτε έναν σειριακό για διαγραφή",
                parent=self
            )
            return

        result = messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            f"Θέλετε σίγουρα να διαγράψετε τον σειριακό '{self.selected_serial.serial_number}'?\n\n"
            "Αυτή η ενέργεια δεν μπορεί να αναιρεθεί.",
            parent=self,
            icon='warning'
        )

        if result:
            success, message = self.db_manager.delete_serial(self.selected_serial.id)

            if success:
                messagebox.showinfo("Επιτυχία", message, parent=self)
                self.selected_serial = None
                self._on_serial_changed()
            else:
                messagebox.showerror("Σφάλμα", message, parent=self)

    def _bulk_assign(self):
        """Bulk assign serials to customer"""
        if not self.selected_serials:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Επιλέξτε σειριακούς για αντιστοίχιση",
                parent=self
            )
            return

        # Filter only available serials
        available_ids = [
            s.id for s in self.serials
            if s.id in self.selected_serials and s.status == "Available"
        ]

        if not available_ids:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Δεν υπάρχουν διαθέσιμοι σειριακοί στην επιλογή",
                parent=self
            )
            return

        dialog = AssignCustomerDialog(
            self,
            self.db_manager,
            available_ids,
            on_assign_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _bulk_mark_faulty(self):
        """Bulk mark serials as faulty"""
        if not self.selected_serials:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Επιλέξτε σειριακούς για σήμανση",
                parent=self
            )
            return

        dialog = MarkFaultyDialog(
            self,
            self.db_manager,
            self.selected_serials,
            on_mark_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _bulk_return(self):
        """Bulk return serials to warehouse"""
        if not self.selected_serials:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Επιλέξτε σειριακούς για επιστροφή",
                parent=self
            )
            return

        # Filter only assigned/faulty serials
        returnable_ids = [
            s.id for s in self.serials
            if s.id in self.selected_serials and s.status in ["Assigned", "Faulty"]
        ]

        if not returnable_ids:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Δεν υπάρχουν σειριακοί προς επιστροφή (μόνο Assigned/Faulty)",
                parent=self
            )
            return

        dialog = ReturnToWarehouseDialog(
            self,
            self.db_manager,
            returnable_ids,
            on_return_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _export_csv(self):
        """Export serials to CSV"""
        if not self.serials:
            messagebox.showwarning(
                "Προειδοποίηση",
                "Δεν υπάρχουν serials για εξαγωγή",
                parent=self
            )
            return

        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Εξαγωγή CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"serials_{self.product_name}_{datetime.now().strftime('%Y%m%d')}.csv"
        )

        if filepath:
            success, message = self.db_manager.export_serials_to_csv(self.serials, filepath)

            if success:
                messagebox.showinfo("Επιτυχία", message, parent=self)
            else:
                messagebox.showerror("Σφάλμα", message, parent=self)

    def _import_csv(self):
        """Import serials from CSV"""
        filepath = filedialog.askopenfilename(
            parent=self,
            title="Εισαγωγή CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if filepath:
            # Confirm import
            result = messagebox.askyesno(
                "Επιβεβαίωση",
                f"Η εισαγωγή θα προσθέσει νέα serials για το προϊόν:\n{self.product_name}\n\n"
                "Θέλετε να συνεχίσετε;",
                parent=self
            )

            if not result:
                return

            success, message, imported, skipped = self.db_manager.import_serials_from_csv(
                filepath,
                default_product_id=self.product_id
            )

            if success:
                if imported > 0:
                    messagebox.showinfo("Επιτυχία", message, parent=self)
                    self._load_serials()  # Reload serials
                else:
                    messagebox.showwarning("Προειδοποίηση", message, parent=self)
            else:
                messagebox.showerror("Σφάλμα", message, parent=self)

    def _bulk_import_serials(self):
        """Bulk import serials from text"""
        dialog = BulkImportDialog(
            self,
            self.db_manager,
            self.product_id,
            self.product_brand,
            on_import_callback=self._on_serial_changed
        )
        self.wait_window(dialog)

    def _open_qr_scanner(self):
        """Open QR Scanner modal for adding serials to warehouse"""
        if not QR_SCANNER_AVAILABLE:
            messagebox.showwarning(
                "QR Scanner Unavailable",
                "QR Scanner is not available.\n\n"
                "Please install required packages:\n"
                "pip install opencv-python pyzbar pygame numpy",
                parent=self
            )
            return

        def on_scans_complete(scanned_items):
            """Handle scanned QR items - Add to warehouse as Available"""
            if not scanned_items:
                return

            try:
                added_count = 0
                updated_count = 0
                warnings = []

                for item in scanned_items:
                    serial_number = item.get('serial', '').strip()
                    if not serial_number:
                        continue

                    # Check if serial exists
                    existing = self.db_manager.get_serial_by_number(serial_number)

                    if existing:
                        # Update existing serial
                        existing.manufacturer = item.get('manufacturer', self.product_brand)
                        if 'color' in item:
                            existing.color = item['color']
                        if 'notes' in item:
                            existing.notes = item['notes']
                        if 'purchase_date' in item:
                            existing.purchase_date = item['purchase_date']
                        if 'production_date' in item:
                            # Store production date in notes if not a direct field
                            prod_date = item['production_date']
                            if existing.notes:
                                existing.notes += f"\nProduction Date: {prod_date}"
                            else:
                                existing.notes = f"Production Date: {prod_date}"

                        success, message = self.db_manager.update_serial(existing)
                        if success:
                            updated_count += 1
                        else:
                            warnings.append(f"Serial {serial_number}: {message}")
                    else:
                        # Create new serial
                        notes = item.get('notes', '')
                        if 'production_date' in item:
                            prod_date = item['production_date']
                            notes = f"Production Date: {prod_date}" + (f"\n{notes}" if notes else "")

                        new_serial = Serial(
                            serial_number=serial_number,
                            product_id=self.product_id,
                            manufacturer=item.get('manufacturer', self.product_brand),
                            status='Available',
                            color=item.get('color', 'White'),
                            purchase_date=item.get('purchase_date'),
                            notes=notes
                        )

                        success, message = self.db_manager.add_serial(new_serial)
                        if success:
                            added_count += 1
                        else:
                            warnings.append(f"Serial {serial_number}: {message}")

                # Show summary
                message = f"{ICONS['check']} Επεξεργασία ολοκληρώθηκε!\n\n"
                if added_count > 0:
                    message += f"• Προστέθηκαν: {added_count} νέοι σειριακοί\n"
                if updated_count > 0:
                    message += f"• Ενημερώθηκαν: {updated_count} υπάρχοντες\n"
                if warnings:
                    message += f"\n{ICONS['warning']} Προειδοποιήσεις:\n" + "\n".join(warnings)

                messagebox.showinfo("Ολοκληρώθηκε", message, parent=self)

                # Refresh list
                self._load_serials()

                # Call callback
                if self.on_change_callback:
                    self.on_change_callback()

            except Exception as e:
                messagebox.showerror(
                    "Σφάλμα",
                    f"Σφάλμα κατά την αποθήκευση:\n{str(e)}",
                    parent=self
                )

        # Open QR Scanner
        try:
            open_qr_scanner(
                parent=self,
                context="warehouse",
                db_path=self.db_path,
                on_complete_callback=on_scans_complete
            )
        except Exception as e:
            messagebox.showerror(
                "Σφάλμα",
                f"Σφάλμα ανοίγματος QR Scanner:\n{str(e)}",
                parent=self
            )

    def _on_serial_changed(self):
        """Callback when serial is added/updated/deleted"""
        self._load_serials()
        if self.on_change_callback:
            self.on_change_callback()


# ============================================================================
# SERIAL HISTORY DIALOG
# ============================================================================

class SerialHistoryDialog(ctk.CTkToplevel):
    """Timeline of all movements for a single serial number."""

    def __init__(self, parent, serial: "Serial", db_path: str):
        super().__init__(parent)
        self.serial = serial
        self.db_path = db_path

        self.title(f"Ιστορικό: {serial.serial_number}")
        self.geometry("720x600")
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()
        self.focus()

        self._create_ui()
        self._load()

    def _create_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], height=60)
        header.pack(fill="x", padx=0, pady=0)
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text=f"📋  Ιστορικό Σειριακού",
            font=("Roboto", 18, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(side="left", padx=20, pady=15)

        ctk.CTkLabel(
            header,
            text=self.serial.serial_number,
            font=("Roboto", 14),
            text_color=COLORS["accent"],
        ).pack(side="left", padx=0, pady=15)

        # Scrollable timeline
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS["bg_primary"])
        self.scroll.pack(fill="both", expand=True, padx=15, pady=15)

        # Placeholder while loading
        self._placeholder = ctk.CTkLabel(
            self.scroll, text="Φόρτωση...",
            font=("Roboto", 13), text_color=COLORS["text_secondary"]
        )
        self._placeholder.pack(pady=40)

    def _load(self):
        self._placeholder.destroy()
        rows = get_serial_history(self.db_path, self.serial.id)

        if not rows:
            ctk.CTkLabel(
                self.scroll,
                text="Δεν βρέθηκε ιστορικό για αυτόν τον σειριακό.",
                font=("Roboto", 13),
                text_color=COLORS["text_secondary"],
            ).pack(pady=40)
            return

        for row in rows:
            self._create_history_card(row)

    def _create_history_card(self, row: dict):
        card = ctk.CTkFrame(self.scroll, fg_color=COLORS["bg_secondary"], corner_radius=8)
        card.pack(fill="x", pady=4)

        # Top row: action + timestamp
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=15, pady=(12, 4))

        ctk.CTkLabel(
            top,
            text=row.get("action", ""),
            font=("Roboto", 13, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(side="left")

        ts = row.get("timestamp", "")
        try:
            dt = datetime.fromisoformat(ts)
            ts_display = dt.strftime("%d/%m/%Y %H:%M")
        except Exception:
            ts_display = ts

        ctk.CTkLabel(
            top,
            text=ts_display,
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"],
        ).pack(side="right")

        # Middle row: status transition
        mid = ctk.CTkFrame(card, fg_color="transparent")
        mid.pack(fill="x", padx=15, pady=2)

        status_color = {"Available": COLORS["success"], "Assigned": COLORS["accent"],
                        "Faulty": COLORS["error"]}

        from_s = row.get("from_status") or ""
        to_s = row.get("to_status") or ""

        if from_s:
            ctk.CTkLabel(
                mid, text=from_s,
                font=("Roboto", 10, "bold"), text_color="white",
                fg_color=status_color.get(from_s, COLORS["border_light"]),
                corner_radius=4, width=80, height=22,
            ).pack(side="left", padx=(0, 4))

        if from_s and to_s:
            ctk.CTkLabel(mid, text="→", font=("Roboto", 11),
                         text_color=COLORS["text_secondary"]).pack(side="left", padx=4)

        if to_s:
            ctk.CTkLabel(
                mid, text=to_s,
                font=("Roboto", 10, "bold"), text_color="white",
                fg_color=status_color.get(to_s, COLORS["border_light"]),
                corner_radius=4, width=80, height=22,
            ).pack(side="left", padx=(4, 0))

        # Customer info
        from_c = row.get("from_customer")
        to_c = row.get("to_customer")
        if from_c or to_c:
            cust_frame = ctk.CTkFrame(card, fg_color="transparent")
            cust_frame.pack(fill="x", padx=15, pady=2)
            customer_text = ""
            if from_c:
                customer_text += f"Από: {from_c}"
            if to_c:
                if customer_text:
                    customer_text += "   →   "
                customer_text += f"Σε: {to_c}"
            ctk.CTkLabel(
                cust_frame,
                text=customer_text,
                font=("Roboto", 11),
                text_color=COLORS["accent"],
            ).pack(side="left")

        # Location
        location = row.get("location") or ""
        if location:
            loc_frame = ctk.CTkFrame(card, fg_color="transparent")
            loc_frame.pack(fill="x", padx=15, pady=(2, 0))
            ctk.CTkLabel(
                loc_frame,
                text=f"📍 {location}",
                font=("Roboto", 11),
                text_color=COLORS["text_secondary"],
            ).pack(side="left")

        # Notes
        notes = row.get("notes") or ""
        if notes:
            notes_frame = ctk.CTkFrame(card, fg_color="transparent")
            notes_frame.pack(fill="x", padx=15, pady=(2, 10))
            ctk.CTkLabel(
                notes_frame,
                text=notes,
                font=("Roboto", 11),
                text_color=COLORS["text_secondary"],
                wraplength=620,
                anchor="w",
                justify="left",
            ).pack(side="left")
        else:
            card.pack_configure(pady=(4, 4))


# ============================================================================
# HELPER FUNCTION
# ============================================================================

def open_serial_modal(parent, product_id: int, product_name: str, product_brand: str,
                      db_path: str = "warehouse.db", on_change_callback=None):
    """Helper function to open serial modal"""
    modal = SerialModal(parent, product_id, product_name, product_brand,
                        db_path, on_change_callback)
    parent.wait_window(modal)