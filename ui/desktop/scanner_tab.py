# ui/desktop/scanner_tab.py
"""
Barcode Scanner Tab — Warehouse Manager dedicated scan workspace.

Three modes:
  Αναζήτηση  — scan to look up serial / product info (read-only)
  Αποθήκη    — scan to register new serials; opens SerialModal pre-filled
  Ανάθεση    — scan to assign Available serials to a selected customer
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import urllib.parse
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from utils.db import get_conn

# ── Optional camera / decode libraries ────────────────────────────────────────
try:
    import cv2
    from pyzbar import pyzbar
    QR_AVAILABLE = True
except Exception:
    QR_AVAILABLE = False

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

_COOLDOWN = 2.5   # seconds before the same serial can re-trigger

_FMT = {
    "CODE128": "Code 128", "CODE39": "Code 39",
    "CODE93":  "Code 93",  "EAN13":  "EAN-13",   "EAN8":   "EAN-8",
    "UPCA":    "UPC-A",    "UPCE":   "UPC-E",    "I25":    "ITF-25",
    "PDF417":  "PDF417",   "CODABAR": "Codabar",
}

_SHARP_KERNEL = np.array([[-1, -1, -1],
                           [-1,  9, -1],
                           [-1, -1, -1]], dtype=np.float32)

_STATUS_COLORS = {
    "Available":  COLORS["success"],
    "Assigned":   COLORS["brand_blue_light"],
    "Faulty":     COLORS["danger"],
    "Διαθέσιμο":  COLORS["success"],
    "Ανατεθειμένο": COLORS["brand_blue_light"],
    "Ελαττωματικό": COLORS["danger"],
}


# =============================================================================
# BARCODE PARSER (self-contained — no import from modal)
# =============================================================================

def _parse(raw: str) -> Optional[Dict]:
    raw = raw.strip()
    if not raw:
        return None
    if raw.startswith("{"):
        try:
            d = json.loads(raw)
            if isinstance(d, dict) and any(k in d for k in ("serial", "sn", "serial_number")):
                d.setdefault("serial", d.get("sn") or d.get("serial_number", ""))
                return d
        except Exception:
            pass
    if "=" in raw and "&" in raw:
        try:
            flat = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
            sn = flat.get("serial") or flat.get("sn") or flat.get("serial_number")
            if sn:
                flat["serial"] = sn
                return flat
        except Exception:
            pass
    if "|" in raw:
        parts = [p.strip() for p in raw.split("|")]
        result: Dict = {"serial": parts[0]}
        for i, key in enumerate(["manufacturer", "model", "production_date", "color", "notes"], 1):
            if i < len(parts) and parts[i]:
                result[key] = parts[i]
        return result
    if ":" in raw:
        km = {
            "sn": "serial", "serial": "serial", "s/n": "serial", "serial_number": "serial",
            "manufacturer": "manufacturer", "mfr": "manufacturer", "brand": "manufacturer",
            "model": "model", "color": "color", "colour": "color",
            "date": "production_date", "notes": "notes",
        }
        lines = raw.replace("\r", "").split("\n")
        d: Dict = {}
        for line in lines:
            if ":" in line:
                k, _, v = line.partition(":")
                mapped = km.get(k.strip().lower())
                if mapped:
                    d[mapped] = v.strip()
        if "serial" in d:
            return d
        if len(lines) == 1:
            _, _, v = raw.partition(":")
            return {"serial": v.strip()}
    return {"serial": raw}


# =============================================================================
# CAMERA CANVAS
# =============================================================================

class _ScanCanvas(tk.Canvas):
    """Live camera feed with animated scan-line overlay and success flash."""

    _BRACKET = 32
    _THICK   = 3
    _STEP    = 0.015

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=COLORS["bg_base"],
                         highlightthickness=0, bd=0, **kw)
        self._photo = None
        self._img   = None
        self._pos   = 0.15
        self._dir   = 1
        self._flash = False
        self._rect: Optional[Tuple[int, int, int, int]] = None
        self._placeholder()
        self.bind("<Configure>", lambda _: self._overlay())

    def push_frame(self, pil_img: "Image.Image"):
        cw, ch = self.winfo_width(), self.winfo_height()
        if cw < 10 or ch < 10:
            return
        iw, ih = pil_img.size
        s = min(cw / iw, ch / ih)
        nw, nh = int(iw * s), int(ih * s)
        x0, y0 = (cw - nw) // 2, (ch - nh) // 2
        try:
            resample = Image.Resampling.BILINEAR
        except AttributeError:
            resample = Image.BILINEAR  # type: ignore
        photo = ImageTk.PhotoImage(pil_img.resize((nw, nh), resample))
        self._photo = photo
        self._rect  = (x0, y0, x0 + nw, y0 + nh)
        if self._img is None:
            self.delete("ph")
            self._img = self.create_image(x0, y0, anchor="nw", image=photo)
        else:
            self.coords(self._img, x0, y0)
            self.itemconfig(self._img, image=photo)
        self._pos += self._STEP * self._dir
        if self._pos >= 0.88:
            self._dir = -1
        elif self._pos <= 0.12:
            self._dir = 1
        self._overlay()

    def flash(self):
        self._flash = True
        self._overlay()
        self.after(220, self._end_flash)

    def _end_flash(self):
        self._flash = False
        self._overlay()

    def _overlay(self):
        self.delete("ov")
        if not self._rect:
            return
        x1, y1, x2, y2 = self._rect
        L, T, c = self._BRACKET, self._THICK, COLORS["nav_accent"]
        if self._flash:
            self.create_rectangle(x1, y1, x2, y2,
                                  fill="#00dd55", outline="",
                                  stipple="gray25", tags="ov")
        for cx, cy, dx, dy in [(x1,y1,1,1),(x2,y1,-1,1),(x1,y2,1,-1),(x2,y2,-1,-1)]:
            self.create_line(cx, cy, cx + dx*L, cy, fill=c, width=T, tags="ov")
            self.create_line(cx, cy, cx, cy + dy*L, fill=c, width=T, tags="ov")
        sy = y1 + int((y2 - y1) * self._pos)
        self.create_line(x1 + 14, sy, x2 - 14, sy, fill=c, width=2, tags="ov")

    def _placeholder(self):
        self.create_text(20, 20, anchor="nw",
                         text="Εκκίνηση κάμερας...",
                         fill=COLORS["text_muted"],
                         font=("Roboto", 13), tags="ph")


# =============================================================================
# DATABASE LAYER
# =============================================================================

class _ScannerDB:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def lookup(self, serial_number: str) -> Optional[Dict]:
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT s.id, s.serial_number, s.status, s.color, s.manufacturer,
                       s.product_id, s.customer_id,
                       p.name  AS product_name,
                       p.brand AS product_brand,
                       p.model AS product_model,
                       c.name  AS customer_name
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                LEFT JOIN customers c ON s.customer_id = c.id
                WHERE LOWER(s.serial_number) = LOWER(?)
            """, (serial_number,))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_customers(self) -> List[Dict]:
        with get_conn(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, name FROM customers ORDER BY name")
            return [dict(r) for r in cur.fetchall()]

    def assign(self, serial_id: int, customer_id: int) -> Tuple[bool, str]:
        try:
            with get_conn(self.db_path) as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE serials SET customer_id=?, status='Assigned', "
                    "updated_at=? WHERE id=?",
                    (customer_id, datetime.now().isoformat(), serial_id),
                )
                conn.commit()
            return True, "Ανατέθηκε επιτυχώς"
        except Exception as exc:
            return False, str(exc)

    def release(self, serial_id: int) -> Tuple[bool, str]:
        try:
            with get_conn(self.db_path) as conn:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE serials SET customer_id=NULL, status='Available', "
                    "updated_at=? WHERE id=?",
                    (datetime.now().isoformat(), serial_id),
                )
                conn.commit()
            return True, "Αποδόθηκε στο στόκ"
        except Exception as exc:
            return False, str(exc)


# =============================================================================
# SCANNER TAB
# =============================================================================

class ScannerTab(ctk.CTkFrame):
    """Dedicated barcode / QR scanning workspace."""

    MODES = ["Αναζήτηση", "Αποθήκη", "Ανάθεση"]

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db      = _ScannerDB(db_path)

        # scanner state
        self._mode    = "Αναζήτηση"
        self._paused  = False
        self._cam_idx = 0
        self._camera  = None
        self._thread: Optional[threading.Thread] = None
        self._scanning = False
        self._last: Dict[str, float] = {}

        # session data: list of result dicts
        self._session: List[Dict] = []
        self._customers: List[Dict] = []
        self._sel_customer: Optional[Dict] = None

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build()
        self.after(350, self._start_camera)

    # =========================================================================
    # BUILD
    # =========================================================================

    def _build(self):
        self._build_header()
        self._build_body()
        self._build_footer()
        self._set_mode("Αναζήτηση")

    # ── Header ────────────────────────────────────────────────────────────────

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=COLORS["bg_surface"],
                           height=66, corner_radius=0)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)

        ctk.CTkFrame(hdr, height=3, fg_color=COLORS["brand_red"],
                     corner_radius=0).pack(fill="x", side="top")

        row = ctk.CTkFrame(hdr, fg_color="transparent")
        row.pack(fill="both", expand=True, padx=SPACING["lg"])

        ctk.CTkLabel(
            row,
            text="▦   Σαρωτής Barcodes",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"],
        ).pack(side="left")

        # Mode pill group
        pill_bg = ctk.CTkFrame(row, fg_color=COLORS["bg_overlay"],
                               corner_radius=8)
        pill_bg.pack(side="left", padx=SPACING["xl"])
        self._mode_btns: Dict[str, ctk.CTkButton] = {}
        for m in self.MODES:
            b = ctk.CTkButton(
                pill_bg, text=m,
                width=96, height=30,
                fg_color="transparent",
                hover_color=COLORS["brand_blue"],
                text_color=COLORS["text_secondary"],
                font=("Roboto", FONT_SIZES["sm"]),
                corner_radius=6,
                command=lambda mv=m: self._set_mode(mv),
            )
            b.pack(side="left", padx=2, pady=2)
            self._mode_btns[m] = b

        # Right controls
        self._pause_btn = ctk.CTkButton(
            row, text="⏸  Παύση",
            width=100, height=32,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["warning"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._toggle_pause,
        )
        self._pause_btn.pack(side="right")

        self._cam_btn = ctk.CTkButton(
            row, text="⇄  Κάμ 0",
            width=100, height=32,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["brand_blue"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._next_camera,
        )
        self._cam_btn.pack(side="right", padx=(0, SPACING["sm"]))

        self._hdr_stats = ctk.CTkLabel(
            row,
            text="0 σαρώθηκαν",
            fg_color=COLORS["bg_overlay"],
            text_color=COLORS["text_muted"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
        )
        self._hdr_stats.pack(side="right", padx=(0, SPACING["lg"]))

        # ── Body ──────────────────────────────────────────────────────────────────

    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew",
                  padx=SPACING["lg"], pady=SPACING["md"])
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=55)
        body.grid_columnconfigure(1, weight=0)
        body.grid_columnconfigure(2, weight=45)

        self._build_camera_panel(body)

        ctk.CTkFrame(body, width=1, fg_color=COLORS["border"]).grid(
            row=0, column=1, sticky="ns", padx=SPACING["md"])

        self._build_info_panel(body)

    # ── Camera panel (left) ───────────────────────────────────────────────────

    def _build_camera_panel(self, parent):
        left = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"],
                            corner_radius=10)
        left.grid(row=0, column=0, sticky="nsew")
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Camera canvas
        self._canvas = _ScanCanvas(left)
        self._canvas.grid(row=0, column=0, sticky="nsew",
                          padx=SPACING["sm"], pady=SPACING["sm"])

        # Last-result card
        self._result_outer = ctk.CTkFrame(
            left, fg_color=COLORS["bg_elevated"], corner_radius=8)
        self._result_outer.grid(row=1, column=0, sticky="ew",
                                padx=SPACING["sm"], pady=(0, SPACING["sm"]))
        self._result_outer.grid_columnconfigure(0, weight=1)
        self._show_result_empty()

        # Status bar
        sb = ctk.CTkFrame(left, fg_color=COLORS["bg_overlay"],
                          height=30, corner_radius=0)
        sb.grid(row=2, column=0, sticky="ew")
        sb.grid_propagate(False)
        self._status_lbl = ctk.CTkLabel(
            sb,
            text="Έτοιμο — σκανάρετε ένα barcode ή QR code",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self._status_lbl.pack(fill="x", padx=SPACING["md"])

    # ── Info panel (right) ────────────────────────────────────────────────────

    def _build_info_panel(self, parent):
        right = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"],
                             corner_radius=10)
        right.grid(row=0, column=2, sticky="nsew")
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)

        # Panel header
        phdr = ctk.CTkFrame(right, fg_color=COLORS["bg_elevated"],
                            height=46, corner_radius=0)
        phdr.grid(row=0, column=0, sticky="ew")
        phdr.grid_propagate(False)
        self._log_count_lbl = ctk.CTkLabel(
            phdr,
            text="Ιστορικό σεσιόν",
            font=("Roboto", FONT_SIZES["base"], "bold"),
            text_color=COLORS["text_primary"],
        )
        self._log_count_lbl.pack(side="left", padx=SPACING["md"])
        ctk.CTkButton(
            phdr, text="✕ Καθαρισμός",
            width=96, height=28,
            fg_color="transparent",
            hover_color=COLORS["danger"],
            border_color=COLORS["danger"],
            border_width=1,
            text_color=COLORS["danger"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._clear_session,
        ).pack(side="right", padx=SPACING["md"])

        # Customer selector (Ανάθεση mode)
        self._assign_zone = ctk.CTkFrame(right, fg_color=COLORS["bg_elevated"],
                                         corner_radius=0)
        self._assign_zone.grid(row=1, column=0, sticky="ew")
        self._assign_zone.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self._assign_zone,
            text="Ανάθεση σε πελάτη:",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=SPACING["md"], pady=(SPACING["sm"], 0))
        self._cust_search_var = ctk.StringVar()
        self._cust_entry = ctk.CTkEntry(
            self._assign_zone,
            textvariable=self._cust_search_var,
            placeholder_text="Αναζήτηση πελάτη...",
            fg_color=COLORS["bg_overlay"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["base"]),
            height=34,
        )
        self._cust_entry.grid(row=1, column=0, sticky="ew",
                              padx=SPACING["md"], pady=(SPACING["xs"], 2))

        self._cust_selected_lbl = ctk.CTkLabel(
            self._assign_zone,
            text="",
            font=("Roboto", FONT_SIZES["sm"], "bold"),
            text_color=COLORS["success"],
            anchor="w",
        )
        self._cust_selected_lbl.grid(row=2, column=0, sticky="w",
                                     padx=SPACING["md"])

        self._cust_dropdown = ctk.CTkScrollableFrame(
            self._assign_zone,
            fg_color=COLORS["bg_overlay"],
            corner_radius=6,
            height=110,
        )
        self._cust_dropdown.grid(row=3, column=0, sticky="ew",
                                 padx=SPACING["md"], pady=(2, SPACING["sm"]))
        self._cust_dropdown.grid_columnconfigure(0, weight=1)
        self._cust_dropdown.grid_remove()

        self._cust_search_var.trace_add("write", self._on_cust_search)
        self._assign_zone.grid_remove()

        # Session log (scrollable)
        self._log_scroll = ctk.CTkScrollableFrame(
            right, fg_color="transparent", corner_radius=0)
        self._log_scroll.grid(row=2, column=0, sticky="nsew",
                              padx=SPACING["xs"], pady=SPACING["xs"])
        self._log_scroll.grid_columnconfigure(0, weight=1)

        # Bottom stats strip
        sbar = ctk.CTkFrame(right, fg_color=COLORS["bg_elevated"],
                            height=34, corner_radius=0)
        sbar.grid(row=3, column=0, sticky="ew")
        sbar.grid_propagate(False)
        self._st_total = ctk.CTkLabel(sbar, text="Σύνολο: 0",
            font=("Roboto", FONT_SIZES["xs"]), text_color=COLORS["text_muted"])
        self._st_total.pack(side="left", padx=SPACING["md"])
        self._st_found = ctk.CTkLabel(sbar, text="Βρέθηκαν: 0",
            font=("Roboto", FONT_SIZES["xs"]), text_color=COLORS["success"])
        self._st_found.pack(side="left", padx=(0, SPACING["md"]))
        self._st_new = ctk.CTkLabel(sbar, text="Νέα: 0",
            font=("Roboto", FONT_SIZES["xs"]), text_color=COLORS["warning"])
        self._st_new.pack(side="left")

        self._refresh_log()

    # ── Footer ────────────────────────────────────────────────────────────────

    def _build_footer(self):
        footer = ctk.CTkFrame(self, fg_color=COLORS["bg_surface"],
                              height=62, corner_radius=0)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_propagate(False)

        inner = ctk.CTkFrame(footer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=SPACING["lg"])

        ctk.CTkLabel(
            inner, text="Χειροκίνητα:",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"],
        ).pack(side="left", pady=SPACING["md"])

        self._manual_var = ctk.StringVar()
        self._manual_entry = ctk.CTkEntry(
            inner,
            textvariable=self._manual_var,
            placeholder_text="Σειριακός αριθμός ή barcode payload...",
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            height=36,
            font=("Roboto", FONT_SIZES["base"]),
            width=320,
        )
        self._manual_entry.pack(side="left", padx=SPACING["md"])
        self._manual_entry.bind("<Return>", lambda _: self._manual_scan())

        ctk.CTkButton(
            inner, text="↳  Σάρωση",
            width=100, height=36,
            fg_color=COLORS["brand_blue"],
            hover_color=COLORS["brand_blue_light"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._manual_scan,
        ).pack(side="left")

        # Hint label on right
        self._hint_lbl = ctk.CTkLabel(
            inner,
            text="",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_muted"],
        )
        self._hint_lbl.pack(side="right")
        self._update_hint()

    # =========================================================================
    # MODE
    # =========================================================================

    def _set_mode(self, mode: str):
        self._mode = mode
        for m, btn in self._mode_btns.items():
            if m == mode:
                btn.configure(fg_color=COLORS["brand_blue"],
                              text_color=COLORS["text_primary"])
            else:
                btn.configure(fg_color="transparent",
                              text_color=COLORS["text_secondary"])

        if mode == "Ανάθεση":
            self._assign_zone.grid()
            self._customers = self.db.get_customers()
            self._cust_search_var.set("")
            self._cust_selected_lbl.configure(text="")
            self._cust_dropdown.grid_remove()
            self._sel_customer = None
        else:
            self._assign_zone.grid_remove()

        self._update_hint()
        # Refresh result card to show new action buttons
        if self._session:
            self._show_result(self._session[-1])

    def _on_cust_search(self, *_):
        if getattr(self, "_selecting", False):
            return
        term = self._cust_search_var.get().strip().lower()
        for w in self._cust_dropdown.winfo_children():
            w.destroy()
        if not term:
            self._cust_dropdown.grid_remove()
            self._sel_customer = None
            self._cust_selected_lbl.configure(text="")
            return
        matches = [c for c in self._customers if term in c["name"].lower()]
        if not matches:
            ctk.CTkLabel(
                self._cust_dropdown,
                text="Δεν βρέθηκαν αποτελέσματα",
                text_color=COLORS["text_muted"],
                font=("Roboto", FONT_SIZES["sm"]),
            ).pack(fill="x", padx=SPACING["sm"], pady=SPACING["sm"])
        else:
            for c in matches[:8]:
                ctk.CTkButton(
                    self._cust_dropdown,
                    text=c["name"],
                    anchor="w",
                    fg_color="transparent",
                    hover_color=COLORS["brand_blue"],
                    text_color=COLORS["text_primary"],
                    font=("Roboto", FONT_SIZES["sm"]),
                    height=28,
                    corner_radius=4,
                    command=lambda cust=c: self._select_customer(cust),
                ).pack(fill="x", padx=2, pady=1)
        self._cust_dropdown.grid()

    def _select_customer(self, cust: Dict):
        self._sel_customer = cust
        self._selecting = True
        self._cust_search_var.set(cust["name"])
        self._selecting = False
        self._cust_dropdown.grid_remove()
        self._cust_selected_lbl.configure(text=f"✓  {cust['name']}")

    def _update_hint(self):
        hints = {
            "Αναζήτηση": "Σάρωση → εμφάνιση πληροφοριών σειριακού",
            "Αποθήκη":   "Σάρωση → άνοιγμα φόρμας καταχώρισης νέου σειριακού",
            "Ανάθεση":   "Επιλέξτε πελάτη → σαρώστε σειριακούς για ανάθεση",
        }
        self._hint_lbl.configure(text=hints.get(self._mode, ""))

    # =========================================================================
    # CAMERA
    # =========================================================================

    def _start_camera(self):
        if not QR_AVAILABLE:
            self._canvas.delete("all")
            self._canvas.create_text(
                20, 20, anchor="nw",
                text="cv2 / pyzbar δεν εντοπίστηκαν.\n"
                     "pip install opencv-python pyzbar",
                fill=COLORS["danger"], font=("Roboto", 12),
            )
            return
        self._stop_camera()
        try:
            cam = cv2.VideoCapture(self._cam_idx, cv2.CAP_DSHOW)
            if not cam.isOpened():
                cam = cv2.VideoCapture(self._cam_idx)
            if not cam.isOpened():
                raise RuntimeError(f"Κάμερα {self._cam_idx} δεν ανοίγει")
            cam.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
            cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            cam.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            self._camera   = cam
            self._scanning = True
            self._thread   = threading.Thread(target=self._cam_loop, daemon=True)
            self._thread.start()
            self._set_status("Κάμερα ενεργή — σκανάρετε ένα barcode",
                             COLORS["text_secondary"])
        except Exception as exc:
            self._canvas.delete("all")
            self._canvas.create_text(
                20, 20, anchor="nw",
                text=f"Σφάλμα κάμερας:\n{exc}",
                fill=COLORS["danger"], font=("Roboto", 12),
            )

    def _stop_camera(self):
        self._scanning = False
        if self._camera:
            self._camera.release()
            self._camera = None
        if self._thread:
            self._thread.join(timeout=1.5)
            self._thread = None

    def _next_camera(self):
        self._cam_idx = (self._cam_idx + 1) % 4
        self._cam_btn.configure(text=f"⇄  Κάμ {self._cam_idx}")
        self.after(60, self._start_camera)

    def _toggle_pause(self):
        self._paused = not self._paused
        if self._paused:
            self._pause_btn.configure(text="▶  Συνέχεια",
                                      hover_color=COLORS["success"])
            self._set_status("⏸  Σε παύση — πατήστε Συνέχεια",
                             COLORS["warning"])
        else:
            self._pause_btn.configure(text="⏸  Παύση",
                                      hover_color=COLORS["warning"])
            self._set_status("Σκανάρετε ένα barcode ή QR code",
                             COLORS["text_secondary"])

    def _cam_loop(self):
        if not (QR_AVAILABLE and PIL_AVAILABLE):
            return
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        while self._scanning and self._camera:
            ok, frame = self._camera.read()
            if not ok:
                time.sleep(0.05)
                continue
            if not self._paused:
                gray     = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                enhanced = clahe.apply(gray)
                codes = (pyzbar.decode(enhanced)
                         or pyzbar.decode(gray)
                         or pyzbar.decode(cv2.filter2D(enhanced, -1, _SHARP_KERNEL)))
                for code in codes:
                    if code.type == "QRCODE":
                        continue
                    raw = code.data.decode("utf-8", errors="replace").strip()
                    fmt = _FMT.get(code.type, code.type)
                    self._on_raw(raw, fmt)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil = Image.fromarray(rgb)
            if self._scanning and self.winfo_exists():
                self.after(0, self._canvas.push_frame, pil)
            time.sleep(0.033)

    # =========================================================================
    # SCAN HANDLING
    # =========================================================================

    def _on_raw(self, raw: str, fmt: str):
        """Called from camera thread on each decoded code."""
        parsed = _parse(raw)
        if not parsed:
            return
        serial = parsed.get("serial", "").strip()
        if not serial:
            return
        now  = time.time()
        last = self._last.get(serial, 0)
        if now - last < _COOLDOWN:
            return
        self._last[serial] = now
        self.after(0, self._process_scan, serial, fmt, parsed)

    def _process_scan(self, serial: str, fmt: str, payload: Dict):
        """Run on main thread — lookup DB, update UI, act on mode."""
        # If already in session, just flash and show existing — no duplicate entry
        existing = next((r for r in self._session if r["serial"] == serial), None)
        if existing:
            self._canvas.flash()
            self._show_result(existing)
            return

        db_row   = self.db.lookup(serial)
        ts       = datetime.now().strftime("%H:%M:%S")
        record   = {
            "serial":    serial,
            "fmt":       fmt,
            "ts":        ts,
            "found":     db_row is not None,
            "db":        db_row or {},
            "payload":   payload,
            "action":    "",   # filled in by mode handler
        }

        if db_row:
            self._canvas.flash()
            status_msg = (f"✓  {serial}  —  "
                          f"{db_row.get('product_name','')  or 'Άγνωστο προϊόν'}")
            self._set_status(status_msg, COLORS["success"])
        else:
            status_msg = f"✗  {serial}  —  Δεν βρέθηκε στη βάση"
            self._set_status(status_msg, COLORS["warning"])

        self._maybe_auto_act(record)
        self._session.append(record)
        self._show_result(record)
        self._refresh_log()
        self.after(3000, lambda: self._set_status(
            "Σκανάρετε ένα barcode ή QR code", COLORS["text_secondary"])
            if self.winfo_exists() else None)

    def _maybe_auto_act(self, record: Dict):
        """Perform automatic action based on current mode."""
        if self._mode == "Ανάθεση" and record["found"]:
            db = record["db"]
            status = db.get("status", "")
            if status in ("Available", "Διαθέσιμο") and self._sel_customer:
                ok, msg = self.db.assign(db["id"], self._sel_customer["id"])
                record["action"] = f"Ανατέθηκε → {self._sel_customer['name']}" if ok else f"Σφάλμα: {msg}"
                # Re-fetch to get updated info
                record["db"] = self.db.lookup(record["serial"]) or db

    # =========================================================================
    # MANUAL SCAN
    # =========================================================================

    def _manual_scan(self):
        raw = self._manual_var.get().strip()
        if not raw:
            return
        parsed = _parse(raw)
        if not parsed or not parsed.get("serial"):
            messagebox.showerror("Σφάλμα", "Μη έγκυρη τιμή.", parent=self)
            return
        self._manual_entry.delete(0, "end")
        self._process_scan(parsed["serial"], "Χειροκίνητη", parsed)

    # =========================================================================
    # RESULT CARD  (below camera)
    # =========================================================================

    def _show_result_empty(self):
        for w in self._result_outer.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self._result_outer,
            text="Σκανάρετε ένα barcode ή QR code για να δείτε πληροφορίες",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_muted"],
            justify="center",
        ).grid(row=0, column=0, pady=SPACING["xl"], padx=SPACING["xl"])

    def _show_result(self, record: Dict):
        for w in self._result_outer.winfo_children():
            w.destroy()

        self._result_outer.grid_columnconfigure(0, weight=1)
        inner = ctk.CTkFrame(self._result_outer, fg_color="transparent")
        inner.grid(row=0, column=0, sticky="ew", padx=SPACING["md"], pady=SPACING["md"])
        inner.grid_columnconfigure(0, weight=1)

        db    = record["db"]
        found = record["found"]
        sn    = record["serial"]
        fmt   = record["fmt"]

        # ── Row 0: serial + format badge ─────────────────────────────────────
        top = ctk.CTkFrame(inner, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(0, weight=1)

        icon = "✓" if found else "✗"
        icon_color = COLORS["success"] if found else COLORS["danger"]
        ctk.CTkLabel(
            top,
            text=f"{icon}  {sn}",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=icon_color,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if fmt:
            ctk.CTkLabel(
                top,
                text=f"  {fmt}  ",
                fg_color=COLORS["brand_blue"],
                text_color=COLORS["text_primary"],
                font=("Roboto", FONT_SIZES["xs"], "bold"),
                corner_radius=4,
            ).grid(row=0, column=1, padx=(SPACING["sm"], 0))

        # ── Row 1: product / status info ─────────────────────────────────────
        if found:
            pname  = db.get("product_name") or "Άγνωστο προϊόν"
            pbrand = db.get("product_brand") or ""
            detail = f"{pname}  —  {pbrand}" if pbrand else pname

            ctk.CTkLabel(
                inner,
                text=detail,
                font=("Roboto", FONT_SIZES["base"]),
                text_color=COLORS["text_primary"],
                anchor="w",
            ).grid(row=1, column=0, sticky="w", pady=(SPACING["xs"], 0))

            status      = db.get("status", "")
            status_col  = _STATUS_COLORS.get(status, COLORS["text_muted"])
            cust_name   = db.get("customer_name") or ""
            status_line = f"●  {status}" + (f"  →  {cust_name}" if cust_name else "")

            ctk.CTkLabel(
                inner,
                text=status_line,
                font=("Roboto", FONT_SIZES["sm"]),
                text_color=status_col,
                anchor="w",
            ).grid(row=2, column=0, sticky="w", pady=(SPACING["xs"], SPACING["sm"]))

        else:
            ctk.CTkLabel(
                inner,
                text="Δεν βρέθηκε στη βάση δεδομένων",
                font=("Roboto", FONT_SIZES["base"]),
                text_color=COLORS["text_muted"],
                anchor="w",
            ).grid(row=1, column=0, sticky="w",
                   pady=(SPACING["xs"], SPACING["sm"]))

        # ── Action row ────────────────────────────────────────────────────────
        if record.get("action"):
            ctk.CTkLabel(
                inner,
                text=f"⚡  {record['action']}",
                font=("Roboto", FONT_SIZES["sm"]),
                text_color=COLORS["success"],
                anchor="w",
            ).grid(row=3, column=0, sticky="w")
        else:
            self._render_result_actions(inner, row=3, record=record)

    def _render_result_actions(self, parent, row: int, record: Dict):
        btn_row = ctk.CTkFrame(parent, fg_color="transparent")
        btn_row.grid(row=row, column=0, sticky="w", pady=(SPACING["xs"], 0))

        db    = record["db"]
        found = record["found"]
        sn    = record["serial"]

        def _btn(text, color, hover, cmd):
            ctk.CTkButton(
                btn_row, text=text,
                width=130, height=30,
                fg_color=color, hover_color=hover,
                text_color=COLORS["text_primary"],
                font=("Roboto", FONT_SIZES["sm"]),
                corner_radius=6,
                command=cmd,
            ).pack(side="left", padx=(0, SPACING["sm"]))

        if not found:
            # Not in DB → offer to register
            _btn("+ Καταχώριση στο Στόκ",
                 COLORS["brand_blue"], COLORS["brand_blue_light"],
                 lambda: self._open_serial_modal(sn, record["payload"]))

        else:
            status = db.get("status", "")
            sid    = db.get("id")

            if status in ("Available", "Διαθέσιμο"):
                _btn("👤  Ανάθεση σε Πελάτη",
                     COLORS["brand_blue"], COLORS["brand_blue_light"],
                     lambda r=record: self._assign_dialog(r))
                _btn("✎  Επεξεργασία",
                     COLORS["bg_overlay"], COLORS["bg_elevated"],
                     lambda r=record: self._open_serial_view(r))

            elif status in ("Assigned", "Ανατεθειμένο"):
                _btn("↩  Απόδοση στο Στόκ",
                     COLORS["warning"], COLORS["danger"],
                     lambda r=record: self._release_action(r))
                _btn("👁  Προβολή",
                     COLORS["bg_overlay"], COLORS["bg_elevated"],
                     lambda r=record: self._open_serial_view(r))

            else:
                _btn("👁  Προβολή",
                     COLORS["bg_overlay"], COLORS["bg_elevated"],
                     lambda r=record: self._open_serial_view(r))

    # =========================================================================
    # SESSION LOG
    # =========================================================================

    def _refresh_log(self):
        for w in self._log_scroll.winfo_children():
            w.destroy()

        count = len(self._session)
        found = sum(1 for r in self._session if r["found"])
        new_  = count - found

        self._log_count_lbl.configure(
            text=f"Ιστορικό σεσιόν  ({count})")
        self._hdr_stats.configure(text=f"{count} σαρώθηκαν")
        self._st_total.configure(text=f"Σύνολο: {count}")
        self._st_found.configure(text=f"Βρέθηκαν: {found}")
        self._st_new.configure(text=f"Νέα: {new_}")

        if count == 0:
            ctk.CTkLabel(
                self._log_scroll,
                text="Δεν υπάρχουν σαρώσεις σε αυτή τη σεσιόν",
                font=("Roboto", FONT_SIZES["sm"]),
                text_color=COLORS["text_muted"],
                justify="center",
            ).pack(pady=SPACING["xl"])
            return

        for record in reversed(self._session):
            self._render_log_item(record)

    def _render_log_item(self, record: Dict):
        found  = record["found"]
        db     = record["db"]
        sn     = record["serial"]
        ts     = record["ts"]
        fmt    = record["fmt"]
        action = record.get("action", "")
        status = db.get("status", "") if found else ""

        card = ctk.CTkFrame(
            self._log_scroll,
            fg_color=COLORS["bg_elevated"],
            corner_radius=6,
        )
        card.pack(fill="x", pady=(0, SPACING["xs"]), padx=2)
        card.grid_columnconfigure(1, weight=1)

        # Status dot
        dot_col = COLORS["success"] if found else COLORS["warning"]
        ctk.CTkLabel(card, text="●", font=("Roboto", 10),
                     text_color=dot_col).grid(
            row=0, column=0, rowspan=2, padx=(SPACING["sm"], SPACING["xs"]), pady=SPACING["sm"])

        # Serial
        ctk.CTkLabel(
            card,
            text=sn if len(sn) <= 22 else sn[:20] + "…",
            font=("Roboto", FONT_SIZES["sm"], "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(row=0, column=1, sticky="w", pady=(SPACING["sm"], 0))

        # Sub-line
        if found:
            pname = db.get("product_name") or "Άγνωστο"
            sub   = action if action else pname
            sub_c = COLORS["success"] if action else COLORS["text_secondary"]
        else:
            sub   = action if action else "Δεν βρέθηκε"
            sub_c = COLORS["success"] if action else COLORS["text_muted"]

        ctk.CTkLabel(
            card,
            text=sub if len(sub) <= 30 else sub[:28] + "…",
            font=("Roboto", FONT_SIZES["xs"]),
            text_color=sub_c,
            anchor="w",
        ).grid(row=1, column=1, sticky="w", pady=(0, SPACING["sm"]))

        # Right side: format + time + remove
        right = ctk.CTkFrame(card, fg_color="transparent")
        right.grid(row=0, column=2, rowspan=2, padx=SPACING["sm"])

        if fmt and fmt != "Χειροκίνητη":
            ctk.CTkLabel(
                right,
                text=f"  {fmt}  ",
                fg_color=COLORS["bg_overlay"],
                text_color=COLORS["text_muted"],
                font=("Roboto", FONT_SIZES["xs"]),
                corner_radius=3,
            ).pack(anchor="e")

        ctk.CTkLabel(
            right,
            text=ts,
            font=("Roboto", FONT_SIZES["xs"]),
            text_color=COLORS["text_muted"],
        ).pack(anchor="e", pady=(SPACING["xs"], 0))

        ctk.CTkButton(
            right, text="✕",
            width=22, height=22,
            fg_color="transparent",
            hover_color=COLORS["danger"],
            text_color=COLORS["text_muted"],
            font=("Roboto", FONT_SIZES["xs"]),
            corner_radius=4,
            command=lambda r=record: self._remove_record(r),
        ).pack(anchor="e", pady=(SPACING["xs"], 0))

    # =========================================================================
    # ACTIONS
    # =========================================================================

    def _assign_dialog(self, record: Dict):
        """Open a small inline assignment dialog."""
        if self._mode == "Ανάθεση" and self._sel_customer:
            # Auto-assign without dialog
            db  = record["db"]
            ok, msg = self.db.assign(db["id"], self._sel_customer["id"])
            if ok:
                record["action"] = f"Ανατέθηκε → {self._sel_customer['name']}"
                record["db"]     = self.db.lookup(record["serial"]) or record["db"]
                self._show_result(record)
                self._refresh_log()
            else:
                messagebox.showerror("Σφάλμα", msg, parent=self)
            return

        # Modal customer picker
        dlg = ctk.CTkToplevel(self)
        dlg.title("Ανάθεση σε Πελάτη")
        dlg.geometry("360x180")
        dlg.configure(fg_color=COLORS["bg_surface"])
        dlg.transient(self)
        dlg.grab_set()

        customers = self.db.get_customers()
        names     = [c["name"] for c in customers]

        ctk.CTkLabel(dlg,
            text=f"Ανάθεση σειριακού:  {record['serial']}",
            font=("Roboto", FONT_SIZES["base"], "bold"),
            text_color=COLORS["text_primary"],
        ).pack(padx=SPACING["xl"], pady=(SPACING["xl"], SPACING["sm"]))

        var = ctk.StringVar(value=names[0] if names else "")
        combo = ctk.CTkComboBox(dlg, variable=var, values=names,
                                fg_color=COLORS["bg_elevated"],
                                border_color=COLORS["border"],
                                text_color=COLORS["text_primary"],
                                height=34)
        combo.pack(fill="x", padx=SPACING["xl"])

        def _do():
            name = var.get()
            cust = next((c for c in customers if c["name"] == name), None)
            if not cust:
                return
            db   = record["db"]
            ok, msg = self.db.assign(db["id"], cust["id"])
            if ok:
                record["action"] = f"Ανατέθηκε → {cust['name']}"
                record["db"]     = self.db.lookup(record["serial"]) or record["db"]
                self._show_result(record)
                self._refresh_log()
                dlg.destroy()
            else:
                messagebox.showerror("Σφάλμα", msg, parent=dlg)

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        ctk.CTkButton(btn_row, text="Ακύρωση", width=100, height=34,
                      fg_color=COLORS["bg_elevated"],
                      text_color=COLORS["text_secondary"],
                      command=dlg.destroy).pack(side="left")
        ctk.CTkButton(btn_row, text="✓  Ανάθεση", width=130, height=34,
                      fg_color=COLORS["success"],
                      hover_color=COLORS["success_hover"],
                      text_color=COLORS["text_primary"],
                      command=_do).pack(side="right")

    def _release_action(self, record: Dict):
        db = record["db"]
        sn = record["serial"]
        if messagebox.askyesno(
            "Απόδοση",
            f"Απόδοση του {sn} στο ελεύθερο στόκ;\n"
            f"Θα αποσυνδεθεί από τον πελάτη.",
            parent=self,
        ):
            ok, msg = self.db.release(db["id"])
            if ok:
                record["action"] = "Αποδόθηκε στο στόκ"
                record["db"]     = self.db.lookup(sn) or record["db"]
                self._show_result(record)
                self._refresh_log()
            else:
                messagebox.showerror("Σφάλμα", msg, parent=self)

    def _open_serial_modal(self, serial: str, payload: Dict):
        """Quick-register dialog for a serial not yet in the DB."""
        dlg = ctk.CTkToplevel(self)
        dlg.title("Καταχώριση Σειριακού")
        dlg.geometry("420x340")
        dlg.configure(fg_color=COLORS["bg_surface"])
        dlg.transient(self)
        dlg.grab_set()

        ctk.CTkLabel(dlg,
            text="Καταχώριση νέου σειριακού",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"],
        ).pack(padx=SPACING["xl"], pady=(SPACING["xl"], SPACING["sm"]))

        form = ctk.CTkFrame(dlg, fg_color="transparent")
        form.pack(fill="x", padx=SPACING["xl"])
        form.grid_columnconfigure(1, weight=1)

        def _row(label, row, placeholder="", default=""):
            ctk.CTkLabel(form, text=label,
                         font=("Roboto", FONT_SIZES["sm"]),
                         text_color=COLORS["text_secondary"],
                         anchor="w").grid(row=row, column=0, sticky="w",
                                         pady=(SPACING["xs"], 0), padx=(0, SPACING["md"]))
            e = ctk.CTkEntry(form,
                             placeholder_text=placeholder,
                             fg_color=COLORS["bg_elevated"],
                             border_color=COLORS["border"],
                             text_color=COLORS["text_primary"],
                             height=32,
                             font=("Roboto", FONT_SIZES["base"]))
            e.grid(row=row, column=1, sticky="ew", pady=(SPACING["xs"], 0))
            if default:
                e.insert(0, default)
            return e

        e_sn  = _row("Σειριακός:", 0, default=serial)
        e_mfr = _row("Κατασκευαστής:", 1, default=payload.get("manufacturer", ""))
        e_col = _row("Χρώμα:", 2, default=payload.get("color", ""))

        # Product selector
        ctk.CTkLabel(form, text="Προϊόν:",
                     font=("Roboto", FONT_SIZES["sm"]),
                     text_color=COLORS["text_secondary"],
                     anchor="w").grid(row=3, column=0, sticky="w",
                                     pady=(SPACING["sm"], 0), padx=(0, SPACING["md"]))
        try:
            with get_conn(self.db_path) as conn:
                prods = [dict(r) for r in conn.cursor().execute(
                    "SELECT id, name, brand FROM products ORDER BY name").fetchall()]
        except Exception:
            prods = []
        prod_names = [f"{p['name']} ({p.get('brand','')})".strip("()") for p in prods]
        prod_var = ctk.StringVar(value=prod_names[0] if prod_names else "—")
        ctk.CTkComboBox(form, variable=prod_var,
                        values=prod_names if prod_names else ["—"],
                        fg_color=COLORS["bg_elevated"],
                        border_color=COLORS["border"],
                        text_color=COLORS["text_primary"],
                        height=32).grid(row=3, column=1, sticky="ew",
                                        pady=(SPACING["sm"], 0))

        def _save():
            sn_val = e_sn.get().strip()
            if not sn_val:
                messagebox.showerror("Σφάλμα", "Εισάγετε σειριακό αριθμό.", parent=dlg)
                return
            idx = prod_names.index(prod_var.get()) if prod_var.get() in prod_names else -1
            if idx < 0 or not prods:
                messagebox.showerror("Σφάλμα", "Επιλέξτε προϊόν.", parent=dlg)
                return
            pid = prods[idx]["id"]
            try:
                with get_conn(self.db_path) as conn:
                    conn.cursor().execute(
                        "INSERT INTO serials (serial_number, product_id, manufacturer, "
                        "color, status) VALUES (?,?,?,?,'Available')",
                        (sn_val, pid, e_mfr.get().strip(), e_col.get().strip()),
                    )
                    conn.commit()
                # Update session record
                rec = next((r for r in self._session
                            if r["serial"] == serial), None)
                if rec:
                    rec["action"] = "Καταχωρίστηκε στο στόκ"
                    rec["found"]  = True
                    rec["db"]     = self.db.lookup(sn_val) or {}
                    self._show_result(rec)
                    self._refresh_log()
                dlg.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Σφάλμα",
                    "Ο σειριακός υπάρχει ήδη στη βάση.", parent=dlg)
            except Exception as exc:
                messagebox.showerror("Σφάλμα", str(exc), parent=dlg)

        brow = ctk.CTkFrame(dlg, fg_color="transparent")
        brow.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        ctk.CTkButton(brow, text="Ακύρωση", width=100, height=36,
                      fg_color=COLORS["bg_elevated"],
                      text_color=COLORS["text_secondary"],
                      command=dlg.destroy).pack(side="left")
        ctk.CTkButton(brow, text="✓  Αποθήκευση", width=140, height=36,
                      fg_color=COLORS["success"], hover_color=COLORS["success_hover"],
                      text_color=COLORS["text_primary"],
                      command=_save).pack(side="right")

    def _open_serial_view(self, record: Dict):
        """Open SerialModal for an existing serial (navigate to its product)."""
        db = record["db"]
        pid = db.get("product_id")
        if not pid:
            messagebox.showinfo("Πληροφορία",
                "Δεν βρέθηκε συνδεδεμένο προϊόν.", parent=self)
            return
        try:
            from ui.desktop.serial_modal import SerialModal
            modal = SerialModal(
                self,
                product_id=pid,
                product_name=db.get("product_name", ""),
                product_brand=db.get("product_brand", ""),
                db_path=self.db_path,
            )
            modal.focus()
        except Exception as exc:
            messagebox.showerror("Σφάλμα", str(exc), parent=self)

    # =========================================================================
    # SESSION
    # =========================================================================

    def _remove_record(self, record: Dict):
        self._session = [r for r in self._session if r is not record]
        if self._session:
            self._show_result(self._session[-1])
        else:
            self._show_result_empty()
        self._refresh_log()

    def _clear_session(self):
        if not self._session:
            return
        if messagebox.askyesno("Καθαρισμός",
                               "Καθαρισμός ολόκληρης της σεσιόν σάρωσης;",
                               parent=self):
            self._session.clear()
            self._last.clear()
            self._show_result_empty()
            self._refresh_log()

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _set_status(self, text: str, color: str = ""):
        if self.winfo_exists() and hasattr(self, "_status_lbl"):
            kw = {"text": text}
            if color:
                kw["text_color"] = color
            self._status_lbl.configure(**kw)

    def destroy(self):
        self._stop_camera()
        super().destroy()
