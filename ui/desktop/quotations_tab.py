# ui/desktop/quotations_tab.py
"""
Quotations Tab for Warehouse Manager — Quotation management
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import Optional, List, Dict, Tuple
import sqlite3
from pathlib import Path
from utils.db import get_conn
from datetime import datetime
import csv

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES, DETAIL_PANEL_WIDTH
from ui.desktop.components import DataTable, DetailPanel, StatusBadge, SearchBar, ToolbarButton, StatCard


def _qdp_section(parent, label: str):
    hdr = ctk.CTkFrame(parent, fg_color="transparent")
    hdr.pack(fill="x", pady=(12, 4))
    ctk.CTkLabel(hdr, text=label, font=("Roboto", 10, "bold"),
                 text_color=COLORS["text_muted"], anchor="w").pack(side="left")
    ctk.CTkFrame(hdr, fg_color=COLORS["border"], height=1).pack(
        side="left", fill="x", expand=True, padx=(6, 0), pady=6)


def _qdp_chip(parent, icon: str, value: str) -> ctk.CTkLabel:
    chip = ctk.CTkFrame(parent, fg_color=COLORS["bg_elevated"], corner_radius=5)
    chip.pack(fill="x", pady=2)
    ctk.CTkLabel(chip, text=icon, font=("Roboto", 12),
                 text_color=COLORS["brand_blue_light"], width=22).pack(side="left", padx=(8, 2), pady=5)
    lbl = ctk.CTkLabel(chip, text=value, font=("Roboto", 11),
                       text_color=COLORS["text_primary"], anchor="w", wraplength=195, justify="left")
    lbl.pack(side="left", padx=(0, 8), pady=5, fill="x", expand=True)
    return lbl

try:
    from utils.encryption import decrypt as _dec
except Exception:
    def _dec(x): return x


# Status colors — covers both Greek and English values seen in the DB
STATUS_COLORS = {
    "Εκκρεμής": COLORS["warning"],
    "Αποστάλθηκε": COLORS["brand_blue_light"],
    "Αποδεκτή": COLORS["success"],
    "Ακυρώθηκε": COLORS["danger"],
    "Draft": COLORS["warning"],
    "Sent": COLORS["brand_blue_light"],
    "Accepted": COLORS["success"],
    "completed": COLORS["success"],
    "Cancelled": COLORS["danger"],
}


def _fmt_amount(value) -> str:
    """Format a total safely — DB stores total_amount as TEXT and it can be None or empty."""
    try:
        return f"€{float(value or 0):.2f}"
    except (TypeError, ValueError):
        return "€0.00"


def _customer_label(q: Dict) -> str:
    """Prefer the human-readable customer_name column; fall back to id."""
    name = (q.get('customer_name') or "").strip()
    return name if name else f"#{q.get('customer_id', '')}"


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class QuotationDatabaseManager:
    """Handle quotation database operations"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_quotations(self, search_term: str = "", status_filter: str = "") -> List[Dict]:
        """Get quotations with filters"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM quotations WHERE 1=1"
            params = []

            if search_term:
                query += " AND (quote_number LIKE ? OR customer_name LIKE ? OR CAST(id AS TEXT) LIKE ?)"
                search_param = f"%{search_term}%"
                params.extend([search_param, search_param, search_param])

            if status_filter and status_filter != "Όλες":
                query += " AND status = ?"
                params.append(status_filter)

            query += " ORDER BY created_at DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [self._decrypt(dict(row)) for row in rows]

    @staticmethod
    def _decrypt(q: Dict) -> Dict:
        """Decrypt Fernet-encrypted quotation fields in-place and return."""
        for field in ("notes",):
            val = q.get(field)
            if val:
                q[field] = _dec(val)
        return q

    def get_quotation_items(self, quotation_id: int) -> List[Dict]:
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM quotation_items WHERE quotation_id = ? ORDER BY id",
                (quotation_id,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_quotation_by_id(self, quotation_id: int) -> Optional[Dict]:
        """Get single quotation"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM quotations WHERE id = ?", (quotation_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_quotation_status(self, quotation_id: int, status: str) -> Tuple[bool, str]:
        """Update quotation status"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE quotations SET status = ?, updated_at = ? WHERE id = ?",
                    (status, datetime.now().isoformat(), quotation_id)
                )
                conn.commit()
                return True, "Η κατάσταση ενημερώθηκε"
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def delete_quotation(self, quotation_id: int) -> Tuple[bool, str]:
        """Delete quotation"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM quotations WHERE id = ?", (quotation_id,))
                conn.commit()
                return True, "Η προσφορά διαγράφηκε"
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def get_stats(self):
        """Return (total, pending, accepted, total_value)"""
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM quotations")
            total = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM quotations WHERE status IN ('Draft','Εκκρεμής')")
            pending = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM quotations WHERE status IN ('Accepted','Αποδεκτή','completed')")
            accepted = cur.fetchone()[0]
            cur.execute("SELECT SUM(CAST(total_amount AS REAL)) FROM quotations WHERE status IN ('Accepted','Αποδεκτή','completed')")
            total_value = cur.fetchone()[0] or 0
        return total, pending, accepted, total_value

    def export_to_csv(self, filepath: str, quotations: List[Dict]) -> Tuple[bool, str]:
        """Export quotations to CSV"""
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = ['#', 'Πελάτης', 'Ημερομηνία', 'Σύνολο', 'Status']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for q in quotations:
                    writer.writerow({
                        '#': q.get('quote_number') or q.get('id', ''),
                        'Πελάτης': _customer_label(q),
                        'Ημερομηνία': q.get('date') or q.get('created_at', ''),
                        'Σύνολο': q.get('total_amount') or '',
                        'Status': q.get('status', ''),
                    })

            return True, f"Εξήχθησαν {len(quotations)} προσφορές"

        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"


# ============================================================================
# QUOTATIONS TAB (UI)
# ============================================================================

class QuotationsTab(ctk.CTkFrame):
    """Quotations tab with modern UI"""

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db_manager = QuotationDatabaseManager(db_path)

        self.quotations: List[Dict] = []
        self.selected_quotation: Optional[Dict] = None

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._create_ui()
        self._load_quotations()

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

        self._sc_total    = StatCard(stats, "Προσφορές",    "—", COLORS["brand_blue_light"])
        self._sc_pending  = StatCard(stats, "Εκκρεμείς",    "—", COLORS["warning"])
        self._sc_accepted = StatCard(stats, "Αποδεκτές",    "—", COLORS["success"])
        self._sc_value    = StatCard(stats, "Αξία Αποδ.",   "—", COLORS["text_muted"])
        for idx, card in enumerate([self._sc_total, self._sc_pending, self._sc_accepted, self._sc_value]):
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

        # Table — weights so Customer and Status have room
        self.table = DataTable(
            content,
            columns=["#", "Πελάτης", "Ημερομηνία", "Σύνολο", "Status"],
            weights=[1, 3, 2, 2, 2],
            height=400,
        )
        self.table.pack(side="left", fill="both", expand=True)
        self.table.on_row_click(self._on_quotation_selected)

    def _create_toolbar(self, parent):
        """Create toolbar"""
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))

        ToolbarButton(toolbar, text="+ Νέα", style="primary", command=self._new_quotation).pack(side="left", padx=(0, SPACING["md"]))
        ToolbarButton(toolbar, text="PDF", style="secondary", command=self._export_pdf).pack(side="left", padx=(0, SPACING["md"]))
        ToolbarButton(toolbar, text="Εξαγωγή CSV", style="secondary", command=self._export_csv).pack(side="left")

        self.search_bar = SearchBar(toolbar, placeholder="Αναζήτηση προσφορών...", on_change=self._on_search)
        self.search_bar.pack(side="right", fill="x", padx=(SPACING["xl"], 0))

    def _on_search(self, term: str):
        self._load_quotations(search_term=term)

    def _load_quotations(self, search_term: str = ""):
        """Load and display quotations"""
        self.quotations = self.db_manager.get_quotations(search_term=search_term)
        self.table.clear()

        for q in self.quotations:
            status = q.get('status') or 'Draft'
            status_bg = STATUS_COLORS.get(status, COLORS["text_muted"])
            self.table.add_row([
                str(q.get('quote_number') or q.get('id', '')),
                _customer_label(q),
                str(q.get('date') or q.get('created_at', ''))[:10],
                _fmt_amount(q.get('total_amount')),
                (status, COLORS["text_primary"], status_bg),
            ])

        total, pending, accepted, value = self.db_manager.get_stats()
        self._sc_total.set_value(total)
        self._sc_pending.set_value(pending)
        self._sc_accepted.set_value(accepted)
        self._sc_value.set_value(f"€{value:,.0f}")

    def _on_quotation_selected(self, row_data):
        """Handle quotation selection"""
        idx = self.table.selected_row_idx
        if 0 <= idx < len(self.quotations):
            self.selected_quotation = self.quotations[idx]
            self._update_detail_panel()

    def _update_detail_panel(self):
        if not self.selected_quotation:
            return

        self.detail_panel.clear_all()
        try:
            self.detail_panel.scroll_frame._parent_canvas.yview_moveto(0)
        except Exception:
            pass

        q = self.selected_quotation
        sf = self.detail_panel.scroll_frame

        status = q.get('status') or 'Draft'
        status_color = STATUS_COLORS.get(status, COLORS["text_muted"])

        # ── Icon + quote number + customer ─────────────────────
        top = ctk.CTkFrame(sf, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(18, 8))

        av = ctk.CTkFrame(top, fg_color=status_color, width=48, height=48, corner_radius=10)
        av.pack(side="left")
        av.pack_propagate(False)
        ctk.CTkLabel(av, text="📄", font=("Roboto", 22),
                     text_color="#ffffff").place(relx=0.5, rely=0.5, anchor="center")

        info = ctk.CTkFrame(top, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=(10, 0))

        q_num = str(q.get('quote_number') or q.get('id', ''))
        ctk.CTkLabel(info, text=f"#{q_num}",
                     font=("Roboto", 14, "bold"),
                     text_color=COLORS["text_primary"],
                     anchor="w").pack(fill="x")

        ctk.CTkLabel(info, text=_customer_label(q),
                     font=("Roboto", 11),
                     text_color=COLORS["text_secondary"],
                     anchor="w", wraplength=170).pack(fill="x")

        ctk.CTkLabel(info, text=f"  {status}  ",
                     font=("Roboto", 10, "bold"),
                     fg_color=status_color, text_color="#ffffff",
                     corner_radius=10).pack(anchor="w", pady=(4, 0))

        # ── Separator ──────────────────────────────────────────
        ctk.CTkFrame(sf, fg_color=COLORS["border"], height=1).pack(
            fill="x", padx=10, pady=(8, 0))

        body = ctk.CTkFrame(sf, fg_color="transparent")
        body.pack(fill="x", padx=10)

        # ── Details ────────────────────────────────────────────
        _qdp_section(body, "ΣΤΟΙΧΕΙΑ")
        _qdp_chip(body, "📅", str(q.get('date') or q.get('created_at', ''))[:10])
        _qdp_chip(body, "💶", _fmt_amount(q.get('total_amount')))
        if q.get('subject'):
            _qdp_chip(body, "📋", str(q.get('subject', '')))

        # ── Notes ──────────────────────────────────────────────
        notes = str(q.get('notes') or '').strip()
        if notes:
            _qdp_section(body, "ΣΗΜΕΙΩΣΕΙΣ")
            notes_card = ctk.CTkFrame(body, fg_color=COLORS["bg_elevated"], corner_radius=5)
            notes_card.pack(fill="x", pady=2)
            ctk.CTkLabel(notes_card, text=notes,
                         font=("Roboto", 11), text_color=COLORS["text_secondary"],
                         anchor="w", wraplength=195, justify="left").pack(
                             padx=10, pady=6, fill="x")

        # ── Items ──────────────────────────────────────────────
        items = self.db_manager.get_quotation_items(q.get('id'))
        if items:
            _qdp_section(body, f"ΠΡΟΪΟΝΤΑ ({len(items)})")
            for item in items:
                row = ctk.CTkFrame(body, fg_color=COLORS["bg_elevated"], corner_radius=5)
                row.pack(fill="x", pady=2)
                row.grid_columnconfigure(0, weight=1)

                name = str(item.get('product_name') or item.get('description') or '—')
                qty  = item.get('quantity') or 1
                unit = item.get('unit_price') or 0
                try:
                    line_total = f"€{float(qty) * float(unit):.2f}"
                except (TypeError, ValueError):
                    line_total = "—"

                ctk.CTkLabel(row, text=name,
                             font=("Roboto", 11, "bold"),
                             text_color=COLORS["text_primary"],
                             anchor="w", wraplength=155).grid(
                                 row=0, column=0, sticky="ew", padx=(10, 4), pady=(5, 1))
                ctk.CTkLabel(row, text=f"x{qty}  ·  {line_total}",
                             font=("Roboto", 10),
                             text_color=COLORS["text_secondary"],
                             anchor="w").grid(
                                 row=1, column=0, sticky="ew", padx=(10, 4), pady=(0, 5))

        # ── Action buttons (pinned footer) ─────────────────────
        ba = self.detail_panel._btn_area
        ba.configure(fg_color="transparent")
        ctk.CTkFrame(ba, fg_color=COLORS["border"], height=1).pack(fill="x", pady=(0, 8))

        btn_row = ctk.CTkFrame(ba, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 4))
        btn_row.grid_columnconfigure(0, weight=1)
        btn_row.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(btn_row, text="PDF",
                      fg_color=COLORS["brand_blue"], hover_color=COLORS["brand_blue_light"],
                      font=("Roboto", 12, "bold"), height=34, corner_radius=6,
                      command=self._export_pdf).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        ctk.CTkButton(btn_row, text="Επεξεργασία",
                      fg_color=COLORS["bg_elevated"], hover_color=COLORS["bg_overlay"],
                      font=("Roboto", 12), height=34, corner_radius=6,
                      command=self._edit_quotation).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        ctk.CTkButton(ba, text="Διαγραφή",
                      fg_color=COLORS["danger"], hover_color=COLORS["danger_hover"],
                      font=("Roboto", 12), height=34, corner_radius=6,
                      command=self._delete_quotation).pack(fill="x")

    def _new_quotation(self):
        """Create new quotation"""
        from ui.desktop.quotation_modal import QuotationModal
        modal = QuotationModal(
            self,
            db_path=self.db_path,
            on_success=self._load_quotations,
        )
        modal.focus()

    def _edit_quotation(self):
        """Edit quotation"""
        if not self.selected_quotation:
            return
        from ui.desktop.quotation_modal import QuotationModal
        modal = QuotationModal(
            self,
            db_path=self.db_path,
            on_success=self._load_quotations,
            edit_quotation_id=self.selected_quotation.get('id'),
        )
        modal.focus()

    def _delete_quotation(self):
        """Delete selected quotation"""
        if not self.selected_quotation:
            return
        q_num = str(self.selected_quotation.get('quote_number') or self.selected_quotation.get('id'))
        if messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            f"Διαγραφή προσφοράς #{q_num};\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί."
        ):
            success, msg = self.db_manager.delete_quotation(self.selected_quotation.get('id'))
            if success:
                self.selected_quotation = None
                self.detail_panel.clear_all()
                self._load_quotations()
            else:
                messagebox.showerror("Σφάλμα", msg)

    def _export_pdf(self):
        """Export selected quotation to PDF"""
        if not self.selected_quotation:
            messagebox.showinfo("PDF", "Επιλέξτε πρώτα μία προσφορά.")
            return
        try:
            from utils.quotation_pdf_generator import QuotationPDFGenerator
            import os
            qid = self.selected_quotation.get('id')
            output_dir = Path("exports/quotations")
            output_dir.mkdir(parents=True, exist_ok=True)
            qnum = self.selected_quotation.get('quote_number') or qid
            output_path = output_dir / f"quotation_{qnum}.pdf"
            gen = QuotationPDFGenerator(db_path=self.db_path)
            success = gen.create_quotation_pdf(qid, str(output_path))
            if success:
                os.startfile(str(output_path))
            else:
                messagebox.showerror("PDF", "Σφάλμα κατά τη δημιουργία PDF.")
        except Exception as e:
            messagebox.showerror("PDF", f"Σφάλμα: {e}")

    def _export_csv(self):
        """Export quotations to CSV"""
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")]
        )
        if filepath:
            success, message = self.db_manager.export_to_csv(filepath, self.quotations)
            messagebox.showinfo("Export", message)
