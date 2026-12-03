"""
Supplier History Modal — Warehouse Manager
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional, List, Dict
from utils.db import get_conn
from datetime import datetime
from ui.desktop.icons import ICONS
from ui.desktop.theme import COLORS as _TC

# ── Theme alias (maps local keys → theme tokens) ──────────────────────────────
COLORS = {
    "bg_primary":        _TC["bg_base"],
    "bg_secondary":      _TC["bg_surface"],
    "bg_modal":          _TC["bg_elevated"],
    "bg_elevated":       _TC["bg_overlay"],
    "accent":            _TC["brand_blue"],
    "accent_hover":      "#1f6baa",
    "accent_blue":       _TC["brand_blue_light"],
    "accent_blue_hover": "#1a77c0",
    "text_primary":      _TC["text_primary"],
    "text_secondary":    _TC["text_secondary"],
    "border":            _TC["border"],
    "success":           _TC["success"],
    "error":             _TC["danger"],
    "warning":           _TC["warning"],
}

_AVATAR_COLORS = ["#1a5a96", "#16a34a", "#d97706", "#7c3aed", "#0e7490", "#b91c1c"]


# ── StatsCard (top-accent-bar pattern) ────────────────────────────────────────
class StatsCard(ctk.CTkFrame):
    def __init__(self, parent, label: str, value: str, color: str, **kw):
        super().__init__(parent, fg_color=COLORS["bg_modal"],
                         corner_radius=8, border_width=1,
                         border_color=COLORS["border"], **kw)
        # 3 px color stripe at the top
        ctk.CTkFrame(self, fg_color=color, height=3, corner_radius=0).pack(fill="x")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=8)
        self.value_label = ctk.CTkLabel(body, text=value,
                                        font=("Roboto", 26, "bold"),
                                        text_color=color)
        self.value_label.pack()
        ctk.CTkLabel(body, text=label, font=("Roboto", 11),
                     text_color=COLORS["text_secondary"]).pack()

    def update_value(self, v: str):
        self.value_label.configure(text=v)


# ── Modal ──────────────────────────────────────────────────────────────────────
class SupplierHistoryModal(ctk.CTkToplevel):

    def __init__(self, parent, supplier_id: int, supplier_name: str,
                 db_path: str = "warehouse.db"):
        super().__init__(parent)
        self.supplier_id   = supplier_id
        self.supplier_name = supplier_name
        self.db_path       = db_path
        self.products: List[Dict] = []
        self.serials:  List[Dict] = []
        self._active_tab = "products"

        self.title(f"Προμηθευτής: {supplier_name}")
        self.geometry("1200x780")
        self.minsize(1000, 600)
        self.configure(fg_color=COLORS["bg_primary"])
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda e: self.destroy())

        self._create_ui()
        self._load_data()

    # ── UI assembly ────────────────────────────────────────────────────────────
    def _create_ui(self):
        info = self._get_supplier_info()

        # ── HEADER ────────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], height=88)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        hdr_inner = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_inner.pack(fill="both", expand=True, padx=20, pady=12)

        # Avatar
        av_color = _AVATAR_COLORS[hash(self.supplier_name) % len(_AVATAR_COLORS)]
        av = ctk.CTkFrame(hdr_inner, fg_color=av_color,
                          width=52, height=52, corner_radius=26)
        av.pack(side="left")
        av.pack_propagate(False)
        ctk.CTkLabel(av,
                     text=(self.supplier_name[0].upper() if self.supplier_name else "?"),
                     font=("Roboto", 22, "bold"),
                     text_color="#ffffff").place(relx=0.5, rely=0.5, anchor="center")

        # Name + status
        name_col = ctk.CTkFrame(hdr_inner, fg_color="transparent")
        name_col.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(name_col, text=self.supplier_name,
                     font=("Roboto", 18, "bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w")
        status = info.get("status", "Ενεργός")
        st_bg  = COLORS["success"] if status == "Ενεργός" else COLORS["error"]
        ctk.CTkLabel(name_col, text=f"  {status}  ",
                     font=("Roboto", 10, "bold"),
                     fg_color=st_bg, text_color="#ffffff",
                     corner_radius=10).pack(anchor="w", pady=(3, 0))

        # Info chips (right side)
        chips = ctk.CTkFrame(hdr_inner, fg_color="transparent")
        chips.pack(side="left", padx=(20, 0), fill="x", expand=True)
        chip_defs = [
            ("👤", info.get("contact_person") or "—"),
            ("📞", info.get("phone")          or "—"),
            ("✉",  info.get("email")          or "—"),
            ("📍", info.get("address")        or "—"),
        ]
        for icon, val in chip_defs:
            self._make_chip(chips, icon, val)

        # Esc hint
        ctk.CTkLabel(hdr_inner, text="Esc για κλείσιμο",
                     font=("Roboto", 10),
                     text_color=COLORS["text_secondary"]).pack(side="right", anchor="ne")

        # 1 px separator
        ctk.CTkFrame(self, fg_color=COLORS["border"], height=1).pack(fill="x")

        # ── STATS ROW ─────────────────────────────────────────────────────────
        stats_wrap = ctk.CTkFrame(self, fg_color="transparent")
        stats_wrap.pack(fill="x", padx=20, pady=(12, 0))
        for i in range(4):
            stats_wrap.grid_columnconfigure(i, weight=1)

        self.products_card  = StatsCard(stats_wrap, "Προϊόντα",   "0",  COLORS["text_primary"])
        self.serials_card   = StatsCard(stats_wrap, "Σειριακοί",  "0",  COLORS["accent_blue"])
        self.categories_card= StatsCard(stats_wrap, "Κατηγορίες", "0",  COLORS["warning"])
        self.spent_card     = StatsCard(stats_wrap, "Δαπάνες",    "€0", COLORS["success"])
        for i, card in enumerate([self.products_card, self.serials_card,
                                   self.categories_card, self.spent_card]):
            card.grid(row=0, column=i, sticky="ew",
                      padx=(0 if i == 0 else 6, 0), pady=4)

        # ── TOOLBAR ───────────────────────────────────────────────────────────
        tb_wrap = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=8)
        tb_wrap.pack(fill="x", padx=20, pady=(10, 0))

        tb = ctk.CTkFrame(tb_wrap, fg_color="transparent")
        tb.pack(fill="x", padx=12, pady=8)

        # Search
        self._search_var = ctk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._apply_search())
        search_box = ctk.CTkEntry(tb, textvariable=self._search_var,
                                  placeholder_text="Αναζήτηση...",
                                  fg_color=COLORS["bg_modal"],
                                  border_color=COLORS["border"],
                                  text_color=COLORS["text_primary"],
                                  width=200, height=32)
        search_box.pack(side="left")

        # Tab pills
        pill_frame = ctk.CTkFrame(tb, fg_color="transparent")
        pill_frame.pack(side="left", padx=(12, 0))

        self._pill_products = ctk.CTkButton(
            pill_frame, text="📦 Προϊόντα", width=110, height=30,
            fg_color=COLORS["accent_blue"], hover_color=COLORS["accent_blue_hover"],
            font=("Roboto", 12, "bold"), corner_radius=6,
            command=lambda: self._switch_tab("products"))
        self._pill_products.pack(side="left", padx=(0, 4))

        self._pill_serials = ctk.CTkButton(
            pill_frame, text="🔢 Σειριακοί", width=110, height=30,
            fg_color=COLORS["bg_modal"], hover_color=COLORS["bg_elevated"],
            font=("Roboto", 12), corner_radius=6,
            command=lambda: self._switch_tab("serials"))
        self._pill_serials.pack(side="left", padx=(0, 4))

        self._pill_notes = ctk.CTkButton(
            pill_frame, text="📝 Σημειώσεις", width=110, height=30,
            fg_color=COLORS["bg_modal"], hover_color=COLORS["bg_elevated"],
            font=("Roboto", 12), corner_radius=6,
            command=lambda: self._switch_tab("notes"))
        self._pill_notes.pack(side="left")

        # Right-side action buttons
        right_tb = ctk.CTkFrame(tb, fg_color="transparent")
        right_tb.pack(side="right")

        for label, cmd, w in [
            ("↑ CSV",   self._export_csv,  62),
            ("🖨 Εκτύπωση", self._print_view, 96),
        ]:
            ctk.CTkButton(right_tb, text=label, width=w, height=30,
                          fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                          font=("Roboto", 11), corner_radius=6,
                          command=cmd).pack(side="left", padx=(6, 0))

        # ── TABLE CONTAINER ───────────────────────────────────────────────────
        self.table_container = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"],
                                            corner_radius=8)
        self.table_container.pack(fill="both", expand=True, padx=20, pady=(8, 0))

        # ── FOOTER ────────────────────────────────────────────────────────────
        footer = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], height=36)
        footer.pack(fill="x", padx=20, pady=(4, 12))
        footer.pack_propagate(False)
        self.count_label = ctk.CTkLabel(footer, text="",
                                        font=("Roboto", 11),
                                        text_color=COLORS["text_secondary"])
        self.count_label.pack(side="left", padx=12, pady=8)

    # ── Chip helper ───────────────────────────────────────────────────────────
    def _make_chip(self, parent, icon: str, value: str):
        chip = ctk.CTkFrame(parent, fg_color=COLORS["bg_modal"], corner_radius=5)
        chip.pack(side="left", padx=(0, 6))
        ctk.CTkLabel(chip, text=icon, font=("Roboto", 11),
                     text_color=COLORS["accent_blue"]).pack(side="left", padx=(6, 2), pady=4)
        ctk.CTkLabel(chip, text=value, font=("Roboto", 11),
                     text_color=COLORS["text_primary"]).pack(side="left", padx=(0, 8), pady=4)

    # ── Tab switching ─────────────────────────────────────────────────────────
    def _switch_tab(self, tab: str):
        self._active_tab = tab
        active_fg   = COLORS["accent_blue"]
        active_hov  = COLORS["accent_blue_hover"]
        inactive_fg = COLORS["bg_modal"]
        inactive_hov= COLORS["bg_elevated"]

        self._pill_products.configure(
            fg_color=active_fg   if tab == "products" else inactive_fg,
            hover_color=active_hov if tab == "products" else inactive_hov,
            font=("Roboto", 12, "bold") if tab == "products" else ("Roboto", 12))
        self._pill_serials.configure(
            fg_color=active_fg   if tab == "serials"  else inactive_fg,
            hover_color=active_hov if tab == "serials" else inactive_hov,
            font=("Roboto", 12, "bold") if tab == "serials"  else ("Roboto", 12))
        self._pill_notes.configure(
            fg_color=active_fg   if tab == "notes"    else inactive_fg,
            hover_color=active_hov if tab == "notes"  else inactive_hov,
            font=("Roboto", 12, "bold") if tab == "notes"    else ("Roboto", 12))

        for w in self.table_container.winfo_children():
            w.destroy()

        if tab == "products":
            self._render_products_table()
        elif tab == "serials":
            self._render_serials_table()
        elif tab == "notes":
            self._render_notes_panel()

    # ── Products table ────────────────────────────────────────────────────────
    def _render_products_table(self):
        self._render_table_header(
            [("ΠΡΟΪΟΝ", 0.00, 0.26), ("BRAND", 0.26, 0.14),
             ("ΚΑΤΗΓΟΡΙΑ", 0.40, 0.14), ("ΠΛΗ/ΣΜΟΣ", 0.54, 0.09),
             ("ΤΙΜΗ ΑΓΟΡΑΣ", 0.63, 0.13), ("ΣΥΝΟΛΟ", 0.76, 0.13)])

        term = self._search_var.get().lower()
        rows = [p for p in self.products
                if not term or term in (p.get("product_name") or "").lower()
                             or term in (p.get("brand") or "").lower()]

        self.count_label.configure(
            text=f"Σύνολο: {len(rows)} προϊόντα")

        if not rows:
            self._empty_msg("Δεν βρέθηκαν προϊόντα από αυτόν τον προμηθευτή")
            return

        scroll = ctk.CTkScrollableFrame(self.table_container,
                                         fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        for idx, p in enumerate(rows):
            row_bg = COLORS["bg_modal"] if idx % 2 == 0 else COLORS["bg_elevated"]
            row = ctk.CTkFrame(scroll, fg_color=row_bg, height=44, corner_radius=0)
            row.pack(fill="x", pady=0)
            row.pack_propagate(False)

            # Left accent strip (brand blue)
            ctk.CTkFrame(row, fg_color=COLORS["accent_blue"],
                         width=4, corner_radius=0).place(x=0, y=0, relheight=1.0)

            pname = p.get("product_name") or "—"
            if len(pname) > 30: pname = pname[:29] + "…"
            ctk.CTkLabel(row, text=pname, font=("Roboto", 12, "bold"),
                         text_color=COLORS["text_primary"], anchor="w"
                         ).place(relx=0.00, rely=0.5, anchor="w", relwidth=0.26, x=14)
            ctk.CTkLabel(row, text=p.get("brand") or "—", font=("Roboto", 11),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=0.26, rely=0.5, anchor="w", relwidth=0.14, x=8)
            ctk.CTkLabel(row, text=p.get("category") or "—", font=("Roboto", 11),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=0.40, rely=0.5, anchor="w", relwidth=0.14, x=8)
            ctk.CTkLabel(row, text=str(p.get("serial_count", 0)),
                         font=("Roboto", 12, "bold"),
                         text_color=COLORS["accent_blue"], anchor="w"
                         ).place(relx=0.54, rely=0.5, anchor="w", relwidth=0.09, x=8)
            price = p.get("purchase_price")
            ctk.CTkLabel(row,
                         text=f"€{price:.2f}" if price else "—",
                         font=("Roboto", 11),
                         text_color=COLORS["text_primary"], anchor="w"
                         ).place(relx=0.63, rely=0.5, anchor="w", relwidth=0.13, x=8)
            total = p.get("total_spent")
            ctk.CTkLabel(row,
                         text=f"€{total:.2f}" if total else "—",
                         font=("Roboto", 12, "bold"),
                         text_color=COLORS["success"], anchor="w"
                         ).place(relx=0.76, rely=0.5, anchor="w", relwidth=0.13, x=8)

    # ── Serials table ─────────────────────────────────────────────────────────
    def _render_serials_table(self):
        self._render_table_header(
            [("ΣΕΙΡΙΑΚΟΣ", 0.00, 0.18), ("ΠΡΟΪΟΝ", 0.18, 0.24),
             ("BRAND", 0.42, 0.13), ("ΧΡΩΜΑ", 0.55, 0.09),
             ("ΚΑΤΑΣΤΑΣΗ", 0.64, 0.14), ("ΗΜ/ΝΙΑ ΑΓΟΡΑΣ", 0.78, 0.16)])

        term = self._search_var.get().lower()
        rows = [s for s in self.serials
                if not term or term in (s.get("serial_number") or "").lower()
                             or term in (s.get("product_name") or "").lower()]

        self.count_label.configure(
            text=f"Σύνολο: {len(rows)} σειριακοί")

        if not rows:
            self._empty_msg("Δεν βρέθηκαν σειριακοί από αυτόν τον προμηθευτή")
            return

        scroll = ctk.CTkScrollableFrame(self.table_container,
                                         fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        status_colors = {
            "Available": COLORS["success"],
            "Assigned":  COLORS["accent_blue"],
            "Faulty":    COLORS["error"],
        }

        for idx, s in enumerate(rows):
            row_bg = COLORS["bg_modal"] if idx % 2 == 0 else COLORS["bg_elevated"]
            status = s.get("status", "")
            strip  = status_colors.get(status, COLORS["border"])

            row = ctk.CTkFrame(scroll, fg_color=row_bg, height=44, corner_radius=0)
            row.pack(fill="x", pady=0)
            row.pack_propagate(False)

            ctk.CTkFrame(row, fg_color=strip,
                         width=4, corner_radius=0).place(x=0, y=0, relheight=1.0)

            ctk.CTkLabel(row, text=s.get("serial_number") or "—",
                         font=("Roboto", 12, "bold"),
                         text_color=COLORS["text_primary"], anchor="w"
                         ).place(relx=0.00, rely=0.5, anchor="w", relwidth=0.18, x=14)

            pname = s.get("product_name") or "—"
            if len(pname) > 26: pname = pname[:25] + "…"
            ctk.CTkLabel(row, text=pname, font=("Roboto", 11),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=0.18, rely=0.5, anchor="w", relwidth=0.24, x=8)
            ctk.CTkLabel(row, text=s.get("brand") or "—", font=("Roboto", 11),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=0.42, rely=0.5, anchor="w", relwidth=0.13, x=8)

            cv = s.get("color") or "—"
            if cv == "Black":   badge_bg, badge_fg = "#2a2a2a", "#ffffff"
            elif cv == "White": badge_bg, badge_fg = "#e8e8e8", "#1a1a1a"
            else:               badge_bg, badge_fg = "#3a4a5a", "#c8d8e8"
            ctk.CTkLabel(row, text=cv, font=("Roboto", 9, "bold"),
                         fg_color=badge_bg, text_color=badge_fg,
                         corner_radius=4, width=54, height=20
                         ).place(relx=0.55, rely=0.5, anchor="w", x=8)

            ctk.CTkLabel(row, text=status,
                         font=("Roboto", 11, "bold"),
                         text_color=strip, anchor="w"
                         ).place(relx=0.64, rely=0.5, anchor="w", relwidth=0.14, x=8)

            try:
                date_str = (datetime.fromisoformat(s["purchase_date"]).strftime("%d/%m/%Y")
                            if s.get("purchase_date") else "—")
            except Exception:
                date_str = s.get("purchase_date") or "—"
            ctk.CTkLabel(row, text=date_str, font=("Roboto", 10),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=0.78, rely=0.5, anchor="w", relwidth=0.16, x=8)

    # ── Notes panel ───────────────────────────────────────────────────────────
    def _render_notes_panel(self):
        wrap = ctk.CTkFrame(self.table_container, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=16, pady=12)

        hdr = ctk.CTkFrame(wrap, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(hdr, text="Σημειώσεις Προμηθευτή",
                     font=("Roboto", 14, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        ctk.CTkButton(hdr, text="💾  Αποθήκευση",
                      width=120, height=30,
                      fg_color=COLORS["success"], hover_color="#15803d",
                      font=("Roboto", 12, "bold"),
                      command=self._save_notes).pack(side="right")

        self.notes_textbox = ctk.CTkTextbox(
            wrap, font=("Roboto", 13),
            fg_color=COLORS["bg_modal"],
            border_width=1, border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            wrap="word")
        self.notes_textbox.pack(fill="both", expand=True)
        self._load_notes_into_textbox()
        self.count_label.configure(text="")

    # ── Shared table header renderer ──────────────────────────────────────────
    def _render_table_header(self, columns):
        hdr = ctk.CTkFrame(self.table_container,
                           fg_color=COLORS["bg_elevated"], height=34, corner_radius=0)
        hdr.pack(fill="x", padx=8, pady=(8, 1))
        hdr.pack_propagate(False)
        for text, relx, relwidth in columns:
            ctk.CTkLabel(hdr, text=text, font=("Roboto", 10, "bold"),
                         text_color=COLORS["text_secondary"], anchor="w"
                         ).place(relx=relx, rely=0.5, anchor="w",
                                 relwidth=relwidth, x=14)

    def _empty_msg(self, text: str):
        ctk.CTkLabel(self.table_container, text=text,
                     font=("Roboto", 13),
                     text_color=COLORS["text_secondary"]).pack(expand=True)

    def _apply_search(self):
        self._switch_tab(self._active_tab)

    # ── Data ──────────────────────────────────────────────────────────────────
    def _get_supplier_info(self) -> Dict:
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT name, contact_person, email, phone, address, notes, status "
                    "FROM suppliers WHERE id = ?",
                    (self.supplier_id,))
                row = cursor.fetchone()
                if row:
                    return dict(row)
        except Exception as e:
            print(f"Error getting supplier info: {e}")
        return {"name": self.supplier_name, "contact_person": "—",
                "email": "—", "phone": "—", "address": "—", "status": "Ενεργός"}

    def _load_data(self):
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT p.id, p.name as product_name, p.brand, p.category,
                           p.purchase_price,
                           COUNT(s.id) as serial_count,
                           (COUNT(s.id) * COALESCE(p.purchase_price, 0)) as total_spent
                    FROM products p
                    LEFT JOIN serials s ON s.product_id = p.id AND s.supplier_id = ?
                    WHERE EXISTS (SELECT 1 FROM serials
                                  WHERE product_id = p.id AND supplier_id = ?)
                    GROUP BY p.id ORDER BY p.name
                """, (self.supplier_id, self.supplier_id))
                self.products = [dict(r) for r in cursor.fetchall()]

                cursor.execute("""
                    SELECT s.serial_number, p.name as product_name, p.brand,
                           s.color, s.status, s.purchase_date, p.purchase_price
                    FROM serials s
                    LEFT JOIN products p ON s.product_id = p.id
                    WHERE s.supplier_id = ?
                    ORDER BY s.purchase_date DESC
                """, (self.supplier_id,))
                self.serials = [dict(r) for r in cursor.fetchall()]

            self._update_stats()
            self._switch_tab("products")

        except Exception as e:
            print(f"Error loading data: {e}")
            messagebox.showerror("Σφάλμα", f"Αποτυχία φόρτωσης: {e}", parent=self)

    def _load_notes_into_textbox(self):
        info = self._get_supplier_info()
        notes = info.get("notes") or ""
        self.notes_textbox.delete("1.0", "end")
        if notes:
            self.notes_textbox.insert("1.0", notes)

    def _save_notes(self):
        notes = self.notes_textbox.get("1.0", "end-1c").strip()
        try:
            with get_conn(self.db_path) as conn:
                conn.execute(
                    "UPDATE suppliers SET notes=?, updated_at=? WHERE id=?",
                    (notes, datetime.now().isoformat(), self.supplier_id))
                conn.commit()
            messagebox.showinfo("Επιτυχία", "Οι σημειώσεις αποθηκεύτηκαν!", parent=self)
        except Exception as e:
            messagebox.showerror("Σφάλμα", f"Αποτυχία: {e}", parent=self)

    def _update_stats(self):
        n_products   = len(self.products)
        n_serials    = sum(p.get("serial_count", 0) for p in self.products)
        n_categories = len({p.get("category") for p in self.products if p.get("category")})
        total_spent  = sum(p.get("total_spent") or 0 for p in self.products)
        self.products_card.update_value(str(n_products))
        self.serials_card.update_value(str(n_serials))
        self.categories_card.update_value(str(n_categories))
        self.spent_card.update_value(f"€{total_spent:,.0f}")

    def _export_csv(self):
        from tkinter import filedialog
        import csv
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["Serial", "Προϊόν", "Brand", "Χρώμα", "Κατάσταση", "Ημ/νία Αγοράς"])
                for s in self.serials:
                    try:
                        d = datetime.fromisoformat(s.get("purchase_date", "")).strftime("%d/%m/%Y")
                    except Exception:
                        d = s.get("purchase_date") or "—"
                    w.writerow([s.get("serial_number"), s.get("product_name"),
                                s.get("brand"), s.get("color"), s.get("status"), d])
            messagebox.showinfo("CSV", f"Εξήχθησαν {len(self.serials)} σειριακοί.", parent=self)
        except Exception as e:
            messagebox.showerror("Σφάλμα", str(e), parent=self)

    def _print_view(self):
        messagebox.showinfo("Εκτύπωση", "Η εκτύπωση δεν είναι διαθέσιμη.", parent=self)


# ── Convenience opener ─────────────────────────────────────────────────────────
def open_supplier_history_modal(parent, supplier_id: int, supplier_name: str,
                                db_path: str = "warehouse.db"):
    return SupplierHistoryModal(parent, supplier_id, supplier_name, db_path)
