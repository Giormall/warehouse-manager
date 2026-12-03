"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    QUOTATION MODAL - COMPLETE IMPLEMENTATION                 ║
║                    Warehouse Manager - v2.0.0                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

Professional quotation creation/edit modal with:
- Customer selection
- Product search and selection
- Color options (Λευκό, Μαύρο, Universal)
- Unit price and quantity
- Editable description
- Total amount calculation
- Edit existing quotations

AUTHOR: Georgios Mallousis
DATE: November 2024
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional, List, Dict, Callable
import sqlite3
from utils.db import get_conn
from datetime import datetime
from pathlib import Path
import json
from ui.desktop.icons import ICONS

# ============================================================================
# COLORS (App Theme)
# ============================================================================

COLORS = {
    "bg_primary": "#0a1929",
    "bg_secondary": "#132f4c",
    "bg_modal": "#0f2537",
    "bg_tertiary": "#1a2f45",
    "bg_card": "#1a2f45",
    "bg_hover": "#1e3a52",
    "accent": "#0288d1",
    "accent_hover": "#0277bd",
    "accent_blue": "#0288d1",
    "accent_green": "#2e7d32",
    "text_primary": "#ffffff",
    "text_secondary": "#b2bac2",
    "border": "#1e3a52",
    "success": "#4caf50",
    "error": "#d32f2f",
    "warning": "#ff9800",
}

COLOR_OPTIONS = ["Λευκό", "Μαύρο", "Universal"]


# ============================================================================
# SELECTED PRODUCT FRAME
# ============================================================================

class SelectedProductFrame(ctk.CTkFrame):
    """Frame for a selected product with quantity, colors, price, description"""

    def __init__(self, parent, product: Dict, on_remove: Callable, on_change: Callable, **kwargs):
        super().__init__(parent, **kwargs)

        self.product = product
        self.on_remove = on_remove
        self.on_change = on_change

        self.configure(
            fg_color=COLORS["bg_tertiary"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"]
        )

        self._create_ui()

    def _create_ui(self):
        """Create the product item UI"""
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="x", padx=12, pady=10)

        # === ROW 1: Product name + Remove button ===
        row1 = ctk.CTkFrame(main, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 8))

        product_name = f"{self.product.get('brand', '')} - {self.product.get('name', '')} ({self.product.get('model', '')})"
        ctk.CTkLabel(
            row1,
            text=product_name,
            font=("Roboto", 13, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w"
        ).pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            row1,
            text="",
            width=30,
            height=30,
            fg_color=COLORS["error"],
            hover_color="#b71c1c",
            font=("Roboto", 12, "bold"),
            command=lambda: self.on_remove(self)
        ).pack(side="right")

        # === ROW 2: Quantity + Colors ===
        row2 = ctk.CTkFrame(main, fg_color="transparent")
        row2.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(row2, text="Ποσότητα:", font=("Roboto", 11), text_color=COLORS["text_secondary"]).pack(side="left",
                                                                                                            padx=(0, 5))

        self.quantity_var = ctk.StringVar(value="1")
        self.quantity_entry = ctk.CTkEntry(row2, textvariable=self.quantity_var, width=60, height=32,
                                           fg_color=COLORS["bg_modal"], border_color=COLORS["border"],
                                           font=("Roboto", 11))
        self.quantity_entry.pack(side="left", padx=(0, 15))
        self.quantity_entry.bind('<KeyRelease>', lambda e: self.on_change())

        ctk.CTkLabel(row2, text="Χρώματα:", font=("Roboto", 11), text_color=COLORS["text_secondary"]).pack(side="left",
                                                                                                           padx=(0, 5))

        # Λευκό
        ctk.CTkLabel(row2, text="Λευκό:", font=("Roboto", 10), text_color=COLORS["text_secondary"]).pack(side="left",
                                                                                                         padx=(5, 2))
        self.white_var = ctk.StringVar(value="0")
        ctk.CTkEntry(row2, textvariable=self.white_var, width=45, height=28, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 10)).pack(side="left", padx=(0, 8))

        # Μαύρο
        ctk.CTkLabel(row2, text="Μαύρο:", font=("Roboto", 10), text_color=COLORS["text_secondary"]).pack(side="left",
                                                                                                         padx=(0, 2))
        self.black_var = ctk.StringVar(value="0")
        ctk.CTkEntry(row2, textvariable=self.black_var, width=45, height=28, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 10)).pack(side="left", padx=(0, 8))

        # Universal
        ctk.CTkLabel(row2, text="Universal:", font=("Roboto", 10), text_color=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 2))
        self.universal_var = ctk.StringVar(value="0")
        ctk.CTkEntry(row2, textvariable=self.universal_var, width=45, height=28, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 10)).pack(side="left")

        # === ROW 3: Unit Price ===
        row3 = ctk.CTkFrame(main, fg_color="transparent")
        row3.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(row3, text="Τιμή Μονάδος (€):", font=("Roboto", 11), text_color=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 5))

        self.price_var = ctk.StringVar(value="")
        self.price_entry = ctk.CTkEntry(row3, textvariable=self.price_var, width=100, height=32,
                                        fg_color=COLORS["bg_modal"], border_color=COLORS["border"], font=("Roboto", 11),
                                        placeholder_text="Προαιρετικό")
        self.price_entry.pack(side="left")
        self.price_entry.bind('<KeyRelease>', lambda e: self.on_change())

        # === ROW 4: Description (editable) ===
        row4 = ctk.CTkFrame(main, fg_color="transparent")
        row4.pack(fill="x")

        ctk.CTkLabel(row4, text="Περιγραφή:", font=("Roboto", 11), text_color=COLORS["text_secondary"],
                     anchor="nw").pack(anchor="w", pady=(0, 3))

        self.description_text = ctk.CTkTextbox(row4, height=60, fg_color=COLORS["bg_modal"],
                                               border_color=COLORS["border"], border_width=1, font=("Roboto", 10))
        self.description_text.pack(fill="x")

        if self.product.get('description'):
            self.description_text.insert("1.0", self.product['description'])

    def get_data(self) -> Dict:
        """Get product data for saving"""
        try:
            quantity = int(self.quantity_var.get()) if self.quantity_var.get() else 1
        except:
            quantity = 1

        try:
            unit_price = float(self.price_var.get()) if self.price_var.get() else None
        except:
            unit_price = None

        colors = {}
        try:
            white = int(self.white_var.get()) if self.white_var.get() else 0
            if white > 0:
                colors["Λευκό"] = white
        except:
            pass

        try:
            black = int(self.black_var.get()) if self.black_var.get() else 0
            if black > 0:
                colors["Μαύρο"] = black
        except:
            pass

        try:
            universal = int(self.universal_var.get()) if self.universal_var.get() else 0
            if universal > 0:
                colors["Universal"] = universal
        except:
            pass

        line_total = None
        if unit_price is not None:
            line_total = unit_price * quantity

        return {
            'product_id': self.product['id'],
            'product_code': self.product.get('model', ''),
            'product_name': self.product.get('name', ''),
            'description': self.description_text.get("1.0", "end-1c").strip(),
            'quantity': quantity,
            'colors': colors,
            'unit_price': unit_price,
            'line_total': line_total,
            'image_path': self.product.get('image_path', '')
        }


# ============================================================================
# QUOTATION CREATION/EDIT MODAL
# ============================================================================

class QuotationModal(ctk.CTkToplevel):
    """Modal for creating/editing quotations"""

    def __init__(self, parent, db_path: str, on_success: Optional[Callable] = None,
                 edit_quotation_id: Optional[int] = None):
        super().__init__(parent)

        self.db_path = db_path
        self.on_success = on_success
        self.edit_quotation_id = edit_quotation_id
        self.result = None

        self.customers = []
        self.products = []
        self.selected_product_frames: List[SelectedProductFrame] = []

        self.title("Δημιουργία Προσφοράς" if not edit_quotation_id else "Επεξεργασία Προσφοράς")
        self.geometry("1100x800")
        self.configure(fg_color=COLORS["bg_primary"])
        self.resizable(True, True)

        self.transient(parent)
        self.grab_set()

        self._create_ui()
        self._load_customers()
        self._load_products()

        if edit_quotation_id:
            self._load_existing_quotation(edit_quotation_id)
        else:
            self._auto_fill_quote_number()

        self._center_on_parent(parent)
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    def _auto_fill_quote_number(self):
        """Suggest the next sequential quote number for new quotations."""
        import re
        try:
            with get_conn(self.db_path) as conn:
                last_row = conn.execute(
                    "SELECT quote_number FROM quotations ORDER BY id DESC LIMIT 1"
                ).fetchone()
                count = conn.execute("SELECT COUNT(*) FROM quotations").fetchone()[0]
            year = datetime.now().strftime('%y')
            if last_row:
                m = re.match(r'^(\d+)', last_row[0])
                if m:
                    self.quote_number_var.set(f"{int(m.group(1)) + 1}/{year}")
                    return
            self.quote_number_var.set(f"{count + 1}/{year}")
        except Exception:
            pass

    def _center_on_parent(self, parent):
        """Center dialog on parent window"""
        self.update_idletasks()
        parent_x = parent.winfo_rootx()
        parent_y = parent.winfo_rooty()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        dialog_width = self.winfo_width()
        dialog_height = self.winfo_height()
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        self.geometry(f"+{x}+{y}")

    def _create_ui(self):
        """Create the modal UI"""
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.pack(fill="both", expand=True, padx=20, pady=20)

        # === HEADER ===
        header = ctk.CTkFrame(main_container, fg_color="transparent")
        header.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(
            header,
            text=f"{ICONS['clipboard']}  Νέα Προσφορά" if not self.edit_quotation_id else f"{ICONS['edit']}  Επεξεργασία Προσφοράς",
            font=("Roboto", 24, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(side="left")

        # === CONTENT: LEFT + RIGHT PANELS ===
        content = ctk.CTkFrame(main_container, fg_color="transparent")
        content.pack(fill="both", expand=True)

        # === LEFT PANEL: Form fields ===
        left_panel = ctk.CTkFrame(content, fg_color=COLORS["bg_secondary"], corner_radius=10, width=450)
        left_panel.pack(side="left", fill="y", padx=(0, 10))
        left_panel.pack_propagate(False)

        left_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        left_scroll.pack(fill="both", expand=True, padx=15, pady=15)

        # Αριθμός Πρωτοκόλλου
        ctk.CTkLabel(left_scroll, text="Αριθμός Πρωτοκόλλου *", font=("Roboto", 12, "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", pady=(0, 5))
        self.quote_number_var = ctk.StringVar()
        ctk.CTkEntry(left_scroll, textvariable=self.quote_number_var, height=38, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 12), placeholder_text="π.χ. 2510/κ'/25").pack(
            fill="x", pady=(0, 12))

        # Πελάτης
        ctk.CTkLabel(left_scroll, text="Πελάτης *", font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x", pady=(0, 5))
        self.customer_var = ctk.StringVar(value="Επιλέξτε πελάτη...")
        self.customer_dropdown = ctk.CTkComboBox(left_scroll, variable=self.customer_var, values=[], height=38,
                                                 fg_color=COLORS["bg_modal"], border_color=COLORS["border"],
                                                 button_color=COLORS["accent"],
                                                 button_hover_color=COLORS["accent_hover"],
                                                 dropdown_fg_color=COLORS["bg_secondary"], font=("Roboto", 12))
        self.customer_dropdown.pack(fill="x", pady=(0, 12))

        # Υπόψη
        ctk.CTkLabel(left_scroll, text="Υπόψη", font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x", pady=(0, 5))
        self.attention_var = ctk.StringVar()
        ctk.CTkEntry(left_scroll, textvariable=self.attention_var, height=38, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 12), placeholder_text="π.χ. Υπόψη κ. Κώστα").pack(
            fill="x", pady=(0, 12))

        # Θέμα
        ctk.CTkLabel(left_scroll, text="Θέμα", font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x", pady=(0, 5))
        self.subject_var = ctk.StringVar()
        ctk.CTkEntry(left_scroll, textvariable=self.subject_var, height=38, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 12),
                     placeholder_text="π.χ. Προσφορά IP συστήματος").pack(fill="x", pady=(0, 12))

        # Κάλυψη
        ctk.CTkLabel(left_scroll, text="Κάλυψη", font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x", pady=(0, 5))
        self.coverage_var = ctk.StringVar()
        ctk.CTkEntry(left_scroll, textvariable=self.coverage_var, height=38, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 12),
                     placeholder_text="π.χ. Εξωτερική/Εσωτερική").pack(fill="x", pady=(0, 12))

        # Απαιτήσεις συστήματος
        ctk.CTkLabel(left_scroll, text="Απαιτήσεις Συστήματος", font=("Roboto", 12, "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", pady=(0, 5))
        self.requirements_text = ctk.CTkTextbox(left_scroll, height=80, fg_color=COLORS["bg_modal"],
                                                border_color=COLORS["border"], border_width=1, font=("Roboto", 11))
        self.requirements_text.pack(fill="x", pady=(0, 12))

        # Σημειώσεις
        ctk.CTkLabel(left_scroll, text="Σημειώσεις", font=("Roboto", 12, "bold"), text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x", pady=(0, 5))
        self.notes_text = ctk.CTkTextbox(left_scroll, height=60, fg_color=COLORS["bg_modal"],
                                         border_color=COLORS["border"], border_width=1, font=("Roboto", 11))
        self.notes_text.pack(fill="x", pady=(0, 12))

        # KLS Visibility checkbox
        kls_frame = ctk.CTkFrame(left_scroll, fg_color=COLORS["bg_tertiary"], corner_radius=8)
        kls_frame.pack(fill="x", pady=(0, 12))
        
        kls_inner = ctk.CTkFrame(kls_frame, fg_color="transparent")
        kls_inner.pack(fill="x", padx=12, pady=10)
        
        self.kls_visible_var = ctk.BooleanVar(value=False)
        self.kls_checkbox = ctk.CTkCheckBox(
            kls_inner,
            text="",
            variable=self.kls_visible_var,
            width=24,
            height=24,
            checkbox_width=24,
            checkbox_height=24,
            fg_color=COLORS["warning"],
            hover_color="#f57c00"
        )
        self.kls_checkbox.pack(side="left")
        
        kls_label_frame = ctk.CTkFrame(kls_inner, fg_color="transparent")
        kls_label_frame.pack(side="left", padx=(10, 0), fill="x", expand=True)
        
        ctk.CTkLabel(
            kls_label_frame,
            text=" Ορατή στο ΚΛΣ",
            font=("Roboto", 13, "bold"),
            text_color=COLORS["warning"]
        ).pack(anchor="w")
        
        ctk.CTkLabel(
            kls_label_frame,
            text="Η προσφορά θα είναι ορατή στο Κέντρο Λήψης Σημάτων",
            font=("Roboto", 10),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w")

        # Γενικό Σύνολο
        ctk.CTkLabel(left_scroll, text="Γενικό Σύνολο (€)", font=("Roboto", 12, "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", pady=(0, 5))
        self.total_var = ctk.StringVar()
        ctk.CTkEntry(left_scroll, textvariable=self.total_var, height=38, fg_color=COLORS["bg_modal"],
                     border_color=COLORS["border"], font=("Roboto", 12),
                     placeholder_text="Προαιρετικό - θα υπολογιστεί αυτόματα").pack(fill="x", pady=(0, 12))

        # === RIGHT PANEL: Products ===
        right_panel = ctk.CTkFrame(content, fg_color=COLORS["bg_secondary"], corner_radius=10)
        right_panel.pack(side="left", fill="both", expand=True)

        # Products header
        products_header = ctk.CTkFrame(right_panel, fg_color="transparent")
        products_header.pack(fill="x", padx=15, pady=(15, 10))

        ctk.CTkLabel(products_header, text=f"{ICONS['package']}  Προϊόντα", font=("Roboto", 16, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")

        self.selected_count_label = ctk.CTkLabel(products_header, text="(0 επιλεγμένα)", font=("Roboto", 12),
                                                 text_color=COLORS["text_secondary"])
        self.selected_count_label.pack(side="left", padx=10)

        # Search + Add bar
        search_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        search_frame.pack(fill="x", padx=15, pady=(0, 10))

        self.product_search_var = ctk.StringVar()
        self.product_search_entry = ctk.CTkEntry(search_frame, textvariable=self.product_search_var, height=40,
                                                 fg_color=COLORS["bg_modal"], border_color=COLORS["border"],
                                                 font=("Roboto", 12), placeholder_text=f"{ICONS['search']}  Αναζήτηση προϊόντων...")
        self.product_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.product_search_entry.bind('<KeyRelease>', lambda e: self._filter_products())

        self.available_products_var = ctk.StringVar(value="Επιλέξτε προϊόν...")
        self.available_products_dropdown = ctk.CTkComboBox(search_frame, variable=self.available_products_var,
                                                           values=[], width=300, height=40, fg_color=COLORS["bg_modal"],
                                                           border_color=COLORS["border"], button_color=COLORS["accent"],
                                                           dropdown_fg_color=COLORS["bg_secondary"],
                                                           font=("Roboto", 11))
        self.available_products_dropdown.pack(side="left", padx=(0, 10))

        ctk.CTkButton(search_frame, text="+ Προσθήκη", width=100, height=40, fg_color=COLORS["accent_green"],
                      hover_color="#1b5e20", font=("Roboto", 12, "bold"), command=self._add_selected_product).pack(
            side="left")

        # Selected products scroll area
        ctk.CTkLabel(right_panel, text="Επιλεγμένα Προϊόντα:", font=("Roboto", 13, "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", padx=15, pady=(10, 5))

        self.selected_products_scroll = ctk.CTkScrollableFrame(right_panel, fg_color="transparent")
        self.selected_products_scroll.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        # === BOTTOM BUTTONS ===
        btn_frame = ctk.CTkFrame(main_container, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(15, 0))

        ctk.CTkButton(btn_frame, text="Ακύρωση", width=150, height=45, fg_color=COLORS["bg_card"],
                      hover_color=COLORS["border"], font=("Roboto", 14), command=self._on_cancel).pack(side="right",
                                                                                                       padx=10)

        ctk.CTkButton(btn_frame, text=f"{ICONS['save']}  Αποθήκευση", width=180, height=45, fg_color=COLORS["accent_green"],
                      hover_color="#1b5e20", font=("Roboto", 14, "bold"), command=self._on_save).pack(side="right")

    def _load_customers(self):
        """Load customers from database"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, code, name, address FROM customers ORDER BY name")
                rows = cursor.fetchall()

                self.customers = []
                customer_names = []

                for row in rows:
                    customer = {'id': row[0], 'code': row[1] or '', 'name': row[2], 'address': row[3] or ''}
                    self.customers.append(customer)
                    display = f"{customer['name']} ({customer['code']})" if customer['code'] else customer['name']
                    customer_names.append(display)

                self.customer_dropdown.configure(values=customer_names)
        except Exception as e:
            print(f"Error loading customers: {e}")

    def _load_products(self):
        """Load products from database"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id, name, brand, model, category, description, image_path FROM products ORDER BY brand, name")
                rows = cursor.fetchall()

                self.products = []
                for row in rows:
                    self.products.append({
                        'id': row[0], 'name': row[1], 'brand': row[2], 'model': row[3],
                        'category': row[4] or '', 'description': row[5] or '', 'image_path': row[6] or ''
                    })

                self._update_products_dropdown()
        except Exception as e:
            print(f"Error loading products: {e}")

    def _update_products_dropdown(self, search_term: str = ""):
        """Update products dropdown based on search"""
        product_names = []
        for product in self.products:
            if search_term:
                searchable = f"{product['name']} {product['brand']} {product['model']} {product['category']}".lower()
                if search_term.lower() not in searchable:
                    continue
            display = f"{product['brand']} - {product['name']} ({product['model']})"
            product_names.append(display)
        self.available_products_dropdown.configure(values=product_names)

    def _filter_products(self):
        """Filter products based on search"""
        self._update_products_dropdown(self.product_search_var.get().strip())

    def _add_selected_product(self):
        """Add selected product to the list"""
        selected = self.available_products_var.get()
        if not selected or selected == "Επιλέξτε προϊόν...":
            return

        for product in self.products:
            display = f"{product['brand']} - {product['name']} ({product['model']})"
            if display == selected:
                # Check if already added
                for frame in self.selected_product_frames:
                    if frame.product['id'] == product['id']:
                        messagebox.showwarning("Προσοχή", "Το προϊόν έχει ήδη προστεθεί.", parent=self)
                        return

                frame = SelectedProductFrame(self.selected_products_scroll, product=product,
                                             on_remove=self._remove_product, on_change=self._update_totals)
                frame.pack(fill="x", pady=5)
                self.selected_product_frames.append(frame)
                self._update_selected_count()
                self.available_products_var.set("Επιλέξτε προϊόν...")
                break

    def _remove_product(self, frame: SelectedProductFrame):
        """Remove product from selected list"""
        frame.destroy()
        self.selected_product_frames.remove(frame)
        self._update_selected_count()

    def _update_selected_count(self):
        """Update selected products count"""
        self.selected_count_label.configure(text=f"({len(self.selected_product_frames)} επιλεγμένα)")

    def _update_totals(self):
        """Update total amount from line totals"""
        total = 0
        for frame in self.selected_product_frames:
            data = frame.get_data()
            if data.get('line_total'):
                total += data['line_total']
        if total > 0:
            self.total_var.set(f"{total:.2f}")

    def _load_existing_quotation(self, quotation_id: int):
        """Load existing quotation for editing"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()

                cursor.execute("SELECT * FROM quotations WHERE id = ?", (quotation_id,))
                q = dict(cursor.fetchone())

                self.quote_number_var.set(q.get('quote_number', ''))
                self.attention_var.set(q.get('attention_to', '') or '')
                self.subject_var.set(q.get('subject', '') or '')
                self.coverage_var.set(q.get('coverage', '') or '')

                if q.get('requirements'):
                    self.requirements_text.insert("1.0", q['requirements'])
                if q.get('notes'):
                    self.notes_text.insert("1.0", q['notes'])
                if q.get('total_amount'):
                    self.total_var.set(str(q['total_amount']))
                
                # Load KLS visibility
                self.kls_visible_var.set(q.get('kls_visible', 0) == 1)

                for c in self.customers:
                    if c['id'] == q.get('customer_id'):
                        display = f"{c['name']} ({c['code']})" if c['code'] else c['name']
                        self.customer_var.set(display)
                        break

                cursor.execute("SELECT * FROM quotation_items WHERE quotation_id = ? ORDER BY sort_order",
                               (quotation_id,))
                items = cursor.fetchall()

                for item in items:
                    item_dict = dict(item)
                    for p in self.products:
                        if p['id'] == item_dict.get('product_id'):
                            product = p.copy()
                            product['description'] = item_dict.get('description', p['description'])

                            frame = SelectedProductFrame(self.selected_products_scroll, product=product,
                                                         on_remove=self._remove_product, on_change=self._update_totals)
                            frame.pack(fill="x", pady=5)

                            frame.quantity_var.set(str(item_dict.get('quantity', 1)))
                            if item_dict.get('unit_price'):
                                frame.price_var.set(str(item_dict['unit_price']))

                            colors = {}
                            if item_dict.get('colors'):
                                try:
                                    colors = json.loads(item_dict['colors'])
                                except:
                                    pass

                            frame.white_var.set(str(colors.get('Λευκό', 0)))
                            frame.black_var.set(str(colors.get('Μαύρο', 0)))
                            frame.universal_var.set(str(colors.get('Universal', 0)))

                            self.selected_product_frames.append(frame)
                            break

                self._update_selected_count()
        except Exception as e:
            print(f"Error loading quotation: {e}")
            import traceback
            traceback.print_exc()

    def _validate_inputs(self) -> bool:
        """Validate user inputs"""
        if not self.quote_number_var.get().strip():
            messagebox.showwarning("Ελλιπή Στοιχεία", "Παρακαλώ εισάγετε αριθμό πρωτοκόλλου.", parent=self)
            return False

        if self.customer_var.get() == "Επιλέξτε πελάτη..." or not self.customers:
            messagebox.showwarning("Ελλιπή Στοιχεία", "Παρακαλώ επιλέξτε πελάτη.", parent=self)
            return False

        if not self.selected_product_frames:
            messagebox.showwarning("Ελλιπή Στοιχεία", "Παρακαλώ επιλέξτε τουλάχιστον ένα προϊόν.", parent=self)
            return False

        return True

    def _on_save(self):
        """Save quotation"""
        if not self._validate_inputs():
            return

        try:
            customer_text = self.customer_var.get()
            customer_id = None
            customer_name = None

            for c in self.customers:
                display = f"{c['name']} ({c['code']})" if c['code'] else c['name']
                if display == customer_text:
                    customer_id = c['id']
                    customer_name = c['name']
                    break

            if not customer_id:
                raise Exception("Πελάτης δεν βρέθηκε")

            total_amount = None
            if self.total_var.get().strip():
                try:
                    total_amount = float(self.total_var.get().strip())
                except:
                    pass

            products_data = [frame.get_data() for frame in self.selected_product_frames]
            now = datetime.now().isoformat()
            today = datetime.now().strftime('%Y-%m-%d')

            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                self._ensure_tables_exist(cursor)

                # Get KLS visibility
                kls_visible = 1 if self.kls_visible_var.get() else 0
                
                if self.edit_quotation_id:
                    cursor.execute("""
                        UPDATE quotations SET
                            quote_number = ?, customer_id = ?, customer_name = ?, attention_to = ?,
                            subject = ?, coverage = ?, requirements = ?, notes = ?, total_amount = ?, 
                            kls_visible = ?, updated_at = ?
                        WHERE id = ?
                    """, (
                        self.quote_number_var.get().strip(), customer_id, customer_name,
                        self.attention_var.get().strip(), self.subject_var.get().strip(),
                        self.coverage_var.get().strip(), self.requirements_text.get("1.0", "end-1c").strip(),
                        self.notes_text.get("1.0", "end-1c").strip(), total_amount, kls_visible, now, 
                        self.edit_quotation_id
                    ))
                    quotation_id = self.edit_quotation_id
                    cursor.execute("DELETE FROM quotation_items WHERE quotation_id = ?", (quotation_id,))
                else:
                    cursor.execute("""
                        INSERT INTO quotations (
                            quote_number, customer_id, customer_name, attention_to, subject, coverage,
                            requirements, date, notes, total_amount, kls_visible, status, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                    """, (
                        self.quote_number_var.get().strip(), customer_id, customer_name,
                        self.attention_var.get().strip(), self.subject_var.get().strip(),
                        self.coverage_var.get().strip(), self.requirements_text.get("1.0", "end-1c").strip(),
                        today, self.notes_text.get("1.0", "end-1c").strip(), total_amount, kls_visible, now, now
                    ))
                    quotation_id = cursor.lastrowid

                for i, item in enumerate(products_data):
                    cursor.execute("""
                        INSERT INTO quotation_items (
                            quotation_id, product_id, product_code, product_name, description,
                            quantity, colors, unit_price, line_total, image_path, sort_order, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        quotation_id, item['product_id'], item['product_code'], item['product_name'],
                        item['description'], item['quantity'],
                        json.dumps(item['colors']) if item['colors'] else None,
                        item['unit_price'], item['line_total'], item['image_path'], i, now
                    ))

                conn.commit()

            messagebox.showinfo("Επιτυχία", f"Η προσφορά {self.quote_number_var.get()} αποθηκεύτηκε επιτυχώς!",
                                parent=self)
            self.result = quotation_id

            if self.on_success:
                self.on_success()

            self.destroy()

        except Exception as e:
            print(f"Error saving quotation: {e}")
            import traceback
            traceback.print_exc()
            messagebox.showerror("Σφάλμα", f"Αποτυχία αποθήκευσης: {e}", parent=self)

    def _ensure_tables_exist(self, cursor):
        """Ensure quotations tables exist with all columns"""
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quote_number TEXT NOT NULL,
                customer_id INTEGER,
                customer_name TEXT,
                attention_to TEXT,
                subject TEXT,
                coverage TEXT,
                requirements TEXT,
                date TEXT,
                notes TEXT,
                total_amount REAL,
                status TEXT DEFAULT 'active',
                pdf_path TEXT,
                created_at TEXT,
                updated_at TEXT,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quotation_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quotation_id INTEGER NOT NULL,
                product_id INTEGER,
                product_code TEXT,
                product_name TEXT,
                description TEXT,
                quantity INTEGER DEFAULT 1,
                colors TEXT,
                unit_price REAL,
                line_total REAL,
                image_path TEXT,
                sort_order INTEGER DEFAULT 0,
                created_at TEXT,
                FOREIGN KEY (quotation_id) REFERENCES quotations(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        # Add missing columns
        for col in ['attention_to', 'subject', 'coverage', 'requirements', 'total_amount']:
            try:
                cursor.execute(f"ALTER TABLE quotations ADD COLUMN {col} TEXT")
            except:
                pass
        
        # Add kls_visible column
        try:
            cursor.execute("ALTER TABLE quotations ADD COLUMN kls_visible INTEGER DEFAULT 0")
        except:
            pass

        for col in ['colors', 'unit_price', 'line_total', 'image_path']:
            try:
                cursor.execute(f"ALTER TABLE quotation_items ADD COLUMN {col} TEXT")
            except:
                pass

    def _on_cancel(self):
        """Handle cancel"""
        self.result = None
        self.destroy()

    def get_result(self) -> Optional[int]:
        """Get quotation ID if created"""
        self.wait_window()
        return self.result


# ============================================================================
# UTILITY FUNCTION
# ============================================================================

def open_quotation_modal(parent, db_path: str, on_success: Optional[Callable] = None,
                         edit_quotation_id: Optional[int] = None) -> Optional[int]:
    """Open quotation creation/edit modal"""
    modal = QuotationModal(parent, db_path, on_success, edit_quotation_id)
    return modal.get_result()
