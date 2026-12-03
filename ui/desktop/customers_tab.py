# ui/desktop/customers_tab.py
"""
Customers Tab for Warehouse Manager — Customer management with modern UI
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import Optional, List, Dict, Tuple
import sqlite3
from utils.db import get_conn
from datetime import datetime
import re
import csv

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES, DETAIL_PANEL_WIDTH
from ui.desktop.components import DataTable, DetailPanel, SlidePanel, SearchBar, ToolbarButton, StatCard

try:
    from utils.encryption import encrypt as _enc, decrypt as _dec
except Exception:
    def _enc(x): return x
    def _dec(x): return x


# PII columns encrypted at rest in the customers table
_ENCRYPTED_CUSTOMER_FIELDS = ("phone", "email", "address", "notes")


def _decrypt_row(row: dict) -> dict:
    """Return a copy of `row` with encrypted customer fields decrypted."""
    out = dict(row)
    for field in _ENCRYPTED_CUSTOMER_FIELDS:
        val = out.get(field)
        if val:
            out[field] = _dec(val)
    return out


# ============================================================================
# DATA MODELS
# ============================================================================

class Customer:
    """Customer data model"""

    def __init__(self, id: Optional[int] = None, code: str = "", name: str = "",
                 address: str = "", phone: str = "", email: str = "",
                 notes: str = "", created_at: Optional[str] = None,
                 updated_at: Optional[str] = None, **_extra):
        self.id = id
        self.code = code or ""
        self.name = name or ""
        self.address = address or ""
        self.phone = phone or ""
        self.email = email or ""
        self.notes = notes or ""
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()

    def validate(self) -> Tuple[bool, str]:
        if not self.name or len(self.name.strip()) < 2:
            return False, "Το όνομα πρέπει να έχει τουλάχιστον 2 χαρακτήρες"

        if self.phone:
            phone_clean = re.sub(r'[^\d+]', '', self.phone)
            if len(phone_clean) < 10:
                return False, "Μη έγκυρο τηλέφωνο"

        if self.email:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, self.email):
                return False, "Μη έγκυρο email"

        return True, ""


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class CustomerDatabaseManager:
    """Handle all customer database operations"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_customers(self, search_term: str = "") -> List[Customer]:
        """Get customers with optional search.

        Phone/email/address/notes are encrypted at rest, so SQL LIKE can't
        match them — decrypt first, then filter in Python.
        """
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM customers ORDER BY created_at DESC")
            rows = cursor.fetchall()
            customers = [Customer(**_decrypt_row(dict(row))) for row in rows]

        if not search_term:
            return customers

        needle = search_term.lower().strip()
        return [
            c for c in customers
            if needle in (c.code or "").lower()
            or needle in (c.name or "").lower()
            or needle in (c.phone or "").lower()
            or needle in (c.email or "").lower()
        ]

    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        """Get single customer by ID"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
            row = cursor.fetchone()
            return Customer(**_decrypt_row(dict(row))) if row else None

    def add_customer(self, customer: Customer) -> Tuple[bool, str, Optional[Customer]]:
        """Add new customer"""
        try:
            valid, message = customer.validate()
            if not valid:
                return False, message, None

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO customers (code, name, address, phone, email, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (customer.code, customer.name,
                      _enc(customer.address) if customer.address else "",
                      _enc(customer.phone) if customer.phone else "",
                      _enc(customer.email) if customer.email else "",
                      _enc(customer.notes) if customer.notes else "",
                      customer.created_at, customer.updated_at))

                customer.id = cursor.lastrowid
                conn.commit()

                return True, "Ο πελάτης προστέθηκε επιτυχώς", customer

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}", None

    def update_customer(self, customer: Customer) -> Tuple[bool, str]:
        """Update existing customer"""
        try:
            valid, message = customer.validate()
            if not valid:
                return False, message

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                customer.updated_at = datetime.now().isoformat()

                cursor.execute('''
                    UPDATE customers SET
                        code = ?, name = ?, address = ?, phone = ?,
                        email = ?, notes = ?, updated_at = ?
                    WHERE id = ?
                ''', (customer.code, customer.name,
                      _enc(customer.address) if customer.address else "",
                      _enc(customer.phone) if customer.phone else "",
                      _enc(customer.email) if customer.email else "",
                      _enc(customer.notes) if customer.notes else "",
                      customer.updated_at, customer.id))

                conn.commit()
                return True, "Ο πελάτης ενημερώθηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def delete_customer(self, customer_id: int) -> Tuple[bool, str]:
        """Delete customer"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
                conn.commit()

                return True, "Ο πελάτης διαγράφηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def get_stats(self):
        """Return (total, with_serials, new_this_month, total_installed)"""
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM customers")
            total = cur.fetchone()[0]
            cur.execute("SELECT COUNT(DISTINCT customer_id) FROM serials WHERE status='Assigned' AND customer_id IS NOT NULL")
            with_serials = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM customers WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')")
            new_month = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM serials WHERE status='Assigned'")
            total_installed = cur.fetchone()[0]
        return total, with_serials, new_month, total_installed

    def export_to_csv(self, filepath: str, customers: List[Customer]) -> Tuple[bool, str]:
        """Export customers to CSV"""
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = ['Κωδικός', 'Όνομα', 'Τηλέφωνο', 'Email', 'Διεύθυνση', 'Σημειώσεις']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for customer in customers:
                    writer.writerow({
                        'Κωδικός': customer.code,
                        'Όνομα': customer.name,
                        'Τηλέφωνο': customer.phone,
                        'Email': customer.email,
                        'Διεύθυνση': customer.address,
                        'Σημειώσεις': customer.notes
                    })

            return True, f"Εξήχθησαν {len(customers)} πελάτες"

        except Exception as e:
            return False, f"Σφάλμα εξαγωγής: {str(e)}"


# ============================================================================
# DETAIL PANEL HELPERS
# ============================================================================

_AVATAR_COLORS = ["#1a5a96", "#16a34a", "#d97706", "#7c3aed", "#0e7490", "#b91c1c"]


def _cdp_section(parent, label: str):
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=(SPACING["md"], SPACING["xs"]))
    ctk.CTkLabel(row, text=label, font=("Roboto", 9, "bold"),
                 text_color=COLORS["text_muted"]).pack(side="left")
    ctk.CTkFrame(row, height=1, fg_color=COLORS["border"]).pack(
        side="left", fill="x", expand=True, padx=(SPACING["sm"], 0))


def _cdp_contact_row(parent, icon: str, value: str):
    if not value:
        return
    row = ctk.CTkFrame(parent, fg_color=COLORS["bg_overlay"], corner_radius=6)
    row.pack(fill="x", pady=2)
    ctk.CTkLabel(row, text=icon, font=("Roboto", 13), width=28,
                 text_color=COLORS["brand_blue_light"]).pack(side="left", padx=(8, 0), pady=6)
    ctk.CTkLabel(row, text=value, font=("Roboto", 11),
                 text_color=COLORS["text_primary"],
                 anchor="w", wraplength=200, justify="left").pack(
                     side="left", fill="x", expand=True, padx=(4, 8), pady=6)


# ============================================================================
# CUSTOMERS TAB (UI)
# ============================================================================

class CustomersTab(ctk.CTkFrame):
    """Customers tab with modern UI"""

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db_manager = CustomerDatabaseManager(db_path)

        self.customers: List[Customer] = []
        self.selected_customer: Optional[Customer] = None

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._create_ui()
        self._load_customers()

    def _create_ui(self):
        """Create main UI"""
        main_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        main_frame.grid(row=0, column=0, sticky="nsew", padx=SPACING["lg"], pady=SPACING["lg"])
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)

        # Stats bar
        stats = ctk.CTkFrame(main_frame, fg_color="transparent")
        stats.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        self._sc_total     = StatCard(stats, "Πελάτες",          "—", COLORS["brand_blue_light"])
        self._sc_active    = StatCard(stats, "Με Εγκαταστάσεις", "—", COLORS["success"])
        self._sc_month     = StatCard(stats, "Νέοι Μήνα",        "—", COLORS["warning"])
        self._sc_installed = StatCard(stats, "Serials Τοποθ.",   "—", COLORS["text_muted"])
        for idx, card in enumerate([self._sc_total, self._sc_active, self._sc_month, self._sc_installed]):
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else SPACING["md"], 0))

        # Toolbar
        self._create_toolbar(main_frame)

        # Content area
        content = ctk.CTkFrame(main_frame, fg_color="transparent")
        content.grid(row=2, column=0, sticky="nsew", pady=(SPACING["lg"], 0))
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        # Table — weights so Name/Email get more room than Code/Phone
        self.table = DataTable(
            content,
            columns=["Κωδικός", "Όνομα", "Τηλέφωνο", "Email"],
            weights=[1, 3, 2, 3],
            height=400,
        )
        # Detail panel must be packed FIRST
        self.detail_panel = DetailPanel(content, width=DETAIL_PANEL_WIDTH)
        self.detail_panel.pack(side="right", fill="both")

        # Separator
        ctk.CTkFrame(content, fg_color=COLORS["border"], width=1).pack(side="right", fill="y", padx=(SPACING["sm"], SPACING["sm"]))

        self.table.pack(side="left", fill="both", expand=True)
        self.table.on_row_click(self._on_customer_selected)

    def _create_toolbar(self, parent):
        """Create toolbar"""
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))

        ToolbarButton(toolbar, text="+ Προσθήκη", style="primary", command=self._add_customer).pack(side="left", padx=(0, SPACING["md"]))
        ToolbarButton(toolbar, text="Εξαγωγή CSV", style="secondary", command=self._export_csv).pack(side="left")

        self.search_bar = SearchBar(toolbar, placeholder="Αναζήτηση πελατών...", on_change=self._on_search)
        self.search_bar.pack(side="right", fill="x", padx=(SPACING["xl"], 0))

    def _on_search(self, term: str):
        self._load_customers(search_term=term)

    def _load_customers(self, search_term: str = ""):
        """Load and display customers"""
        self.customers = self.db_manager.get_customers(search_term=search_term)
        self.table.clear()

        for customer in self.customers:
            self.table.add_row([
                customer.code,
                customer.name,
                customer.phone,
                customer.email,
            ])

        total, with_serials, new_month, total_installed = self.db_manager.get_stats()
        self._sc_total.set_value(total)
        self._sc_active.set_value(with_serials)
        self._sc_month.set_value(new_month)
        self._sc_installed.set_value(total_installed)

    def _on_customer_selected(self, row_data):
        """Handle customer selection"""
        idx = self.table.selected_row_idx
        if 0 <= idx < len(self.customers):
            self.selected_customer = self.customers[idx]
            self._update_detail_panel()

    def _update_detail_panel(self):
        if not self.selected_customer:
            return
        c = self.selected_customer

        self.detail_panel.clear_all()
        self.detail_panel._placeholder.place_forget()
        sf = self.detail_panel.scroll_frame

        # ── Avatar + identity card ────────────────────────────────────
        id_card = ctk.CTkFrame(sf, fg_color=COLORS["bg_elevated"], corner_radius=8)
        id_card.pack(fill="x", pady=(0, SPACING["xs"]))

        top_row = ctk.CTkFrame(id_card, fg_color="transparent")
        top_row.pack(fill="x", padx=SPACING["md"], pady=(SPACING["md"], SPACING["xs"]))

        # Avatar circle with initial
        initial = (c.name[0].upper()) if c.name else "?"
        av_color = _AVATAR_COLORS[hash(c.name) % len(_AVATAR_COLORS)]
        av = ctk.CTkFrame(top_row, fg_color=av_color,
                           width=42, height=42, corner_radius=21)
        av.pack(side="left", padx=(0, SPACING["sm"]))
        av.pack_propagate(False)
        ctk.CTkLabel(av, text=initial, font=("Roboto", 18, "bold"),
                     text_color="white").place(relx=0.5, rely=0.5, anchor="center")

        info = ctk.CTkFrame(top_row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(info, text=c.name,
                     font=("Roboto", 13, "bold"),
                     text_color=COLORS["text_primary"],
                     anchor="w", wraplength=190).pack(anchor="w")
        if c.code:
            ctk.CTkLabel(info, text=c.code,
                         font=("Roboto", 10),
                         text_color=COLORS["brand_blue_light"],
                         anchor="w").pack(anchor="w", pady=(2, 0))

        ctk.CTkFrame(id_card, height=1, fg_color=COLORS["border"]).pack(
            fill="x", padx=SPACING["md"])
        ctk.CTkFrame(id_card, fg_color="transparent", height=SPACING["sm"]).pack()

        # ── Contact info ──────────────────────────────────────────────
        if c.phone or c.email:
            _cdp_section(sf, "ΕΠΙΚΟΙΝΩΝΙΑ")
            _cdp_contact_row(sf, "📞", c.phone)
            _cdp_contact_row(sf, "✉", c.email)

        # ── Address ───────────────────────────────────────────────────
        if c.address:
            _cdp_section(sf, "ΔΙΕΥΘΥΝΣΗ")
            _cdp_contact_row(sf, "📍", c.address)

        # ── Notes ─────────────────────────────────────────────────────
        if c.notes:
            _cdp_section(sf, "ΣΗΜΕΙΩΣΕΙΣ")
            notes_card = ctk.CTkFrame(sf, fg_color=COLORS["bg_overlay"], corner_radius=6)
            notes_card.pack(fill="x", pady=2)
            ctk.CTkLabel(notes_card, text=c.notes,
                         font=("Roboto", 11),
                         text_color=COLORS["text_secondary"],
                         anchor="w", wraplength=220, justify="left").pack(
                             anchor="w", padx=SPACING["md"], pady=SPACING["sm"])

        # ── Actions ───────────────────────────────────────────────────
        self.detail_panel.add_buttons([
            ("Σειριακά",    "primary", self._view_history),
            ("Επεξεργασία", "primary", self._edit_customer),
        ])
        self.detail_panel.add_buttons([
            ("+ Δώσε Σειριακό", "success", self._assign_serial_to_customer),
        ])
        self.detail_panel.add_buttons([("Διαγραφή", "danger", self._delete_customer)])

    def _open_customer_form(self, customer: Optional[Customer] = None):
        """Open add/edit customer dialog"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Προσθήκη Πελάτη" if not customer else "Επεξεργασία Πελάτη")
        dialog.geometry("480x560")
        dialog.configure(fg_color=COLORS["bg_surface"])
        dialog.transient(self)
        dialog.grab_set()

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=SPACING["xl"], pady=SPACING["lg"])

        def _field(label, value=""):
            ctk.CTkLabel(scroll, text=label, text_color=COLORS["text_secondary"],
                         font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
            entry = ctk.CTkEntry(scroll, fg_color=COLORS["bg_elevated"], border_color=COLORS["border"],
                                 text_color=COLORS["text_primary"], height=38)
            entry.pack(fill="x")
            if value:
                entry.insert(0, str(value))
            return entry

        e_code = _field("Κωδικός", customer.code if customer else "")
        e_name = _field("Όνομα *", customer.name if customer else "")
        e_phone = _field("Τηλέφωνο", customer.phone if customer else "")
        e_email = _field("Email", customer.email if customer else "")
        e_address = _field("Διεύθυνση", customer.address if customer else "")

        ctk.CTkLabel(scroll, text="Σημειώσεις", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        e_notes = ctk.CTkTextbox(scroll, fg_color=COLORS["bg_elevated"], text_color=COLORS["text_primary"],
                                 height=80, border_color=COLORS["border"], border_width=2)
        e_notes.pack(fill="x")
        if customer and customer.notes:
            e_notes.insert("1.0", customer.notes)

        def _save():
            c = Customer(
                id=customer.id if customer else None,
                code=e_code.get().strip(),
                name=e_name.get().strip(),
                phone=e_phone.get().strip(),
                email=e_email.get().strip(),
                address=e_address.get().strip(),
                notes=e_notes.get("1.0", "end").strip(),
            )
            if customer:
                success, msg = self.db_manager.update_customer(c)
            else:
                success, msg, c = self.db_manager.add_customer(c)

            if success:
                dialog.destroy()
                self._load_customers()
            else:
                messagebox.showerror("Σφάλμα", msg, parent=dialog)

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        ToolbarButton(btn_row, text="Αποθήκευση", style="success", command=_save).pack(side="left", fill="x", expand=True, padx=(0, SPACING["sm"]))
        ToolbarButton(btn_row, text="Άκυρο", style="secondary", command=dialog.destroy).pack(side="left", fill="x", expand=True)

    def _add_customer(self):
        """Add new customer"""
        self._open_customer_form()

    def _edit_customer(self):
        """Edit customer"""
        if self.selected_customer:
            self._open_customer_form(self.selected_customer)

    def _delete_customer(self):
        """Delete selected customer"""
        if not self.selected_customer:
            return
        if messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            f"Διαγραφή πελάτη '{self.selected_customer.name}';\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί."
        ):
            success, msg = self.db_manager.delete_customer(self.selected_customer.id)
            if success:
                self.selected_customer = None
                self.detail_panel.clear_all()
                self._load_customers()
            else:
                messagebox.showerror("Σφάλμα", msg)

    def _assign_serial_to_customer(self):
        """Open assign-serial dialog directly from customers tab."""
        if not self.selected_customer:
            return
        from ui.desktop.customer_history_modal import AssignSerialDialog
        dialog = AssignSerialDialog(
            self,
            customer_id=self.selected_customer.id,
            customer_name=self.selected_customer.name,
            db_path=self.db_path,
            on_success_callback=self._load_customers,
        )
        self.wait_window(dialog)

    def _view_history(self):
        """View customer history"""
        if not self.selected_customer:
            return
        from ui.desktop.customer_history_modal import CustomerHistoryModal
        modal = CustomerHistoryModal(
            self,
            customer_id=self.selected_customer.id,
            customer_name=self.selected_customer.name,
            db_path=self.db_path,
            on_change_callback=self._load_customers,
        )
        modal.focus()

    def _export_csv(self):
        """Export customers to CSV"""
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if filepath:
            success, message = self.db_manager.export_to_csv(filepath, self.customers)
            messagebox.showinfo("Export", message)
