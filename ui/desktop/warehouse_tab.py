# ui/desktop/warehouse_tab.py
"""
Warehouse Tab — Products & serial number management
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import Optional, List, Tuple
import sqlite3
from utils.db import get_conn
from datetime import datetime
from pathlib import Path
import csv

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES, DETAIL_PANEL_WIDTH
from ui.desktop.components import (
    DataTable, DetailPanel, StatCard, StatusBadge, SearchBar, ToolbarButton
)

try:
    from utils.image_handler import ImageHandler
    IMAGE_HANDLER_AVAILABLE = True
except Exception:
    ImageHandler = None
    IMAGE_HANDLER_AVAILABLE = False


# ============================================================================
# DATA MODELS
# ============================================================================

class Product:
    def __init__(self, id=None, name="", brand="", model="", category="",
                 purchase_price=0.0, selling_price=0.0, sale_price=None,
                 description="", sku="", image_path="", stock_quantity=0,
                 image_url=None, created_at=None, updated_at=None, **_extra):
        self.id = id
        self.name = name
        self.brand = brand
        self.model = model
        self.category = category
        self.purchase_price = purchase_price
        self.selling_price = sale_price if sale_price is not None else selling_price
        self.description = description
        self.sku = sku
        self.image_path = image_path
        self.stock_quantity = stock_quantity
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()

    def validate(self) -> Tuple[bool, str]:
        if not self.name or len(self.name.strip()) < 2:
            return False, "Το όνομα προϊόντος είναι υποχρεωτικό"
        if not self.brand:
            return False, "Το brand είναι υποχρεωτικό"
        if not self.model:
            return False, "Το μοντέλο είναι υποχρεωτικό"
        return True, ""


class Serial:
    def __init__(self, id=None, serial_number="", product_id=0,
                 manufacturer="", supplier_id=None, customer_id=None,
                 status="Available", color="White", purchase_date=None,
                 installation_date=None, location="", notes="",
                 created_at=None, updated_at=None, **_extra):
        self.id = id
        self.serial_number = serial_number
        self.product_id = product_id
        self.manufacturer = manufacturer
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


class ProductStats:
    def __init__(self, total_serials=0, available=0, assigned=0, faulty=0):
        self.total_serials = total_serials
        self.available = available
        self.assigned = assigned
        self.faulty = faulty


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class WarehouseDatabaseManager:
    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_products(self, search_term: str = "") -> List[Product]:
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM products WHERE 1=1"
            params = []
            if search_term:
                query += " AND (name LIKE ? OR brand LIKE ? OR model LIKE ? OR sku LIKE ?)"
                p = f"%{search_term}%"
                params.extend([p, p, p, p])
            query += " ORDER BY name ASC"
            cursor.execute(query, params)
            return [Product(**dict(r)) for r in cursor.fetchall()]

    def get_product_by_id(self, product_id: int) -> Optional[Product]:
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
            row = cursor.fetchone()
            return Product(**dict(row)) if row else None

    def add_product(self, product: Product) -> Tuple[bool, str, Optional[Product]]:
        try:
            valid, msg = product.validate()
            if not valid:
                return False, msg, None
            now = datetime.now().isoformat()
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO products
                    (name, brand, model, category, purchase_price, sale_price,
                     description, sku, image_path, stock_quantity, created_at, updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                ''', (product.name, product.brand, product.model, product.category,
                      product.purchase_price, product.selling_price, product.description,
                      product.sku, product.image_path, product.stock_quantity, now, now))
                product.id = cursor.lastrowid
                conn.commit()
            return True, "Το προϊόν προστέθηκε επιτυχώς", product
        except Exception as e:
            return False, f"Σφάλμα: {e}", None

    def update_product(self, product: Product) -> Tuple[bool, str]:
        try:
            valid, msg = product.validate()
            if not valid:
                return False, msg
            now = datetime.now().isoformat()
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE products SET
                    name=?, brand=?, model=?, category=?, purchase_price=?, sale_price=?,
                    description=?, sku=?, image_path=?, stock_quantity=?, updated_at=?
                    WHERE id=?
                ''', (product.name, product.brand, product.model, product.category,
                      product.purchase_price, product.selling_price, product.description,
                      product.sku, product.image_path, product.stock_quantity, now, product.id))
                conn.commit()
            return True, "Το προϊόν ενημερώθηκε επιτυχώς"
        except Exception as e:
            return False, f"Σφάλμα: {e}"

    def delete_product(self, product_id: int) -> Tuple[bool, str]:
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM serials WHERE product_id=?", (product_id,))
                if cursor.fetchone()[0] > 0:
                    return False, "Δεν μπορεί να διαγραφεί — έχει σειριακούς αριθμούς."
                cursor.execute("DELETE FROM products WHERE id=?", (product_id,))
                conn.commit()
            return True, "Το προϊόν διαγράφηκε"
        except Exception as e:
            return False, f"Σφάλμα: {e}"

    def get_product_stats(self, product_id: int) -> ProductStats:
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*),
                       SUM(CASE WHEN status='Available' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status='Assigned'  THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status='Faulty'    THEN 1 ELSE 0 END)
                FROM serials WHERE product_id=?
            """, (product_id,))
            r = cursor.fetchone()
            return ProductStats(r[0] or 0, r[1] or 0, r[2] or 0, r[3] or 0)

    def get_global_serial_stats(self):
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    SUM(CASE WHEN status='Available' THEN 1 ELSE 0 END),
                    SUM(CASE WHEN status='Assigned'  THEN 1 ELSE 0 END),
                    SUM(CASE WHEN status='Faulty'    THEN 1 ELSE 0 END)
                FROM serials
            """)
            r = cursor.fetchone()
            return r[0] or 0, r[1] or 0, r[2] or 0

    def import_from_csv(self, filepath: str) -> Tuple[int, int, List[str]]:
        """Import products from CSV. Returns (imported, skipped, error_messages)."""
        FIELD_MAP = {
            'Όνομα': 'name', 'Brand': 'brand', 'Μοντέλο': 'model',
            'Κατηγορία': 'category', 'SKU': 'sku',
            'Τιμή Αγοράς': 'purchase_price', 'Τιμή Πώλησης': 'selling_price',
        }
        imported = skipped = 0
        errors: List[str] = []
        try:
            with open(filepath, newline='', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader, start=2):  # row 1 = header
                    try:
                        kwargs = {}
                        for csv_col, attr in FIELD_MAP.items():
                            val = row.get(csv_col, '').strip()
                            if attr in ('purchase_price', 'selling_price'):
                                kwargs[attr] = float(val) if val else 0.0
                            else:
                                kwargs[attr] = val
                        if not kwargs.get('name'):
                            skipped += 1
                            continue
                        # Skip if SKU already exists
                        sku = kwargs.get('sku', '').strip()
                        if sku:
                            with get_conn(self.db_path) as _c:
                                exists = _c.execute(
                                    'SELECT 1 FROM products WHERE sku=?', (sku,)
                                ).fetchone()
                            if exists:
                                skipped += 1
                                errors.append(f"Γραμμή {i}: SKU '{sku}' υπάρχει ήδη")
                                continue
                        p = Product(**kwargs)
                        ok, msg, _ = self.add_product(p)
                        if ok:
                            imported += 1
                        else:
                            skipped += 1
                            errors.append(f"Γραμμή {i}: {msg}")
                    except Exception as e:
                        skipped += 1
                        errors.append(f"Γραμμή {i}: {e}")
        except Exception as e:
            errors.append(f"Σφάλμα ανάγνωσης αρχείου: {e}")
        return imported, skipped, errors

    def export_to_csv(self, filepath: str, products: List[Product]) -> Tuple[bool, str]:
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=['Όνομα', 'Brand', 'Μοντέλο', 'Κατηγορία', 'SKU', 'Τιμή Αγοράς', 'Τιμή Πώλησης'])
                writer.writeheader()
                for p in products:
                    writer.writerow({'Όνομα': p.name, 'Brand': p.brand, 'Μοντέλο': p.model,
                                     'Κατηγορία': p.category or '', 'SKU': p.sku or '',
                                     'Τιμή Αγοράς': p.purchase_price, 'Τιμή Πώλησης': p.selling_price})
            return True, f"Εξήχθησαν {len(products)} προϊόντα"
        except Exception as e:
            return False, f"Σφάλμα: {e}"


# ============================================================================
# DETAIL PANEL HELPERS
# ============================================================================

def _dp_section(parent, label: str):
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=(SPACING["md"], SPACING["xs"]))
    ctk.CTkLabel(row, text=label, font=("Roboto", 9, "bold"),
                 text_color=COLORS["text_muted"]).pack(side="left")
    ctk.CTkFrame(row, height=1, fg_color=COLORS["border"]).pack(
        side="left", fill="x", expand=True, padx=(SPACING["sm"], 0))


def _dp_stat_card(parent, value: int, label: str, color: str, col: int):
    card = ctk.CTkFrame(parent, fg_color=COLORS["bg_elevated"], corner_radius=6)
    card.grid(row=0, column=col, sticky="nsew", padx=(0, SPACING["xs"] if col == 0 else 0))
    ctk.CTkLabel(card, text=str(value),
                 font=("Roboto", 22, "bold"), text_color=color).pack(pady=(SPACING["sm"], 0))
    ctk.CTkLabel(card, text=label, font=("Roboto", 9),
                 text_color=COLORS["text_muted"]).pack(pady=(0, SPACING["sm"]))


def _dp_price_card(parent, amount: str, label: str, col: int):
    card = ctk.CTkFrame(parent, fg_color=COLORS["bg_elevated"], corner_radius=6)
    card.grid(row=0, column=col, sticky="nsew", padx=(0, SPACING["xs"] if col == 0 else 0))
    ctk.CTkLabel(card, text=amount, font=("Roboto", 15, "bold"),
                 text_color=COLORS["text_primary"]).pack(pady=(SPACING["sm"], 0))
    ctk.CTkLabel(card, text=label, font=("Roboto", 9),
                 text_color=COLORS["text_muted"]).pack(pady=(0, SPACING["sm"]))


def _dp_field(parent, label: str, value: str):
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=2)
    ctk.CTkLabel(row, text=label, font=("Roboto", 11),
                 text_color=COLORS["text_secondary"], width=80, anchor="w").pack(side="left")
    ctk.CTkLabel(row, text=str(value) if value else "—", font=("Roboto", 11),
                 text_color=COLORS["text_primary"], anchor="w", wraplength=160).pack(
                     side="left", fill="x", expand=True)


# ============================================================================
# WAREHOUSE TAB
# ============================================================================

class WarehouseTab(ctk.CTkFrame):

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)
        self.db_path = db_path
        self.db_manager = WarehouseDatabaseManager(db_path)
        self.products: List[Product] = []
        self.selected_product: Optional[Product] = None
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._create_ui()
        self._load_products()

    # ------------------------------------------------------------------ layout
    def _create_ui(self):
        main = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        main.grid(row=0, column=0, sticky="nsew", padx=SPACING["lg"], pady=SPACING["lg"])
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)

        # Stats bar
        stats = ctk.CTkFrame(main, fg_color="transparent")
        stats.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        for i in range(3):
            stats.grid_columnconfigure(i, weight=1)

        self._sc_products  = StatCard(stats, "Προϊόντα",         "—", COLORS["brand_blue_light"])
        self._sc_available = StatCard(stats, "Διαθέσιμα",        "—", COLORS["success"])
        self._sc_faulty    = StatCard(stats, "Χρησιμοποιημένα",  "—", COLORS["danger"])
        for idx, card in enumerate([self._sc_products, self._sc_available, self._sc_faulty]):
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else SPACING["md"], 0))

        # Toolbar
        toolbar = ctk.CTkFrame(main, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        ToolbarButton(toolbar, text="+ Προσθήκη",   style="primary",   command=self._add_product).pack(side="left", padx=(0, SPACING["sm"]))
        ToolbarButton(toolbar, text="Εισαγωγή CSV", style="secondary", command=self._import_csv).pack(side="left", padx=(0, SPACING["sm"]))
        ToolbarButton(toolbar, text="Εξαγωγή CSV",  style="secondary", command=self._export_csv).pack(side="left")
        self.search_bar = SearchBar(toolbar, placeholder="Αναζήτηση προϊόντων...", on_change=self._on_search)
        self.search_bar.pack(side="right", padx=(SPACING["xl"], 0))

        # Content
        content = ctk.CTkFrame(main, fg_color="transparent")
        content.grid(row=2, column=0, sticky="nsew")
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self.detail_panel = DetailPanel(content, width=DETAIL_PANEL_WIDTH)
        self.detail_panel.pack(side="right", fill="both", expand=True)
        ctk.CTkFrame(content, fg_color=COLORS["border"], width=1).pack(side="right", fill="y", padx=SPACING["sm"])

        self.table = DataTable(content,
            columns=["Όνομα", "Brand", "Model", "Κατηγορία", "Διαθ.", "Χρησ."],
            weights=[5, 2, 2, 2, 1, 1])
        self.table.pack(side="left", fill="both", expand=True)
        self.table.on_row_click(self._on_product_selected)

    # ------------------------------------------------------------------ data
    def _on_search(self, term: str):
        self._load_products(search_term=term)

    def _load_products(self, search_term: str = ""):
        self.products = self.db_manager.get_products(search_term=search_term)
        self.table.clear()

        total_avail = total_faulty = 0
        for p in self.products:
            st = self.db_manager.get_product_stats(p.id)
            total_avail  += st.available
            total_faulty += st.faulty
            self.table.add_row([
                p.name, p.brand, p.model,
                p.category or "—",
                str(st.available), str(st.faulty),
            ])

        self._sc_products.set_value(len(self.products))
        self._sc_available.set_value(total_avail)
        self._sc_faulty.set_value(total_faulty)

    def _on_product_selected(self, row_data):
        idx = self.table.selected_row_idx
        if 0 <= idx < len(self.products):
            self.selected_product = self.products[idx]
            self._update_detail_panel()

    def _update_detail_panel(self):
        p = self.selected_product
        if not p:
            return
        st = self.db_manager.get_product_stats(p.id)

        self.detail_panel.clear_all()
        self.detail_panel._placeholder.place_forget()
        sf = self.detail_panel.scroll_frame

        # ── Header card ──────────────────────────────────────
        header = ctk.CTkFrame(sf, fg_color=COLORS["bg_elevated"], corner_radius=8)
        header.pack(fill="x", pady=(0, SPACING["xs"]))

        icon_wrap = ctk.CTkFrame(header, fg_color=COLORS["bg_overlay"],
                                 corner_radius=6, width=44, height=44)
        icon_wrap.pack(anchor="w", padx=SPACING["md"], pady=(SPACING["md"], SPACING["xs"]))
        icon_wrap.pack_propagate(False)
        ctk.CTkLabel(icon_wrap, text="📦", font=("Roboto", 20)).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            header, text=p.name,
            font=("Roboto", 14, "bold"), text_color=COLORS["text_primary"],
            anchor="w", wraplength=230, justify="left",
        ).pack(anchor="w", padx=SPACING["md"], pady=(0, 2))

        subtitle_parts = [x for x in (p.brand, p.model) if x]
        if subtitle_parts:
            ctk.CTkLabel(
                header, text="  ·  ".join(subtitle_parts),
                font=("Roboto", 11), text_color=COLORS["text_secondary"], anchor="w",
            ).pack(anchor="w", padx=SPACING["md"], pady=(0, SPACING["xs"]))

        if p.category:
            ctk.CTkLabel(
                header, text=f"  {p.category}  ",
                font=("Roboto", 9, "bold"),
                text_color=COLORS["brand_blue_light"],
                fg_color=COLORS["bg_overlay"],
                corner_radius=4,
            ).pack(anchor="w", padx=SPACING["md"], pady=(0, SPACING["md"]))
        else:
            ctk.CTkFrame(header, height=SPACING["sm"], fg_color="transparent").pack()

        # ── Serial stats ──────────────────────────────────────
        _dp_section(sf, "ΑΠΟΘΕΜΑ")
        stats_row = ctk.CTkFrame(sf, fg_color="transparent")
        stats_row.pack(fill="x", pady=(0, SPACING["xs"]))
        stats_row.columnconfigure(0, weight=1)
        stats_row.columnconfigure(1, weight=1)
        _dp_stat_card(stats_row, st.available, "ΔΙΑΘΕΣΙΜΑ", COLORS["success"], col=0)
        _dp_stat_card(stats_row, st.assigned,  "ΧΡΗΣΙΜΟΠ.",  COLORS["warning"], col=1)

        # ── Prices ───────────────────────────────────────────
        cost = float(p.purchase_price or 0)
        sell = float(p.selling_price or 0)

        _dp_section(sf, "ΤΙΜΕΣ")
        price_row = ctk.CTkFrame(sf, fg_color="transparent")
        price_row.pack(fill="x", pady=(0, SPACING["xs"]))
        price_row.columnconfigure(0, weight=1)
        price_row.columnconfigure(1, weight=1)
        _dp_price_card(price_row, f"€{cost:.2f}", "ΑΓΟΡΑ",   col=0)
        _dp_price_card(price_row, f"€{sell:.2f}", "ΠΩΛΗΣΗ",  col=1)

        if cost > 0 and sell > 0:
            margin = sell - cost
            pct = (margin / cost) * 100
            mc = COLORS["success"] if margin >= 0 else COLORS["danger"]
            sign = "+" if margin >= 0 else ""
            ctk.CTkLabel(
                sf, text=f"Κέρδος  {sign}€{margin:.2f}  ({sign}{pct:.1f}%)",
                font=("Roboto", 10), text_color=mc, anchor="w",
            ).pack(anchor="w", pady=(2, SPACING["xs"]))

        # ── Info ──────────────────────────────────────────────
        if p.sku or p.description:
            _dp_section(sf, "ΠΛΗΡΟΦΟΡΙΕΣ")
            if p.sku:
                _dp_field(sf, "SKU", p.sku)
            if p.description:
                _dp_field(sf, "Περιγραφή", p.description)

        # ── Actions ───────────────────────────────────────────
        self.detail_panel.add_buttons([
            ("Σειριακοί",   "primary", self._view_serials),
            ("Επεξεργασία", "primary", self._edit_product),
        ])
        self.detail_panel.add_buttons([
            ("+ Δώσε σε Πελάτη", "success", self._quick_assign_serial),
        ])
        self.detail_panel.add_buttons([("Διαγραφή", "danger", self._delete_product)])

    # ------------------------------------------------------------------ actions
    def _view_serials(self):
        if not self.selected_product:
            return
        from ui.desktop.serial_modal import SerialModal
        SerialModal(self,
                    product_id=self.selected_product.id,
                    product_name=self.selected_product.name,
                    product_brand=self.selected_product.brand,
                    db_path=self.db_path,
                    on_change_callback=self._load_products).focus()

    def _quick_assign_serial(self):
        """Open QuickAssignFromProductDialog to assign a serial from this product to a customer."""
        if not self.selected_product:
            return
        dialog = QuickAssignFromProductDialog(
            self,
            product_id=self.selected_product.id,
            product_name=self.selected_product.name,
            product_brand=self.selected_product.brand,
            db_path=self.db_path,
            on_success_callback=self._load_products,
        )
        self.wait_window(dialog)

    def _add_product(self):
        self._open_product_form()

    def _edit_product(self):
        if self.selected_product:
            self._open_product_form(self.selected_product)

    def _delete_product(self):
        if not self.selected_product:
            return
        if messagebox.askyesno("Επιβεβαίωση Διαγραφής",
                               f"Διαγραφή '{self.selected_product.name}';\nΑυτή η ενέργεια δεν αναιρείται."):
            ok, msg = self.db_manager.delete_product(self.selected_product.id)
            if ok:
                self.selected_product = None
                self.detail_panel.clear_all()
                self._load_products()
            else:
                messagebox.showerror("Σφάλμα", msg)

    def _open_product_form(self, product: Optional[Product] = None):
        dlg = ctk.CTkToplevel(self)
        dlg.title("Προσθήκη Προϊόντος" if not product else "Επεξεργασία Προϊόντος")
        dlg.geometry("500x600")
        dlg.configure(fg_color=COLORS["bg_surface"])
        dlg.transient(self)
        dlg.grab_set()

        scroll = ctk.CTkScrollableFrame(dlg, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=SPACING["xl"], pady=SPACING["lg"])

        def _field(label, value=""):
            ctk.CTkLabel(scroll, text=label, text_color=COLORS["text_secondary"],
                         font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
            e = ctk.CTkEntry(scroll, fg_color=COLORS["bg_elevated"],
                             border_color=COLORS["border"],
                             text_color=COLORS["text_primary"], height=38)
            e.pack(fill="x")
            if value:
                e.insert(0, str(value))
            return e

        e_name     = _field("Όνομα *",           product.name          if product else "")
        e_brand    = _field("Brand *",            product.brand         if product else "")
        e_model    = _field("Μοντέλο *",          product.model         if product else "")
        e_category = _field("Κατηγορία",          product.category      if product else "")
        e_sku      = _field("SKU",                product.sku           if product else "")
        e_purchase = _field("Τιμή Αγοράς (€)",   product.purchase_price if product else "0")
        e_sale     = _field("Τιμή Πώλησης (€)",  product.selling_price  if product else "0")

        ctk.CTkLabel(scroll, text="Περιγραφή", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        e_desc = ctk.CTkTextbox(scroll, fg_color=COLORS["bg_elevated"],
                                text_color=COLORS["text_primary"],
                                height=80, border_color=COLORS["border"], border_width=2)
        e_desc.pack(fill="x")
        if product and product.description:
            e_desc.insert("1.0", product.description)

        def _save():
            try:
                p = Product(
                    id=product.id if product else None,
                    name=e_name.get().strip(),
                    brand=e_brand.get().strip(),
                    model=e_model.get().strip(),
                    category=e_category.get().strip(),
                    sku=e_sku.get().strip(),
                    purchase_price=float(e_purchase.get() or 0),
                    selling_price=float(e_sale.get() or 0),
                    description=e_desc.get("1.0", "end").strip(),
                    image_path=product.image_path if product else "",
                    stock_quantity=product.stock_quantity if product else 0,
                )
                if product:
                    ok, msg = self.db_manager.update_product(p)
                else:
                    ok, msg, p = self.db_manager.add_product(p)
                if ok:
                    dlg.destroy()
                    self._load_products()
                else:
                    messagebox.showerror("Σφάλμα", msg, parent=dlg)
            except ValueError:
                messagebox.showerror("Σφάλμα", "Μη έγκυρη τιμή στα πεδία τιμής.", parent=dlg)

        btn = ctk.CTkFrame(dlg, fg_color="transparent")
        btn.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        ToolbarButton(btn, text="Αποθήκευση", style="success", command=_save).pack(side="left", fill="x", expand=True, padx=(0, SPACING["sm"]))
        ToolbarButton(btn, text="Άκυρο", style="secondary", command=dlg.destroy).pack(side="left", fill="x", expand=True)

    def _import_csv(self):
        filepath = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv")],
            title="Εισαγωγή Προϊόντων από CSV"
        )
        if not filepath:
            return
        if not messagebox.askyesno(
            "Εισαγωγή CSV",
            f"Εισαγωγή προϊόντων από:\n{filepath}\n\nΤα υπάρχοντα προϊόντα δεν θα αλλαχθούν.\nΣυνέχεια;"
        ):
            return
        imported, skipped, errors = self.db_manager.import_from_csv(filepath)
        summary = f"Εισήχθησαν: {imported}\nΠαραλείφθηκαν: {skipped}"
        if errors:
            summary += "\n\nΣφάλματα:\n" + "\n".join(errors[:10])
            if len(errors) > 10:
                summary += f"\n... και {len(errors)-10} ακόμη"
        messagebox.showinfo("Αποτέλεσμα Εισαγωγής", summary)
        if imported:
            self._load_products()

    def _export_csv(self):
        filepath = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if filepath:
            ok, msg = self.db_manager.export_to_csv(filepath, self.products)
            messagebox.showinfo("Export", msg)


# ============================================================================
# QUICK ASSIGN FROM PRODUCT DIALOG
# ============================================================================

try:
    from utils.serial_history import log_serial_action as _log_serial_action
except Exception as _e:
    import logging as _logging
    _logging.getLogger(__name__).error("serial_history unavailable: %s", _e)
    def _log_serial_action(*_a, **_kw): pass

try:
    from utils.encryption import decrypt as _dec_warehouse
except Exception:
    def _dec_warehouse(x): return x


class QuickAssignFromProductDialog(ctk.CTkToplevel):
    """Assign available serials of a specific product directly to a customer."""

    def __init__(self, parent, product_id: int, product_name: str, product_brand: str,
                 db_path: str, on_success_callback=None):
        super().__init__(parent)
        self.product_id = product_id
        self.product_name = product_name
        self.product_brand = product_brand
        self.db_path = db_path
        self.on_success_callback = on_success_callback

        self._available_serials: list[dict] = []
        self._checked_vars: dict[int, ctk.BooleanVar] = {}
        self._customers: list[dict] = []
        self._filtered_customers: list[dict] = []
        self._selected_customer: dict | None = None
        self._customer_row_frames: list = []

        self.title(f"Δώσε σε Πελάτη — {product_brand} {product_name}")
        self.geometry("1000x680")
        self.configure(fg_color=COLORS["bg_surface"])
        self.transient(parent)
        self.grab_set()
        self.focus()

        self._load_data()
        self._create_ui()

    # ---------------------------------------------------------------- data
    def _load_data(self):
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            # Available serials for this product
            cur.execute(
                "SELECT id, serial_number, color, location FROM serials "
                "WHERE product_id=? AND status='Available' ORDER BY serial_number",
                (self.product_id,)
            )
            self._available_serials = [dict(r) for r in cur.fetchall()]
            # All customers
            cur.execute("SELECT id, name, code FROM customers ORDER BY name")
            for row in cur.fetchall():
                d = dict(row)
                d["name"] = _dec_warehouse(d["name"]) if d.get("name") else ""
                self._customers.append(d)
        self._filtered_customers = list(self._customers)

    # ---------------------------------------------------------------- UI
    def _create_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS["bg_elevated"], height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            text=f"+ Δώσε σε Πελάτη  —  {self.product_brand} {self.product_name}",
            font=("Roboto", 16, "bold"), text_color=COLORS["text_primary"],
        ).pack(side="left", padx=20, pady=14)

        # Two-column body
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=15, pady=10)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # --- Left: available serials ---
        left = ctk.CTkFrame(body, fg_color=COLORS["bg_elevated"], corner_radius=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(left, text="Διαθέσιμοι Σειριακοί",
                     font=("Roboto", 13, "bold"), text_color=COLORS["text_primary"]
                     ).pack(anchor="w", padx=15, pady=(12, 6))

        if not self._available_serials:
            ctk.CTkLabel(left, text="Δεν υπάρχουν διαθέσιμοι\nσειριακοί για αυτό το προϊόν.",
                         font=("Roboto", 12), text_color=COLORS["text_secondary"]
                         ).pack(pady=40)
        else:
            serial_scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
            serial_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
            for s in self._available_serials:
                var = ctk.BooleanVar()
                self._checked_vars[s["id"]] = var
                row = ctk.CTkFrame(serial_scroll, fg_color=COLORS["bg_surface"],
                                   height=40, corner_radius=4)
                row.pack(fill="x", pady=2)
                row.pack_propagate(False)
                ctk.CTkCheckBox(
                    row, text=s["serial_number"], variable=var,
                    font=("Roboto", 12), text_color=COLORS["text_primary"],
                    fg_color=COLORS["brand_blue_light"],
                    hover_color=COLORS["brand_blue"],
                ).place(relx=0.03, rely=0.5, anchor="w")
                if s.get("color"):
                    ctk.CTkLabel(row, text=s["color"], font=("Roboto", 10),
                                 text_color=COLORS["text_secondary"]).place(relx=0.72, rely=0.5, anchor="w")

        # --- Right: customer picker + install details ---
        right = ctk.CTkFrame(body, fg_color=COLORS["bg_elevated"], corner_radius=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ctk.CTkLabel(right, text="Επιλογή Πελάτη",
                     font=("Roboto", 13, "bold"), text_color=COLORS["text_primary"]
                     ).pack(anchor="w", padx=15, pady=(12, 4))

        # Customer search
        self._cust_search_var = ctk.StringVar()
        self._cust_search_var.trace_add("write", lambda *_: self._filter_customers())
        ctk.CTkEntry(
            right, textvariable=self._cust_search_var,
            placeholder_text="Αναζήτηση πελάτη...", height=34,
        ).pack(fill="x", padx=12, pady=(0, 6))

        # Customer list
        self._cust_list = ctk.CTkScrollableFrame(right, fg_color="transparent", height=200)
        self._cust_list.pack(fill="x", padx=10, pady=(0, 8))
        self._render_customers()

        # Separator
        ctk.CTkFrame(right, fg_color=COLORS["border"], height=1).pack(fill="x", padx=12, pady=6)

        # Installation details
        ctk.CTkLabel(right, text="Στοιχεία Εγκατάστασης",
                     font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"]
                     ).pack(anchor="w", padx=15, pady=(4, 4))

        loc_row = ctk.CTkFrame(right, fg_color="transparent")
        loc_row.pack(fill="x", padx=12, pady=2)
        ctk.CTkLabel(loc_row, text="Τοποθεσία:", font=("Roboto", 11),
                     text_color=COLORS["text_secondary"], width=90).pack(side="left")
        self._loc_entry = ctk.CTkEntry(loc_row, height=32)
        self._loc_entry.pack(side="left", fill="x", expand=True)

        date_row = ctk.CTkFrame(right, fg_color="transparent")
        date_row.pack(fill="x", padx=12, pady=2)
        ctk.CTkLabel(date_row, text="Ημ/νία:", font=("Roboto", 11),
                     text_color=COLORS["text_secondary"], width=90).pack(side="left")
        self._date_entry = ctk.CTkEntry(date_row, height=32,
                                        placeholder_text=datetime.now().date().isoformat())
        self._date_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(right, text="Σημειώσεις:", font=("Roboto", 11),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=15, pady=(6, 2))
        self._notes_box = ctk.CTkTextbox(right, height=60, fg_color=COLORS["bg_surface"])
        self._notes_box.pack(fill="x", padx=12, pady=(0, 8))

        # Bottom buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkButton(btn_frame, text="Ακύρωση", width=120, height=38,
                      fg_color=COLORS["border"], hover_color=COLORS["border"],
                      command=self.destroy).pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="+ Δώσε σε Πελάτη", width=180, height=38,
                      fg_color=COLORS["success"], hover_color=COLORS.get("success_hover", "#1b5e20"),
                      font=("Roboto", 13, "bold"),
                      command=self._do_assign).pack(side="right", padx=5)

    def _filter_customers(self):
        term = self._cust_search_var.get().lower()
        self._filtered_customers = [
            c for c in self._customers
            if term in (c.get("name") or "").lower()
            or term in (c.get("code") or "").lower()
        ]
        self._render_customers()

    def _render_customers(self):
        for w in self._cust_list.winfo_children():
            w.destroy()
        self._selected_customer = None
        self._customer_row_frames = []

        for c in self._filtered_customers:
            row = ctk.CTkFrame(self._cust_list, fg_color=COLORS["bg_surface"],
                               height=38, corner_radius=4)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)
            row.bind("<Button-1>", lambda e, cust=c, r=row: self._select_customer(cust, r))
            row.configure(cursor="hand2")
            ctk.CTkLabel(row, text=c.get("name", ""), font=("Roboto", 11, "bold"),
                         text_color=COLORS["text_primary"], anchor="w"
                         ).place(relx=0.03, rely=0.5, anchor="w")
            if c.get("code"):
                ctk.CTkLabel(row, text=f"[{c['code']}]", font=("Roboto", 9),
                             text_color=COLORS["text_secondary"]
                             ).place(relx=0.72, rely=0.5, anchor="w")
            self._customer_row_frames.append((row, c))

    def _select_customer(self, customer: dict, selected_row):
        self._selected_customer = customer
        for row, _ in self._customer_row_frames:
            row.configure(fg_color=COLORS["bg_surface"])
        selected_row.configure(fg_color=COLORS["brand_blue"])

    # ---------------------------------------------------------------- assign
    def _do_assign(self):
        selected_ids = [sid for sid, var in self._checked_vars.items() if var.get()]
        if not selected_ids:
            messagebox.showerror("Σφάλμα", "Επιλέξτε τουλάχιστον έναν σειριακό.", parent=self)
            return
        if not self._selected_customer:
            messagebox.showerror("Σφάλμα", "Επιλέξτε πελάτη.", parent=self)
            return

        location = self._loc_entry.get().strip()
        installation_date = self._date_entry.get().strip() or datetime.now().date().isoformat()
        notes = self._notes_box.get("1.0", "end-1c").strip()
        now = datetime.now().isoformat()
        to_id = self._selected_customer["id"]
        to_name = self._selected_customer.get("name", "")

        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                for sid in selected_ids:
                    cursor.execute("""
                        UPDATE serials
                        SET status='Assigned', customer_id=?,
                            installation_date=?, location=?, notes=?, updated_at=?
                        WHERE id=?
                    """, (to_id, installation_date, location, notes, now, sid))
                    _log_serial_action(cursor, sid, "Ανάθεση",
                                       from_status="Available", to_status="Assigned",
                                       to_customer_id=to_id,
                                       location=location, notes=notes)
                conn.commit()

            messagebox.showinfo(
                "Επιτυχία",
                f"{len(selected_ids)} σειριακοί ανατέθηκαν στον {to_name}.",
                parent=self,
            )
            if self.on_success_callback:
                self.on_success_callback()
            self.destroy()
        except Exception as e:
            messagebox.showerror("Σφάλμα", str(e), parent=self)
