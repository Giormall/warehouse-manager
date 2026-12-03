# -*- coding: utf-8 -*-
"""
Attachments Panel — Reusable widget for managing file attachments
Can be integrated into any modal or tab
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog
from typing import List, Dict, Optional
from pathlib import Path

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from ui.desktop.components import ToolbarButton

try:
    from utils.attachments import (
        save_attachment, get_entity_attachments, delete_attachment, get_attachment_file
    )
except ImportError:
    def save_attachment(**kwargs): return {"success": False, "error": "Not available"}
    def get_entity_attachments(*args, **kwargs): return []
    def delete_attachment(*args, **kwargs): return False
    def get_attachment_file(*args, **kwargs): return None


class AttachmentsPanel(ctk.CTkFrame):
    """Panel for viewing and managing attachments for an entity"""

    def __init__(self, parent, entity_type: str, entity_id: int, db_path: str = "warehouse.db",
                 uploaded_by: Optional[int] = None, uploaded_by_name: Optional[str] = None, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self.entity_type = entity_type  # 'customer', 'serial', 'product', 'quotation'
        self.entity_id = entity_id
        self.db_path = db_path
        self.uploaded_by = uploaded_by
        self.uploaded_by_name = uploaded_by_name
        self.attachments: List[Dict] = []

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._create_ui()
        self._load_attachments()

    def _create_ui(self):
        """Create UI components"""
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["md"]))

        ctk.CTkLabel(header, text="📎 Συνημμένα Αρχεία",
                     font=("Roboto", FONT_SIZES["base"], "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(side="left", fill="x", expand=True)

        ToolbarButton(header, text="+ Προσθήκη", style="primary", height=28,
                     command=self._upload_attachment).pack(side="right")

        # List frame
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_frame.grid(row=1, column=0, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)

    def _load_attachments(self):
        """Load attachments for this entity"""
        try:
            self.attachments = get_entity_attachments(self.entity_type, self.entity_id)
            self._render_attachments()
        except Exception as e:
            print(f"Error loading attachments: {e}")

    def _render_attachments(self):
        """Render attachment list"""
        # Clear list
        for widget in self.list_frame.winfo_children():
            widget.destroy()

        if not self.attachments:
            ctk.CTkLabel(self.list_frame, text="Κανένα συνημμένο αρχείο",
                         text_color=COLORS["text_muted"]).pack(fill="x", pady=SPACING["md"])
            return

        for att in self.attachments:
            self._render_attachment_item(att)

    def _render_attachment_item(self, attachment: Dict):
        """Render a single attachment item"""
        row = ctk.CTkFrame(self.list_frame, fg_color=COLORS["bg_elevated"], corner_radius=8)
        row.pack(fill="x", pady=SPACING["xs"])

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])

        # File info
        info_frame = ctk.CTkFrame(inner, fg_color="transparent")
        info_frame.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(info_frame, text=attachment.get("original_name", "—"),
                     font=("Roboto", FONT_SIZES["base"], "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(anchor="w", fill="x")

        size_kb = attachment.get("file_size", 0) / 1024
        date_str = attachment.get("created_at", "").split("T")[0]
        uploader = attachment.get("uploaded_by_name", "—")

        ctk.CTkLabel(info_frame, text=f"{size_kb:.1f} KB  ·  {date_str}  ·  {uploader}",
                     text_color=COLORS["text_secondary"], font=("Roboto", FONT_SIZES["xs"])).pack(
            anchor="w", fill="x")

        # Buttons
        btn_frame = ctk.CTkFrame(inner, fg_color="transparent")
        btn_frame.pack(side="right", padx=(SPACING["md"], 0))

        ctk.CTkButton(btn_frame, text="Λήψη", height=28, width=60, font=("Roboto", 10),
                     fg_color=COLORS["brand_blue_light"], hover_color=COLORS["brand_blue"],
                     command=lambda a=attachment: self._download_attachment(a)).pack(side="left", padx=SPACING["xs"])

        ctk.CTkButton(btn_frame, text="Διαγραφή", height=28, width=60, font=("Roboto", 10),
                     fg_color=COLORS["danger"], hover_color=COLORS["danger_hover"],
                     command=lambda a=attachment: self._delete_attachment(a)).pack(side="left")

    def _upload_attachment(self):
        """Open file picker and upload"""
        file_path = filedialog.askopenfilename(
            title="Επιλογή συνημμένου",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.gif"), ("All", "*.*")]
        )

        if not file_path:
            return

        try:
            # Read file
            with open(file_path, "rb") as f:
                file_data = f.read()

            import base64
            file_b64 = base64.b64encode(file_data).decode('utf-8')
            original_name = Path(file_path).name

            # Get MIME type
            import mimetypes
            mime_type, _ = mimetypes.guess_type(file_path)
            mime_type = mime_type or "application/octet-stream"

            # Save attachment
            result = save_attachment(
                entity_type=self.entity_type,
                entity_id=self.entity_id,
                file_data=file_b64,
                original_name=original_name,
                mime_type=mime_type,
                description="",
                uploaded_by=self.uploaded_by,
                uploaded_by_name=self.uploaded_by_name
            )

            if result.get("success"):
                messagebox.showinfo("Επιτυχία", "Το αρχείο ανέβηκε επιτυχώς")
                self._load_attachments()
            else:
                messagebox.showerror("Σφάλμα", result.get("error", "Σφάλμα ανεβάσματος"))

        except Exception as e:
            messagebox.showerror("Σφάλμα", f"Σφάλμα: {str(e)}")

    def _download_attachment(self, attachment: Dict):
        """Download attachment"""
        try:
            file_data = get_attachment_file(attachment["id"])
            if not file_data:
                messagebox.showerror("Σφάλμα", "Το αρχείο δεν βρέθηκε")
                return

            # Save file
            file_path = filedialog.asksaveasfilename(
                defaultextension=Path(attachment["original_name"]).suffix,
                initialfile=attachment["original_name"],
                filetypes=[("All", "*.*")]
            )

            if file_path:
                with open(file_path, "wb") as f:
                    f.write(file_data)
                messagebox.showinfo("Επιτυχία", f"Αρχείο αποθηκεύτηκε: {file_path}")

        except Exception as e:
            messagebox.showerror("Σφάλμα", f"Σφάλμα λήψης: {str(e)}")

    def _delete_attachment(self, attachment: Dict):
        """Delete attachment with confirmation"""
        if messagebox.askyesno("Επιβεβαίωση", 
                              f"Διαγραφή '{attachment.get('original_name')}';"):
            try:
                if delete_attachment(attachment["id"]):
                    messagebox.showinfo("Επιτυχία", "Το αρχείο διαγράφηκε")
                    self._load_attachments()
                else:
                    messagebox.showerror("Σφάλμα", "Δεν ήταν δυνατή η διαγραφή")
            except Exception as e:
                messagebox.showerror("Σφάλμα", f"Σφάλμα: {str(e)}")
