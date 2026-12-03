# ui/desktop/suppliers_tab.py
"""
Suppliers Tab for Warehouse Manager — Supplier management
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import Optional, List, Tuple
import sqlite3
from utils.db import get_conn
from datetime import datetime
import csv

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES, DETAIL_PANEL_WIDTH
from ui.desktop.components import DataTable, DetailPanel, StatusBadge, SearchBar, ToolbarButton, StatCard


# ============================================================================
# DATA MODELS
# ============================================================================

class Supplier:
    """Supplier data model"""

    def __init__(self, id: Optional[int] = None, name: str = "", contact_person: str = "",
                 phone: str = "", email: str = "", address: str = "",
                 notes: str = "", status: str = "Ενεργός",
                 created_at: Optional[str] = None, updated_at: Optional[str] = None,
                 **_extra):
        self.id = id
        self.name = name
        self.contact_person = contact_person or ""
        self.phone = phone or ""
        self.email = email or ""
        self.address = address or ""
        self.notes = notes or ""
        self.status = status or "Ενεργός"
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()

    @property
    def is_active(self) -> bool:
        return self.status == "Ενεργός"

    def validate(self) -> Tuple[bool, str]:
        if not self.name or len(self.name.strip()) < 2:
            return False, "Το όνομα προμηθευτή είναι υποχρεωτικό"
        return True, ""


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class SupplierDatabaseManager:
    """Handle all supplier database operations"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_suppliers(self, search_term: str = "") -> List[Supplier]:
        """Get suppliers with optional search"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM suppliers WHERE 1=1"
            params = []

            if search_term:
                query += " AND (name LIKE ? OR contact_person LIKE ? OR phone LIKE ?)"
                search_param = f"%{search_term}%"
                params.extend([search_param, search_param, search_param])

            query += " ORDER BY created_at DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [Supplier(**dict(row)) for row in rows]

    def get_supplier_by_id(self, supplier_id: int) -> Optional[Supplier]:
        """Get single supplier by ID"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,))
            row = cursor.fetchone()
            return Supplier(**dict(row)) if row else None

    def add_supplier(self, supplier: Supplier) -> Tuple[bool, str, Optional[Supplier]]:
        """Add new supplier"""
        try:
            valid, message = supplier.validate()
            if not valid:
                return False, message, None

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO suppliers (name, contact_person, phone, email, address, notes, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (supplier.name, supplier.contact_person, supplier.phone, supplier.email,
                      supplier.address, supplier.notes, supplier.status, supplier.created_at, supplier.updated_at))

                supplier.id = cursor.lastrowid
                conn.commit()

                return True, "Ο προμηθευτής προστέθηκε επιτυχώς", supplier

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}", None

    def update_supplier(self, supplier: Supplier) -> Tuple[bool, str]:
        """Update existing supplier"""
        try:
            valid, message = supplier.validate()
            if not valid:
                return False, message

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                supplier.updated_at = datetime.now().isoformat()

                cursor.execute('''
                    UPDATE suppliers SET
                        name = ?, contact_person = ?, phone = ?, email = ?,
                        address = ?, notes = ?, status = ?, updated_at = ?
                    WHERE id = ?
                ''', (supplier.name, supplier.contact_person, supplier.phone, supplier.email,
                      supplier.address, supplier.notes, supplier.status, supplier.updated_at, supplier.id))

                conn.commit()
                return True, "Ο προμηθευτής ενημερώθηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def delete_supplier(self, supplier_id: int) -> Tuple[bool, str]:
        """Delete supplier"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                cursor.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))
                conn.commit()

                return True, "Ο προμηθευτής διαγράφηκε επιτυχώς"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def get_stats(self):
        """Return (total, active, inactive, serials_supplied)"""
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM suppliers")
            total = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM suppliers WHERE status='Ενεργός'")
            active = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM suppliers WHERE status='Ανενεργός'")
            inactive = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM serials WHERE supplier_id IS NOT NULL")
            serials = cur.fetchone()[0]
        return total, active, inactive, serials

    def export_to_csv(self, filepath: str, suppliers: List[Supplier]) -> Tuple[bool, str]:
        """Export suppliers to CSV"""
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = ['Όνομα', 'Υπεύθυνος', 'Τηλέφωνο', 'Email', 'Διεύθυνση', 'Status']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for supplier in suppliers:
                    writer.writerow({
                        'Όνομα': supplier.name,
                        'Υπεύθυνος': supplier.contact_person,
                        'Τηλέφωνο': supplier.phone,
                        'Email': supplier.email,
                        'Διεύθυνση': supplier.address,
                        'Status': supplier.status,
                    })

            return True, f"Εξήχθησαν {len(suppliers)} προμηθευτές"

        except Exception as e:
            return False, f"Σφάλμα εξαγωγής: {str(e)}"


# ============================================================================
# DETAIL PANEL HELPERS
# ============================================================================

_AVATAR_COLORS = ["#1a5a96", "#16a34a", "#d97706", "#7c3aed", "#0e7490", "#b91c1c"]


def _sdp_section(parent, label: str):
    hdr = ctk.CTkFrame(parent, fg_color="transparent")
    hdr.pack(fill="x", pady=(12, 4))
    ctk.CTkLabel(hdr, text=label, font=("Roboto", 10, "bold"),
                 text_color=COLORS["text_muted"], anchor="w").pack(side="left")
    ctk.CTkFrame(hdr, fg_color=COLORS["border"], height=1).pack(
        side="left", fill="x", expand=True, padx=(6, 0), pady=6)


def _sdp_chip(parent, icon: str, value: str) -> ctk.CTkLabel:
    chip = ctk.CTkFrame(parent, fg_color=COLORS["bg_elevated"], corner_radius=5)
    chip.pack(fill="x", pady=2)
    ctk.CTkLabel(chip, text=icon, font=("Roboto", 12),
                 text_color=COLORS["brand_blue_light"], width=22).pack(side="left", padx=(8, 2), pady=5)
    lbl = ctk.CTkLabel(chip, text=value, font=("Roboto", 11),
                       text_color=COLORS["text_primary"], anchor="w", wraplength=195, justify="left")
    lbl.pack(side="left", padx=(0, 8), pady=5, fill="x", expand=True)
    return lbl


# ============================================================================
# SUPPLIERS TAB (UI)
# ============================================================================

class SuppliersTab(ctk.CTkFrame):
    """Suppliers tab with modern UI"""

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db_manager = SupplierDatabaseManager(db_path)

        self.suppliers: List[Supplier] = []
        self.selected_supplier: Optional[Supplier] = None

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._create_ui()
        self._load_suppliers()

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

        self._sc_total    = StatCard(stats, "Προμηθευτές",   "—", COLORS["brand_blue_light"])
        self._sc_active   = StatCard(stats, "Ενεργοί",       "—", COLORS["success"])
        self._sc_inactive = StatCard(stats, "Ανενεργοί",     "—", COLORS["danger"])
        self._sc_serials  = StatCard(stats, "Serials Προμ.", "—", COLORS["text_muted"])
        for idx, card in enumerate([self._sc_total, self._sc_active, self._sc_inactive, self._sc_serials]):
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else SPACING["md"], 0))

        # Toolbar
        self._create_toolbar(main_frame)

        # Content area
        content = ctk.CTkFrame(main_frame, fg_color="transparent")
        content.grid(row=2, column=0, sticky="nsew", pady=(SPACING["lg"], 0))
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        # Detail panel must be packed FIRST
        self.detail_panel = DetailPanel(content, width=DETAIL_PANEL_WIDTH)
        self.detail_panel.pack(side="right", fill="both")

        # Separator
        ctk.CTkFrame(content, fg_color=COLORS["border"], width=1).pack(side="right", fill="y", padx=(SPACING["sm"], SPACING["sm"]))

        # Table — weights so Name gets the most space
        self.table = DataTable(
            content,
            columns=["Όνομα", "Υπεύθυνος", "Τηλέφωνο", "Status"],
            weights=[3, 2, 2, 1],
            height=400,
        )
        self.table.pack(side="left", fill="both", expand=True)
        self.table.on_row_click(self._on_supplier_selected)

    def _create_toolbar(self, parent):
        """Create toolbar"""
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))

        ToolbarButton(toolbar, text="+ Προσθήκη", style="primary", command=self._add_supplier).pack(side="left", padx=(0, SPACING["md"]))
        ToolbarButton(toolbar, text="Εξαγωγή CSV", style="secondary", command=self._export_csv).pack(side="left")

        self.search_bar = SearchBar(toolbar, placeholder="Αναζήτηση προμηθευτών...", on_change=self._on_search)
        self.search_bar.pack(side="right", fill="x", padx=(SPACING["xl"], 0))

    def _on_search(self, term: str):
        self._load_suppliers(search_term=term)

    def _load_suppliers(self, search_term: str = ""):
        """Load and display suppliers"""
        self.suppliers = self.db_manager.get_suppliers(search_term=search_term)
        self.table.clear()

        for supplier in self.suppliers:
            self.table.add_row([
                supplier.name,
                supplier.contact_person,
                supplier.phone,
                supplier.status,
            ])

        total, active, inactive, serials = self.db_manager.get_stats()
        self._sc_total.set_value(total)
        self._sc_active.set_value(active)
        self._sc_inactive.set_value(inactive)
        self._sc_serials.set_value(serials)

    def _on_supplier_selected(self, row_data):
        """Handle supplier selection"""
        idx = self.table.selected_row_idx
        if 0 <= idx < len(self.suppliers):
            self.selected_supplier = self.suppliers[idx]
            self._update_detail_panel()

    def _update_detail_panel(self):
        if not self.selected_supplier:
            return

        self.detail_panel.clear_all()
        # Reset scroll to top so avatar is never clipped
        try:
            self.detail_panel.scroll_frame._parent_canvas.yview_moveto(0)
        except Exception:
            pass
        s = self.selected_supplier
        sf = self.detail_panel.scroll_frame

        # ── Avatar + name ──────────────────────────────────────────
        top = ctk.CTkFrame(sf, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(18, 8))

        avatar_color = _AVATAR_COLORS[hash(s.name) % len(_AVATAR_COLORS)]
        av = ctk.CTkFrame(top, fg_color=avatar_color, width=48, height=48, corner_radius=24)
        av.pack(side="left")
        av.pack_propagate(False)
        ctk.CTkLabel(av, text=(s.name[0].upper() if s.name else "?"),
                     font=("Roboto", 20, "bold"),
                     text_color="#ffffff").place(relx=0.5, rely=0.5, anchor="center")

        info = ctk.CTkFrame(top, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=(10, 0))

        ctk.CTkLabel(info, text=s.name,
                     font=("Roboto", 14, "bold"),
                     text_color=COLORS["text_primary"],
                     anchor="w", wraplength=220).pack(fill="x")

        # inline status chip
        status_bg  = COLORS["success"] if s.is_active else COLORS["danger"]
        status_lbl = ctk.CTkLabel(info, text=f"  {s.status}  ",
                                  font=("Roboto", 10, "bold"),
                                  fg_color=status_bg, text_color="#ffffff",
                                  corner_radius=10)
        status_lbl.pack(anchor="w", pady=(3, 0))

        # ── Separator ──────────────────────────────────────────────
        ctk.CTkFrame(sf, fg_color=COLORS["border"], height=1).pack(
            fill="x", padx=10, pady=(8, 0))

        body = ctk.CTkFrame(sf, fg_color="transparent")
        body.pack(fill="x", padx=10)

        # ── Contact person ─────────────────────────────────────────
        if s.contact_person:
            _sdp_section(body, "ΕΠΑΦΗ")
            _sdp_chip(body, "👤", s.contact_person)

        # ── Communication ──────────────────────────────────────────
        has_comm = any([s.phone, s.email, s.address])
        if has_comm:
            _sdp_section(body, "ΕΠΙΚΟΙΝΩΝΙΑ")
            if s.phone:
                _sdp_chip(body, "📞", s.phone)
            if s.email:
                _sdp_chip(body, "✉", s.email)
            if s.address:
                _sdp_chip(body, "📍", s.address)

        # ── Notes ──────────────────────────────────────────────────
        if s.notes and s.notes.strip():
            _sdp_section(body, "ΣΗΜΕΙΩΣΕΙΣ")
            notes_card = ctk.CTkFrame(body, fg_color=COLORS["bg_elevated"], corner_radius=5)
            notes_card.pack(fill="x", pady=2)
            ctk.CTkLabel(notes_card, text=s.notes,
                         font=("Roboto", 11), text_color=COLORS["text_secondary"],
                         anchor="w", wraplength=195, justify="left").pack(
                             padx=10, pady=6, fill="x")

        # ── Action buttons (pinned footer, outside scroll area) ────
        ba = self.detail_panel._btn_area
        ba.configure(fg_color="transparent")
        ctk.CTkFrame(ba, fg_color=COLORS["border"], height=1).pack(fill="x", pady=(0, 8))

        btn_row = ctk.CTkFrame(ba, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 4))
        btn_row.grid_columnconfigure(0, weight=1)
        btn_row.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(btn_row, text="Ιστορικό",
                      fg_color=COLORS["brand_blue"], hover_color=COLORS["brand_blue_light"],
                      font=("Roboto", 12, "bold"), height=34, corner_radius=6,
                      command=self._view_history).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        ctk.CTkButton(btn_row, text="Επεξεργασία",
                      fg_color=COLORS["bg_elevated"], hover_color=COLORS["bg_overlay"],
                      font=("Roboto", 12), height=34, corner_radius=6,
                      command=self._edit_supplier).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        ctk.CTkButton(ba, text="Διαγραφή",
                      fg_color=COLORS["danger"], hover_color=COLORS["danger_hover"],
                      font=("Roboto", 12), height=34, corner_radius=6,
                      command=self._delete_supplier).pack(fill="x")

    def _open_supplier_form(self, supplier: Optional[Supplier] = None):
        """Open add/edit supplier dialog"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Προσθήκη Προμηθευτή" if not supplier else "Επεξεργασία Προμηθευτή")
        dialog.geometry("480x580")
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

        e_name = _field("Όνομα *", supplier.name if supplier else "")
        e_contact = _field("Υπεύθυνος", supplier.contact_person if supplier else "")
        e_phone = _field("Τηλέφωνο", supplier.phone if supplier else "")
        e_email = _field("Email", supplier.email if supplier else "")
        e_address = _field("Διεύθυνση", supplier.address if supplier else "")

        ctk.CTkLabel(scroll, text="Status", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        status_var = ctk.StringVar(value=supplier.status if supplier else "Ενεργός")
        ctk.CTkOptionMenu(scroll, values=["Ενεργός", "Ανενεργός"], variable=status_var,
                          fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
                          text_color=COLORS["text_primary"]).pack(fill="x")

        ctk.CTkLabel(scroll, text="Σημειώσεις", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        e_notes = ctk.CTkTextbox(scroll, fg_color=COLORS["bg_elevated"], text_color=COLORS["text_primary"],
                                 height=70, border_color=COLORS["border"], border_width=2)
        e_notes.pack(fill="x")
        if supplier and supplier.notes:
            e_notes.insert("1.0", supplier.notes)

        def _save():
            s = Supplier(
                id=supplier.id if supplier else None,
                name=e_name.get().strip(),
                contact_person=e_contact.get().strip(),
                phone=e_phone.get().strip(),
                email=e_email.get().strip(),
                address=e_address.get().strip(),
                notes=e_notes.get("1.0", "end").strip(),
                status=status_var.get(),
            )
            if supplier:
                success, msg = self.db_manager.update_supplier(s)
            else:
                success, msg, s = self.db_manager.add_supplier(s)

            if success:
                dialog.destroy()
                self._load_suppliers()
            else:
                messagebox.showerror("Σφάλμα", msg, parent=dialog)

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        ToolbarButton(btn_row, text="Αποθήκευση", style="success", command=_save).pack(side="left", fill="x", expand=True, padx=(0, SPACING["sm"]))
        ToolbarButton(btn_row, text="Άκυρο", style="secondary", command=dialog.destroy).pack(side="left", fill="x", expand=True)

    def _add_supplier(self):
        """Add new supplier"""
        self._open_supplier_form()

    def _edit_supplier(self):
        """Edit supplier"""
        if self.selected_supplier:
            self._open_supplier_form(self.selected_supplier)

    def _delete_supplier(self):
        """Delete selected supplier"""
        if not self.selected_supplier:
            return
        if messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            f"Διαγραφή προμηθευτή '{self.selected_supplier.name}';\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί."
        ):
            success, msg = self.db_manager.delete_supplier(self.selected_supplier.id)
            if success:
                self.selected_supplier = None
                self.detail_panel.clear_all()
                self._load_suppliers()
            else:
                messagebox.showerror("Σφάλμα", msg)

    def _view_history(self):
        """View supplier history"""
        if not self.selected_supplier:
            return
        from ui.desktop.supplier_history_modal import SupplierHistoryModal
        modal = SupplierHistoryModal(
            self,
            supplier_id=self.selected_supplier.id,
            supplier_name=self.selected_supplier.name,
            db_path=self.db_path,
        )
        modal.focus()

    def _export_csv(self):
        """Export suppliers to CSV"""
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if filepath:
            success, message = self.db_manager.export_to_csv(filepath, self.suppliers)
            messagebox.showinfo("Export", message)
