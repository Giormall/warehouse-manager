# ui/desktop/components.py
"""
Warehouse Manager — Reusable Components
All custom CTkinter widgets for the redesigned UI
"""

import tkinter as tk
import customtkinter as ctk
from typing import Callable, Optional
from ui.desktop.theme import COLORS, SPACING, BORDER_RADIUS, FONT_SIZES
from ui.desktop.icons import ICONS

# ============================================================================
# SLIDE PANEL
# ============================================================================

class SlidePanel(ctk.CTkFrame):
    """
    Animated slide-in panel from the right side.
    Used for forms, details, history — everything that was a modal.

    Usage:
        panel = SlidePanel(
            parent=main_content_frame,
            width=400,
            title="Edit Product",
            on_close=lambda: print("closed")
        )
        panel.pack(side="right", fill="both")

        # Add content
        form_frame = panel.get_content_frame()
        ctk.CTkLabel(form_frame, text="Name:").pack()
        name_entry = ctk.CTkEntry(form_frame)
        name_entry.pack()
    """

    def __init__(self, parent, width: int = 400, title: str = "", on_close: Optional[Callable] = None, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_overlay"], **kwargs)

        self.width = width
        self.title_text = title
        self.on_close = on_close

        # Configure grid
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent", height=50)
        header_frame.grid(row=0, column=0, sticky="ew", padx=SPACING["lg"], pady=SPACING["lg"])
        header_frame.grid_propagate(False)

        # Title
        ctk.CTkLabel(
            header_frame,
            text=title,
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"]
        ).pack(side="left")

        # Close button
        ctk.CTkButton(
            header_frame,
            text=ICONS["close"],
            font=("Segoe UI Symbol", 16, "bold"),
            width=32,
            height=32,
            corner_radius=16,
            fg_color="transparent",
            hover_color=COLORS["danger"],
            text_color=COLORS["text_secondary"],
            command=self._close
        ).pack(side="right")

        # Divider
        ctk.CTkFrame(self, fg_color=COLORS["border"], height=1).grid(row=0, column=0, sticky="ew", padx=0, pady=(0, 0))

        # Content frame
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(row=1, column=0, sticky="nsew", padx=SPACING["lg"], pady=SPACING["lg"])
        self.content_frame.grid_propagate(True)

        # Configure width
        self.configure(width=width)

    def get_content_frame(self) -> ctk.CTkFrame:
        """Returns the frame where content should be added"""
        return self.content_frame

    def _close(self):
        """Close the panel"""
        if self.on_close:
            self.on_close()
        self.destroy()

    def add_button_row(self, buttons: list) -> ctk.CTkFrame:
        """
        Add a pinned button row at the bottom.
        buttons: list of (text, color, command) tuples
        """
        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.grid(row=2, column=0, sticky="ew", padx=SPACING["lg"], pady=SPACING["lg"])

        for text, color, command in buttons:
            btn = ctk.CTkButton(
                button_frame,
                text=text,
                fg_color=color,
                hover_color=COLORS.get(f"{color}_hover", color),
                text_color=COLORS["text_primary"],
                command=command
            )
            btn.pack(side="left", padx=SPACING["sm"], fill="x", expand=True)

        return button_frame


# ============================================================================
# EXCEL-STYLE DATA TABLE
# ============================================================================

class DataTable(ctk.CTkFrame):
    """
    Responsive grid-based data table with pixel-perfect column alignment.

    The scrollbar lives in its own grid column (col 1) so the header (col 0)
    and the scrollable body canvas (col 0) always share exactly the same width.
    This is the only layout that guarantees column headers align with data cells.

    Usage:
        table = DataTable(parent, columns=["Name", "Phone", "Email"])
        table.pack(fill="both", expand=True)
        table.add_row(["John Doe", "6944123456", "john@example.com"])
        table.on_row_click(lambda row_data: print(row_data))

        # Optional: custom column weights (e.g. wider Name column)
        DataTable(parent, columns=["Name","Phone","Email"], weights=[3,1,2])
    """

    _ROW_HEIGHT = 40
    _HEADER_HEIGHT = 44

    def __init__(self, parent, columns: list, height: int = 400,
                 weights: Optional[list] = None, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_surface"],
                         border_width=1, border_color=COLORS["border"],
                         corner_radius=0, **kwargs)

        self.columns = columns
        self.weights = weights if weights else [1] * len(columns)
        self.rows = []
        self._row_frames = []
        self.selected_row_idx = None
        self.row_click_callback = None

        # col 0 = content (header + canvas), col 1 = scrollbar
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        # ── Header (col 0 only) ──────────────────────────────────────────
        self._header = ctk.CTkFrame(self, fg_color=COLORS["bg_elevated"],
                                     height=self._HEADER_HEIGHT, corner_radius=0)
        self._header.grid(row=0, column=0, sticky="ew")
        self._header.grid_propagate(False)
        self._header.grid_rowconfigure(0, weight=1)
        for idx, w in enumerate(self.weights):
            self._header.grid_columnconfigure(idx, weight=w, uniform="cols")

        for idx, col in enumerate(columns):
            cell = ctk.CTkFrame(self._header, fg_color="transparent")
            cell.grid(row=0, column=idx, sticky="nsew")
            ctk.CTkLabel(cell, text=col, font=("Roboto", 12, "bold"),
                         text_color=COLORS["text_secondary"], anchor="w",
                         ).pack(fill="both", expand=True, padx=SPACING["md"], pady=0)
            if idx < len(columns) - 1:
                ctk.CTkFrame(self._header, fg_color=COLORS["border"], width=1) \
                    .grid(row=0, column=idx, sticky="nse")

        # Row count label — lives outside the column grid, right-aligned in the header
        self._count_label = ctk.CTkLabel(
            self._header, text="", font=("Roboto", 10),
            text_color=COLORS["text_muted"], anchor="e",
        )
        self._count_label.place(relx=1.0, rely=0.5, anchor="e", x=-SPACING["md"])

        # ── Header / body divider ────────────────────────────────────────
        tk.Frame(self, height=1, bg=COLORS["border"]).grid(row=1, column=0, columnspan=2, sticky="ew")

        # ── Body canvas (col 0) ──────────────────────────────────────────
        self._canvas = tk.Canvas(self, bg=COLORS["bg_surface"],
                                  highlightthickness=0, bd=0)
        self._canvas.grid(row=2, column=0, sticky="nsew")

        # ── Scrollbar (col 1) ────────────────────────────────────────────
        self._scrollbar = ctk.CTkScrollbar(self, command=self._canvas.yview)
        self._scrollbar.grid(row=2, column=1, sticky="ns")
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        # ── Inner frame where rows live ──────────────────────────────────
        self.scroll_frame = tk.Frame(self._canvas, bg=COLORS["bg_surface"])
        self._win = self._canvas.create_window(0, 0, anchor="nw", window=self.scroll_frame)
        for idx, w in enumerate(self.weights):
            self.scroll_frame.grid_columnconfigure(idx, weight=w, uniform="cols")

        self.scroll_frame.bind("<Configure>", self._on_frame_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)

        # Mouse-wheel scroll (Windows + Linux)
        for widget in (self._canvas, self.scroll_frame, self._header):
            widget.bind("<MouseWheel>", self._on_mousewheel)
            widget.bind("<Button-4>",   lambda e: self._canvas.yview_scroll(-1, "units"))
            widget.bind("<Button-5>",   lambda e: self._canvas.yview_scroll( 1, "units"))

        self.configure(height=height)

    # ------------------------------------------------------------------
    # Layout callbacks
    # ------------------------------------------------------------------

    def _on_frame_configure(self, _event=None):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self._canvas.itemconfig(self._win, width=event.width)

    def _on_mousewheel(self, event):
        self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_row(self, data: list):
        """Add a row. Cells may be plain values or (text, fg, bg) badge tuples."""
        # Hide empty state if visible
        if hasattr(self, '_empty_frame'):
            try:
                self._empty_frame.destroy()
            except Exception:
                pass

        row_idx = len(self.rows)
        self.rows.append([c[0] if isinstance(c, tuple) else c for c in data])

        zebra = COLORS["bg_elevated"] if row_idx % 2 == 0 else COLORS["bg_surface"]

        row_frame = ctk.CTkFrame(self.scroll_frame, fg_color=zebra,
                                  height=self._ROW_HEIGHT, corner_radius=0)
        row_frame.grid(row=row_idx * 2, column=0, columnspan=len(self.columns), sticky="ew")
        row_frame.grid_propagate(False)
        for idx, w in enumerate(self.weights):
            row_frame.grid_columnconfigure(idx, weight=w, uniform="cols")

        # 1-px separator between rows
        sep = tk.Frame(self.scroll_frame, height=1, bg=COLORS["border"])
        sep.grid(row=row_idx * 2 + 1, column=0, columnspan=len(self.columns), sticky="ew")

        row_frame._base_color = zebra
        row_frame._row_idx = row_idx
        self._row_frames.append(row_frame)

        for col_idx, cell_data in enumerate(data):
            cell = ctk.CTkFrame(row_frame, fg_color="transparent")
            cell.grid(row=0, column=col_idx, sticky="nsew")
            cell.grid_propagate(False)

            if isinstance(cell_data, tuple) and len(cell_data) == 3:
                # Badge cell: (text, fg_color, bg_color)
                badge_text, badge_fg, badge_bg = cell_data
                pill = ctk.CTkFrame(cell, fg_color=badge_bg, corner_radius=10)
                pill.pack(side="left", padx=SPACING["md"], pady=5)
                label = ctk.CTkLabel(pill, text=str(badge_text), text_color=badge_fg,
                                     font=("Roboto", 10, "bold"))
                label.pack(padx=8, pady=2)
            else:
                text = str(cell_data) if cell_data is not None else ""
                label = ctk.CTkLabel(cell, text=text, text_color=COLORS["text_primary"],
                                     font=("Roboto", 11), anchor="w", justify="left")
                label.pack(fill="both", expand=True, padx=SPACING["md"], pady=0)

            label.bind("<Button-1>", lambda _e, i=row_idx: self._select_row(i))
            label.bind("<MouseWheel>", self._on_mousewheel)
            cell.bind("<Button-1>",  lambda _e, i=row_idx: self._select_row(i))
            cell.bind("<MouseWheel>", self._on_mousewheel)

        row_frame.bind("<Button-1>",  lambda _e, i=row_idx: self._select_row(i))
        row_frame.bind("<MouseWheel>", self._on_mousewheel)
        sep.bind("<Button-1>", lambda _e, i=row_idx: self._select_row(i))

        # Update row count display
        n = len(self.rows)
        self._count_label.configure(text=f"{n} {'αποτέλεσμα' if n == 1 else 'αποτελέσματα'}")

        def _on_enter(_e, rf=row_frame):
            if rf._row_idx != self.selected_row_idx:
                rf.configure(fg_color=COLORS["brand_blue_light"])

        def _on_leave(_e, rf=row_frame):
            if rf._row_idx != self.selected_row_idx:
                rf.configure(fg_color=rf._base_color)

        for w in (row_frame,):
            w.bind("<Enter>", _on_enter)
            w.bind("<Leave>", _on_leave)
        for child in row_frame.winfo_children():
            child.bind("<Enter>", _on_enter)
            child.bind("<Leave>", _on_leave)
            for grand in child.winfo_children():
                grand.bind("<Enter>", _on_enter)
                grand.bind("<Leave>", _on_leave)

    def on_row_click(self, callback: Callable):
        self.row_click_callback = callback

    def clear(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.rows = []
        self._row_frames = []
        self.selected_row_idx = None
        self._canvas.configure(scrollregion=(0, 0, 0, 0))
        self._count_label.configure(text="")
        self._show_empty_state()

    def _show_empty_state(self):
        self._empty_frame = tk.Frame(self.scroll_frame, bg=COLORS["bg_surface"])
        self._empty_frame.grid(row=0, column=0, columnspan=len(self.columns), pady=60)
        tk.Label(
            self._empty_frame,
            text="Δεν υπάρχουν αποτελέσματα",
            fg=COLORS["text_muted"],
            bg=COLORS["bg_surface"],
            font=("Roboto", 12),
        ).pack()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _select_row(self, idx: int):
        prev = self.selected_row_idx
        self.selected_row_idx = idx
        if prev is not None and 0 <= prev < len(self._row_frames):
            self._row_frames[prev].configure(fg_color=self._row_frames[prev]._base_color)
        if 0 <= idx < len(self._row_frames):
            self._row_frames[idx].configure(fg_color=COLORS["brand_blue"])
        if self.row_click_callback:
            self.row_click_callback(self.rows[idx])


# ============================================================================
# STATUS BADGE
# ============================================================================

class StatCard(ctk.CTkFrame):
    """
    KPI stat card for tab header rows.

    Usage:
        card = StatCard(parent, title="Διαθέσιμα", value=42, accent=COLORS["success"])
        card.grid(row=0, column=0, sticky="ew")
        card.set_value(99)   # live update
    """

    def __init__(self, parent, title: str, value, accent: str, **kwargs):
        super().__init__(parent,
                         fg_color=COLORS["bg_surface"],
                         border_color=accent,
                         border_width=2,
                         corner_radius=12,
                         **kwargs)
        self._accent = accent
        self._val_label = ctk.CTkLabel(
            self, text=str(value),
            font=("Roboto", 30, "bold"),
            text_color=accent,
        )
        self._val_label.pack(pady=(18, 2))
        ctk.CTkLabel(
            self, text=title,
            font=("Roboto", 10),
            text_color=COLORS["text_muted"],
        ).pack(pady=(0, 16))

    def set_value(self, value):
        self._val_label.configure(text=str(value))


class StatusBadge(ctk.CTkLabel):
    """
    Colored pill-shaped status label.

    Usage:
        badge = StatusBadge(parent, text="Διαθέσιμο", color=COLORS["success"])
    """

    def __init__(self, parent, text: str, color: str, **kwargs):
        super().__init__(
            parent,
            text=text,
            fg_color=color,
            text_color=COLORS["text_primary"],
            font=("Roboto", 11, "bold"),
            corner_radius=12,
            padx=SPACING["md"],
            pady=SPACING["sm"],
            **kwargs
        )


# ============================================================================
# TOOLBAR BUTTON
# ============================================================================

class ToolbarButton(ctk.CTkButton):
    """
    Standard action button with preset colors.

    Usage:
        btn = ToolbarButton(parent, text="+ Add", style="primary", command=lambda: print("add"))
        btn.pack()
    """

    def __init__(self, parent, text: str, style: str = "primary", **kwargs):
        color_map = {
            "primary": COLORS["brand_blue_light"],
            "success": COLORS["success"],
            "danger": COLORS["danger"],
            "secondary": COLORS["bg_elevated"],
        }
        hover_color_map = {
            "primary": COLORS["brand_blue"],
            "success": COLORS["success_hover"],
            "danger": COLORS["danger_hover"],
            "secondary": COLORS["border"],
        }

        super().__init__(
            parent,
            text=text,
            fg_color=color_map.get(style, COLORS["brand_blue_light"]),
            hover_color=hover_color_map.get(style, COLORS["brand_blue"]),
            text_color=COLORS["text_primary"],
            font=("Roboto", 12),
            height=36,
            **kwargs
        )


# ============================================================================
# SEARCH BAR
# ============================================================================

class SearchBar(ctk.CTkFrame):
    """
    Styled search entry with clear button.

    Usage:
        search = SearchBar(parent, placeholder="Search customers...")
        search.pack(fill="x")
        search.get()  # returns current value
    """

    def __init__(self, parent, placeholder: str = "Search...", on_change=None, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self._on_change = on_change

        # Leading search icon (keeps placeholder text readable)
        self.icon_label = ctk.CTkLabel(
            self,
            text=ICONS["search"],
            font=("Segoe UI Symbol", 14),
            text_color=COLORS["text_muted"],
            width=28,
        )
        self.icon_label.pack(side="left", padx=(SPACING["xs"], 0))

        self.entry = ctk.CTkEntry(
            self,
            placeholder_text=placeholder,
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            placeholder_text_color=COLORS["text_muted"],
            height=36
        )
        self.entry.pack(side="left", fill="both", expand=True, padx=(0, SPACING["sm"]))
        if on_change:
            self.entry.bind("<KeyRelease>", lambda e: on_change(self.entry.get()))

        self.clear_btn = ctk.CTkButton(
            self,
            text=ICONS["close"],
            font=("Segoe UI Symbol", 14, "bold"),
            fg_color="transparent",
            text_color=COLORS["text_secondary"],
            hover_color=COLORS["danger"],
            width=36,
            height=36,
            command=self._clear
        )
        self.clear_btn.pack(side="right")

    def get(self) -> str:
        """Get search value"""
        return self.entry.get()

    def _clear(self):
        """Clear the entry"""
        self.entry.delete(0, "end")


# ============================================================================
# DETAIL PANEL
# ============================================================================

class DetailPanel(ctk.CTkFrame):
    """
    Fixed-width right panel with label/value pairs and pinned buttons.

    Usage:
        panel = DetailPanel(parent, width=320)
        panel.pack(side="right", fill="both")

        panel.add_field("Name:", "John Doe")
        panel.add_field("Phone:", "6944123456")
        panel.add_buttons([("Edit", "primary", edit_cmd), ("Delete", "danger", delete_cmd)])
    """

    def __init__(self, parent, width: int = 280, **kwargs):
        super().__init__(parent,
                         fg_color=COLORS["bg_surface"],
                         border_color=COLORS["border"],
                         border_width=1,
                         corner_radius=8,
                         width=width, **kwargs)

        self.configure(width=width)
        self.pack_propagate(False)

        self._btn_rows: list = []

        # Placeholder shown when nothing is selected
        self._placeholder = ctk.CTkLabel(
            self,
            text="Επιλέξτε μια εγγραφή\nγια λεπτομέρειες",
            text_color=COLORS["text_muted"],
            font=("Roboto", 12),
            justify="center",
        )
        self._placeholder.place(relx=0.5, rely=0.5, anchor="center")

        # Button area packed at BOTTOM first so scroll_frame fills the rest
        self._btn_area = ctk.CTkFrame(self, fg_color=COLORS["bg_elevated"])
        self._btn_area.pack(side="bottom", fill="x", padx=SPACING["lg"], pady=(0, SPACING["md"]))

        # Scrollable content fills remaining space above the button area
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(side="top", fill="both", expand=True,
                               padx=SPACING["lg"], pady=SPACING["lg"])

    def clear_all(self):
        """Clear scrollable content and any pinned button rows."""
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        for frame in self._btn_rows:
            try:
                frame.destroy()
            except Exception:
                pass
        self._btn_rows.clear()
        self._placeholder.place(relx=0.5, rely=0.5, anchor="center")
        # Also clear anything packed directly into btn_area
        for widget in self._btn_area.winfo_children():
            widget.destroy()

    def add_title(self, title: str, subtitle: str = ""):
        """Large name card at the top of the panel."""
        self._placeholder.place_forget()
        card = ctk.CTkFrame(self.scroll_frame, fg_color=COLORS["bg_elevated"], corner_radius=8)
        card.pack(fill="x", pady=(0, SPACING["md"]))
        ctk.CTkLabel(
            card, text=title,
            font=("Roboto", 14, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w", wraplength=220, justify="left",
        ).pack(anchor="w", padx=SPACING["md"], pady=(SPACING["md"], 2 if subtitle else SPACING["md"]))
        if subtitle:
            ctk.CTkLabel(
                card, text=subtitle,
                font=("Roboto", 11),
                text_color=COLORS["text_secondary"],
                anchor="w",
            ).pack(anchor="w", padx=SPACING["md"], pady=(0, SPACING["md"]))

    def add_section(self, title: str):
        """Horizontal section divider with label."""
        self._placeholder.place_forget()
        frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        frame.pack(fill="x", pady=(SPACING["lg"], SPACING["xs"]))
        ctk.CTkLabel(
            frame, text=title.upper(),
            font=("Roboto", 9, "bold"),
            text_color=COLORS["text_muted"],
        ).pack(side="left")
        ctk.CTkFrame(frame, height=1, fg_color=COLORS["border"]).pack(
            side="left", fill="x", expand=True, padx=(SPACING["sm"], 0))

    def add_field(self, label: str, value: str):
        """Inline label + value row."""
        self._placeholder.place_forget()
        row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(
            row, text=label,
            font=("Roboto", 11),
            text_color=COLORS["text_secondary"],
            width=90, anchor="w",
        ).pack(side="left", padx=(0, SPACING["sm"]))
        ctk.CTkLabel(
            row, text=str(value) if value else "—",
            font=("Roboto", 11),
            text_color=COLORS["text_primary"],
            anchor="w", wraplength=160,
        ).pack(side="left", fill="x", expand=True)

    def add_buttons(self, buttons: list):
        """Add a row of buttons to the pinned button area."""
        is_first = len(self._btn_rows) == 0
        btn_frame = ctk.CTkFrame(self._btn_area, fg_color="transparent")
        btn_frame.pack(fill="x", padx=SPACING["sm"],
                       pady=(SPACING["sm"] if is_first else SPACING["xs"], SPACING["xs"]))

        for text, style, cmd in buttons:
            btn = ToolbarButton(btn_frame, text=text, style=style, command=cmd)
            btn.pack(side="left", fill="x", expand=True, padx=SPACING["xs"])

        self._btn_rows.append(btn_frame)


# ============================================================================
# SECTION HEADER
# ============================================================================

class SectionHeader(ctk.CTkLabel):
    """
    Colored group header (used in serials panel, settings).

    Usage:
        header = SectionHeader(parent, text="ΔΙΑΘΕΣΙΜΑ", color=COLORS["success"])
    """

    def __init__(self, parent, text: str, color: str = COLORS["text_primary"], **kwargs):
        super().__init__(
            parent,
            text=text,
            text_color=color,
            font=("Roboto", 13, "bold"),
            **kwargs
        )


# ============================================================================
# TOAST NOTIFICATION
# ============================================================================

class Toast(ctk.CTkFrame):
    """Auto-dismissing overlay notification at the bottom-right of the window."""

    _COLORS = {
        "success": COLORS["success"],
        "error":   COLORS["danger"],
        "info":    COLORS["brand_blue_light"],
        "warning": COLORS["warning"],
    }

    def __init__(self, parent, message: str, style: str = "success", duration: int = 3000):
        root = parent.winfo_toplevel()
        color = self._COLORS.get(style, COLORS["brand_blue_light"])
        super().__init__(root, fg_color=color, corner_radius=8)

        ctk.CTkLabel(
            self,
            text=message,
            text_color=COLORS["text_primary"],
            font=("Roboto", 12),
        ).pack(padx=SPACING["xl"], pady=SPACING["md"])

        self.place(relx=1.0, rely=1.0, anchor="se", x=-SPACING["xl"], y=-SPACING["xl"])
        self.lift()
        self.after(duration, self._dismiss)

    def _dismiss(self):
        try:
            self.destroy()
        except Exception:
            pass


def show_toast(parent, message: str, style: str = "success", duration: int = 3000):
    """Show a non-blocking toast notification on the nearest toplevel."""
    Toast(parent, message, style, duration)
