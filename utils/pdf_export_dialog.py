"""
PDF Export Dialog for Warehouse Manager
Dialog for selecting export options before generating PDF reports

Features:
[OK] Status filter checkboxes (Assigned, Faulty, Available)
[OK] Date range selection
[OK] Grouping options (by Product Category - default)
[OK] Clean UI matching the app theme
[OK] LARGE dialog with VISIBLE buttons (650x750px)
[OK] GREEN "ΕΚΔΟΣΗ PDF" button that stands out
"""

import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from typing import Optional, Dict, List, Callable
from pathlib import Path

# ============================================================================
# COLORS (App Theme)
# ============================================================================

COLORS = {
    "bg_primary": "#0a1929",
    "bg_secondary": "#132f4c",
    "bg_modal": "#0f2537",
    "accent": "#1a4d6f",
    "accent_hover": "#2a5d7f",
    "text_primary": "#ffffff",
    "text_secondary": "#b2bac2",
    "border": "#1e3a52",
    "success": "#2e7d32",
    "error": "#d32f2f",
}


# ============================================================================
# PDF EXPORT DIALOG
# ============================================================================

class PDFExportDialog(ctk.CTkToplevel):
    """
    Dialog for selecting PDF export options

    Returns options dict with:
    - include_status: List of status strings to include
    - date_from: Start date (YYYY-MM-DD) or None
    - date_to: End date (YYYY-MM-DD) or None
    - all_dates: Boolean
    """

    def __init__(
            self,
            parent,
            customer_name: str,
            on_export_callback: Optional[Callable[[Dict], None]] = None
    ):
        super().__init__(parent)

        self.customer_name = customer_name
        self.on_export_callback = on_export_callback
        self.result = None

        # Configure window - ULTRA LARGE!
        self.title("Export Customer History Report")
        self.geometry("700x950")  # ULTRA LARGE - 950px height!
        self.resizable(False, False)
        self.configure(fg_color=COLORS["bg_modal"])

        # Make modal
        self.transient(parent)
        self.grab_set()

        # Create UI
        self._create_ui()

        # Center on parent
        self._center_on_parent(parent)

        # Bind close
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    def _center_on_parent(self, parent):
        """Center dialog on parent window"""
        self.update_idletasks()

        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()

        dialog_width = self.winfo_width()
        dialog_height = self.winfo_height()

        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2

        self.geometry(f"+{x}+{y}")

    def _create_ui(self):
        """Create all UI elements"""
        # Main container with reduced padding to fit everything
        main_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_modal"])
        main_frame.pack(fill="both", expand=True, padx=30, pady=30)

        # Header
        header_label = ctk.CTkLabel(
            main_frame,
            text=" CUSTOMER HISTORY REPORT",
            font=("Roboto", 18, "bold"),
            text_color=COLORS["text_primary"]
        )
        header_label.pack(pady=(0, 5))

        subtitle_label = ctk.CTkLabel(
            main_frame,
            text="Export Options",
            font=("Roboto", 12),
            text_color=COLORS["text_secondary"]
        )
        subtitle_label.pack(pady=(0, 15))

        # Customer name
        customer_frame = ctk.CTkFrame(main_frame, fg_color=COLORS["bg_secondary"])
        customer_frame.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(
            customer_frame,
            text=f"Customer: {self.customer_name}",
            font=("Roboto", 14, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=15, padx=15)

        # Status filter section
        self._create_status_filter(main_frame)

        # Date range section
        self._create_date_range(main_frame)

        # Info note
        info_frame = ctk.CTkFrame(main_frame, fg_color=COLORS["bg_secondary"])
        info_frame.pack(fill="x", pady=(15, 15))

        ctk.CTkLabel(
            info_frame,
            text="[i]️ Equipment will be grouped by Product Category",
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"]
        ).pack(pady=10, padx=15)

        # Buttons - WITH EXTRA SPACE!
        self._create_buttons(main_frame)

    def _create_status_filter(self, parent):
        """Create status filter checkboxes"""
        status_frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_secondary"])
        status_frame.pack(fill="x", pady=(0, 12))

        # Header
        ctk.CTkLabel(
            status_frame,
            text="Include Status:",
            font=("Roboto", 13, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(anchor="w", padx=15, pady=(15, 10))

        # Checkboxes frame
        checks_frame = ctk.CTkFrame(status_frame, fg_color="transparent")
        checks_frame.pack(fill="x", padx=20, pady=(0, 12))

        # Assigned checkbox
        self.assigned_var = ctk.BooleanVar(value=True)
        self.assigned_check = ctk.CTkCheckBox(
            checks_frame,
            text="Assigned",
            variable=self.assigned_var,
            font=("Roboto", 12),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"]
        )
        self.assigned_check.pack(anchor="w", pady=3)

        # Faulty checkbox
        self.faulty_var = ctk.BooleanVar(value=True)
        self.faulty_check = ctk.CTkCheckBox(
            checks_frame,
            text="Faulty",
            variable=self.faulty_var,
            font=("Roboto", 12),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"]
        )
        self.faulty_check.pack(anchor="w", pady=3)

        # Available checkbox
        self.available_var = ctk.BooleanVar(value=False)
        self.available_check = ctk.CTkCheckBox(
            checks_frame,
            text="Available (returned to warehouse)",
            variable=self.available_var,
            font=("Roboto", 12),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"]
        )
        self.available_check.pack(anchor="w", pady=3)

    def _create_date_range(self, parent):
        """Create date range selection"""
        date_frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_secondary"])
        date_frame.pack(fill="x", pady=(0, 12))

        # Header
        ctk.CTkLabel(
            date_frame,
            text="Date Range:",
            font=("Roboto", 13, "bold"),
            text_color=COLORS["text_primary"]
        ).pack(anchor="w", padx=15, pady=(15, 10))

        # Date inputs frame
        dates_input_frame = ctk.CTkFrame(date_frame, fg_color="transparent")
        dates_input_frame.pack(fill="x", padx=15, pady=(0, 10))

        # From date
        from_frame = ctk.CTkFrame(dates_input_frame, fg_color="transparent")
        from_frame.pack(side="left", expand=True, fill="x", padx=(0, 15))

        ctk.CTkLabel(
            from_frame,
            text="From:",
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w")

        self.date_from_entry = ctk.CTkEntry(
            from_frame,
            placeholder_text="DD/MM/YYYY",
            font=("Roboto", 12),
            height=35
        )
        self.date_from_entry.pack(fill="x", pady=(5, 0))

        # To date
        to_frame = ctk.CTkFrame(dates_input_frame, fg_color="transparent")
        to_frame.pack(side="left", expand=True, fill="x")

        ctk.CTkLabel(
            to_frame,
            text="To:",
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w")

        self.date_to_entry = ctk.CTkEntry(
            to_frame,
            placeholder_text="DD/MM/YYYY",
            font=("Roboto", 12),
            height=35
        )
        self.date_to_entry.pack(fill="x", pady=(5, 0))

        # All dates checkbox
        self.all_dates_var = ctk.BooleanVar(value=True)
        self.all_dates_check = ctk.CTkCheckBox(
            date_frame,
            text="All dates (ignore date range)",
            variable=self.all_dates_var,
            font=("Roboto", 12),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._on_all_dates_changed
        )
        self.all_dates_check.pack(anchor="w", padx=20, pady=(0, 12))

        # Disable date entries initially
        self._on_all_dates_changed()

    def _on_all_dates_changed(self):
        """Handle all dates checkbox change"""
        if self.all_dates_var.get():
            self.date_from_entry.configure(state="disabled")
            self.date_to_entry.configure(state="disabled")
        else:
            self.date_from_entry.configure(state="normal")
            self.date_to_entry.configure(state="normal")

    def _create_buttons(self, parent):
        """Create action buttons - WITH EXTRA SPACE AND VISIBILITY!"""
        # EXTRA SEPARATOR for visibility
        separator = ctk.CTkFrame(parent, height=2, fg_color=COLORS["border"])
        separator.pack(fill="x", pady=(20, 20))

        button_frame = ctk.CTkFrame(parent, fg_color="transparent")
        button_frame.pack(fill="x", pady=(0, 12))

        # Cancel button - GREEK TEXT
        cancel_btn = ctk.CTkButton(
            button_frame,
            text="Ακύρωση",
            font=("Roboto", 15, "bold"),
            width=200,
            height=60,  # EXTRA TALL!
            fg_color=COLORS["bg_secondary"],
            hover_color=COLORS["accent"],
            border_width=2,
            border_color=COLORS["border"],
            command=self._on_cancel
        )
        cancel_btn.pack(side="left", expand=True, padx=(0, 15))

        # Generate button - GREEN AND OBVIOUS!
        generate_btn = ctk.CTkButton(
            button_frame,
            text=" ΕΚΔΟΣΗ PDF",
            font=("Roboto", 16, "bold"),
            width=250,
            height=60,  # EXTRA TALL!
            fg_color=COLORS["success"],  # GREEN!
            hover_color="#1b5e20",
            command=self._on_generate
        )
        generate_btn.pack(side="right", expand=True, padx=(15, 0))

    def _parse_date(self, date_str: str) -> Optional[str]:
        """
        Parse date from DD/MM/YYYY to YYYY-MM-DD

        Args:
            date_str: Date string in DD/MM/YYYY format

        Returns:
            Date string in YYYY-MM-DD format or None if invalid
        """
        if not date_str or not date_str.strip():
            return None

        try:
            # Try parsing DD/MM/YYYY
            dt = datetime.strptime(date_str.strip(), "%d/%m/%Y")
            return dt.strftime("%Y-%m-%d")
        except:
            try:
                # Try parsing YYYY-MM-DD
                dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
                return dt.strftime("%Y-%m-%d")
            except:
                return None

    def _validate_inputs(self) -> bool:
        """Validate user inputs"""
        # Check if at least one status is selected
        if not (self.assigned_var.get() or self.faulty_var.get() or self.available_var.get()):
            messagebox.showwarning(
                "No Status Selected",
                "Please select at least one status to include in the report.",
                parent=self
            )
            return False

        # Validate dates if not "all dates"
        if not self.all_dates_var.get():
            date_from_str = self.date_from_entry.get().strip()
            date_to_str = self.date_to_entry.get().strip()

            if date_from_str:
                if not self._parse_date(date_from_str):
                    messagebox.showwarning(
                        "Invalid Date",
                        "From date must be in DD/MM/YYYY format",
                        parent=self
                    )
                    return False

            if date_to_str:
                if not self._parse_date(date_to_str):
                    messagebox.showwarning(
                        "Invalid Date",
                        "To date must be in DD/MM/YYYY format",
                        parent=self
                    )
                    return False

        return True

    def _on_generate(self):
        """Handle generate button click"""
        if not self._validate_inputs():
            return

        # Build result dict
        result = {}

        # Status filter
        include_status = []
        if self.assigned_var.get():
            include_status.append("Assigned")
        if self.faulty_var.get():
            include_status.append("Faulty")
        if self.available_var.get():
            include_status.append("Available")

        result['include_status'] = include_status

        # Date range
        result['all_dates'] = self.all_dates_var.get()

        if not result['all_dates']:
            date_from_str = self.date_from_entry.get().strip()
            date_to_str = self.date_to_entry.get().strip()

            result['date_from'] = self._parse_date(date_from_str)
            result['date_to'] = self._parse_date(date_to_str)
        else:
            result['date_from'] = None
            result['date_to'] = None

        self.result = result

        # Call callback
        if self.on_export_callback:
            self.on_export_callback(result)

        # Close dialog
        self.destroy()

    def _on_cancel(self):
        """Handle cancel button click"""
        self.result = None
        self.destroy()

    def get_result(self) -> Optional[Dict]:
        """
        Get the export options result

        Returns:
            Dict with options or None if cancelled
        """
        self.wait_window()
        return self.result


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def show_export_dialog(parent, customer_name: str) -> Optional[Dict]:
    """
    Show PDF export dialog and return options

    Args:
        parent: Parent window
        customer_name: Customer name to display

    Returns:
        Dict with export options or None if cancelled
    """
    dialog = PDFExportDialog(parent, customer_name)
    return dialog.get_result()