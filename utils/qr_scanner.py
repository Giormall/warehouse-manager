# utils/qr_scanner.py
"""
Barcode Scanner — Warehouse Manager
Redesigned: themed, canvas overlay, animated scan line, pause/resume, badge cards.

Supported barcode formats (via pyzbar):
    Code128, Code39, Code93, EAN-13, EAN-8,
    UPC-A, UPC-E, PDF417, I25, Codabar

Data formats understood by the parser:
    JSON    {"serial":"X","manufacturer":"Y","color":"White",...}
    Pipe    SERIAL|MANUFACTURER|MODEL|DATE
    URL-QS  serial=X&manufacturer=Y&color=White
    Colon   SN:X  or  SERIAL:X  (multi-line supported)
    Plain   X  (treated as serial number)
"""

import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox
from typing import Optional, Dict, Callable
import json
import threading
import time
from datetime import datetime
import urllib.parse

import numpy as np

# Use the app theme; fall back to bare constants when imported outside the UI
# (e.g. unit tests, server process).
try:
    from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
except ImportError:
    COLORS = {
        "bg_base": "#0d1117", "bg_surface": "#111827", "bg_elevated": "#1a2535",
        "bg_overlay": "#1f2d40", "brand_blue": "#1a5a96", "brand_blue_light": "#2589d0",
        "brand_red": "#d81f15", "nav_accent": "#2589d0",
        "success": "#16a34a", "success_hover": "#15803d",
        "danger": "#d81f15", "danger_hover": "#b91c1c", "warning": "#d97706",
        "text_primary": "#f1f5f9", "text_secondary": "#94a3b8", "text_muted": "#475569",
        "border": "#1e3a52",
    }
    SPACING    = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "2xl": 32}
    FONT_SIZES = {"xs": 10, "sm": 12, "base": 13, "lg": 14, "xl": 16, "2xl": 18}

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

_FORMAT_LABELS = {
    "CODE128": "Code 128",
    "CODE39":  "Code 39",
    "CODE93":  "Code 93",
    "EAN13":   "EAN-13",
    "EAN8":    "EAN-8",
    "EAN5":    "EAN-5",
    "EAN2":    "EAN-2",
    "UPCA":    "UPC-A",
    "UPCE":    "UPC-E",
    "I25":     "ITF-25",
    "PDF417":  "PDF417",
    "CODABAR": "Codabar",
}

_SHARP_KERNEL = np.array([[-1, -1, -1],
                           [-1,  9, -1],
                           [-1, -1, -1]], dtype=np.float32)

# Same serial cannot be re-registered within this window (prevents re-trigger spam)
_SCAN_COOLDOWN_S = 2.5


# =============================================================================
# CAMERA CANVAS
# =============================================================================

class _CameraCanvas(tk.Canvas):
    """
    Live camera feed canvas with animated scan-region overlay.

    Draws corner L-brackets and a bouncing scan line on top of the camera
    image using tkinter canvas primitives — no image compositing required.
    A brief stipple-green flash fires on each successful scan.
    """

    _BRACKET_LEN = 28   # px — arm length of each corner bracket
    _BRACKET_W   = 3    # px — bracket line width
    _SCAN_W      = 2    # px — scan-line width
    _SCAN_STEP   = 0.016  # fraction of height per frame

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            bg=COLORS["bg_base"],
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._photo    = None
        self._img_item = None
        self._scan_pos = 0.15     # 0..1 vertical position of scan line
        self._scan_dir = 1        # +1 descending, -1 ascending
        self._flash    = False
        self._rect     = None     # (x1, y1, x2, y2) of last rendered image

        self._draw_placeholder()
        self.bind("<Configure>", lambda _e: self._redraw_overlay())

    # ── Public API ────────────────────────────────────────────────────────────

    def update_image(self, pil_image: "Image.Image"):
        """Render a new camera frame. Must be called from the main thread."""
        cw = self.winfo_width()
        ch = self.winfo_height()
        if cw < 10 or ch < 10:
            return

        iw, ih = pil_image.size
        scale  = min(cw / iw, ch / ih)
        nw, nh = int(iw * scale), int(ih * scale)
        x0     = (cw - nw) // 2
        y0     = (ch - nh) // 2

        try:
            resample = Image.Resampling.BILINEAR
        except AttributeError:
            resample = Image.BILINEAR

        photo      = ImageTk.PhotoImage(image=pil_image.resize((nw, nh), resample))
        self._photo = photo          # keep reference — GC will kill it otherwise
        self._rect  = (x0, y0, x0 + nw, y0 + nh)

        if self._img_item is None:
            self.delete("placeholder")
            self._img_item = self.create_image(x0, y0, anchor="nw", image=photo)
        else:
            self.coords(self._img_item, x0, y0)
            self.itemconfig(self._img_item, image=photo)

        self._advance_scan_line()
        self._redraw_overlay()

    def trigger_flash(self):
        """Brief green flash overlay on successful scan."""
        self._flash = True
        self._redraw_overlay()
        self.after(200, self._clear_flash)

    # ── Internals ─────────────────────────────────────────────────────────────

    def _clear_flash(self):
        self._flash = False
        self._redraw_overlay()

    def _advance_scan_line(self):
        self._scan_pos += self._SCAN_STEP * self._scan_dir
        if self._scan_pos >= 0.88:
            self._scan_dir = -1
        elif self._scan_pos <= 0.12:
            self._scan_dir = 1

    def _redraw_overlay(self):
        self.delete("overlay")
        if not self._rect:
            return
        x1, y1, x2, y2 = self._rect
        L   = self._BRACKET_LEN
        T   = self._BRACKET_W
        col = COLORS["nav_accent"]

        # Success flash — stipple rectangle gives a translucent tint
        if self._flash:
            self.create_rectangle(
                x1, y1, x2, y2,
                fill="#00dd55", outline="", stipple="gray25",
                tags="overlay",
            )

        # Four corner L-brackets
        for cx, cy, dx, dy in [
            (x1, y1, +1, +1),
            (x2, y1, -1, +1),
            (x1, y2, +1, -1),
            (x2, y2, -1, -1),
        ]:
            self.create_line(cx, cy, cx + dx * L, cy,
                             fill=col, width=T, tags="overlay")
            self.create_line(cx, cy, cx, cy + dy * L,
                             fill=col, width=T, tags="overlay")

        # Animated scan line
        sy = y1 + int((y2 - y1) * self._scan_pos)
        self.create_line(
            x1 + 14, sy, x2 - 14, sy,
            fill=col, width=self._SCAN_W,
            tags="overlay",
        )

    def _draw_placeholder(self):
        self.delete("placeholder")
        self.create_text(
            20, 20,
            anchor="nw",
            text="Εκκίνηση κάμερας...",
            fill=COLORS["text_muted"],
            font=("Roboto", 13),
            tags="placeholder",
        )


# =============================================================================
# SCANNER MODAL
# =============================================================================

class QRScannerModal(ctk.CTkToplevel):
    """
    Full-featured QR / barcode scanner with live camera preview.

    Context modes
    ─────────────
    "warehouse"  — scanned serials are added/updated in stock
    "customer"   — scanned serials are assigned to a customer

    Callback
    ────────
    on_complete_callback(items: list[dict])
        Called when the user saves. Each item has at minimum {"serial": "..."}.
        Extra keys from the barcode payload (manufacturer, color, etc.) are
        passed through unchanged.
    """

    def __init__(
        self,
        parent,
        context: str = "warehouse",
        customer_id: Optional[int] = None,
        db_path: str = "warehouse.db",
        on_complete_callback: Optional[Callable] = None,
    ):
        super().__init__(parent)

        self.context              = context
        self.customer_id          = customer_id
        self.db_path              = db_path
        self.on_complete_callback = on_complete_callback

        self.scanned_items: Dict[str, Dict] = {}
        self._last_scan: Dict[str, float]   = {}
        self.is_scanning = False
        self.camera      = None
        self._cam_thread = None
        self._cam_index  = 0
        self._paused     = False

        self.title("Barcode Scanner")
        self.geometry("1040x700")
        self.minsize(820, 580)
        self.configure(fg_color=COLORS["bg_base"])
        self.transient(parent)
        self.grab_set()
        self.resizable(True, True)

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(200, self._start_camera)

    # ══════════════════════════════════════════════════════ UI construction

    def _build_ui(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._build_header()
        self._build_body()
        self._build_footer()
        self._refresh_list()   # called after _save_btn exists

    # ── Header ────────────────────────────────────────────────────────────────

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=COLORS["bg_surface"],
                           height=62, corner_radius=0)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)

        # Brand accent strip at very top
        ctk.CTkFrame(hdr, height=3, fg_color=COLORS["brand_red"],
                     corner_radius=0).pack(fill="x", side="top")

        inner = ctk.CTkFrame(hdr, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=SPACING["lg"])

        # Title
        ctk.CTkLabel(
            inner,
            text="Barcode Scanner",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"],
        ).pack(side="left", pady=0)

        # Context badge
        ctx_text  = "  ΑΠΟΘΗΚΗ  " if self.context == "warehouse" else "  ΠΕΛΑΤΗΣ  "
        ctx_color = COLORS["brand_blue"] if self.context == "warehouse" else COLORS["success"]
        ctk.CTkLabel(
            inner,
            text=ctx_text,
            fg_color=ctx_color,
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["xs"], "bold"),
            corner_radius=6,
        ).pack(side="left", padx=SPACING["lg"])

        # Right controls (right-to-left packing)
        ctk.CTkButton(
            inner, text="✕  Κλείσιμο",
            width=108, height=32,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["danger"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._on_close,
        ).pack(side="right")

        self._cam_btn = ctk.CTkButton(
            inner, text="⇄  Κάμερα 0",
            width=118, height=32,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["brand_blue"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._next_camera,
        )
        self._cam_btn.pack(side="right", padx=(0, SPACING["sm"]))

        self._pause_btn = ctk.CTkButton(
            inner, text="⏸  Παύση",
            width=100, height=32,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["warning"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._toggle_pause,
        )
        self._pause_btn.pack(side="right", padx=(0, SPACING["sm"]))

    # ── Body ──────────────────────────────────────────────────────────────────

    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew",
                  padx=SPACING["lg"], pady=(SPACING["md"], 0))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=3)   # camera — wider
        body.grid_columnconfigure(1, weight=0)   # divider
        body.grid_columnconfigure(2, weight=2)   # list panel

        self._build_camera_panel(body)

        ctk.CTkFrame(body, width=1, fg_color=COLORS["border"]).grid(
            row=0, column=1, sticky="ns", padx=SPACING["md"])

        self._build_list_panel(body)

    def _build_camera_panel(self, parent):
        left = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"], corner_radius=10)
        left.grid(row=0, column=0, sticky="nsew")
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Camera canvas fills the panel
        self._cam_canvas = _CameraCanvas(left)
        self._cam_canvas.grid(row=0, column=0, sticky="nsew",
                              padx=SPACING["sm"], pady=SPACING["sm"])

        # Status bar pinned at bottom of camera panel
        sbar = ctk.CTkFrame(left, fg_color=COLORS["bg_elevated"],
                            height=34, corner_radius=0)
        sbar.grid(row=1, column=0, sticky="ew")
        sbar.grid_propagate(False)
        sbar.grid_columnconfigure(0, weight=1)

        self._status_lbl = ctk.CTkLabel(
            sbar,
            text="Σκανάρετε QR ή barcode...",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self._status_lbl.grid(row=0, column=0, sticky="w", padx=SPACING["md"])

    def _build_list_panel(self, parent):
        right = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"], corner_radius=10)
        right.grid(row=0, column=2, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        # ── List header
        lhdr = ctk.CTkFrame(right, fg_color=COLORS["bg_elevated"],
                            height=44, corner_radius=0)
        lhdr.grid(row=0, column=0, sticky="ew")
        lhdr.grid_propagate(False)

        self._list_count_lbl = ctk.CTkLabel(
            lhdr,
            text="Σκαναρισμένα: 0",
            font=("Roboto", FONT_SIZES["base"], "bold"),
            text_color=COLORS["text_primary"],
        )
        self._list_count_lbl.pack(side="left", padx=SPACING["md"])

        ctk.CTkButton(
            lhdr, text="✕ Καθαρισμός",
            width=96, height=28,
            fg_color="transparent",
            hover_color=COLORS["danger"],
            border_color=COLORS["danger"],
            border_width=1,
            text_color=COLORS["danger"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._clear_all,
        ).pack(side="right", padx=SPACING["md"])

        # ── Scrollable item list
        self._list_scroll = ctk.CTkScrollableFrame(
            right, fg_color="transparent", corner_radius=0,
        )
        self._list_scroll.grid(row=1, column=0, sticky="nsew",
                               padx=SPACING["sm"], pady=SPACING["sm"])
        self._list_scroll.grid_columnconfigure(0, weight=1)

        # ── Separator
        ctk.CTkFrame(right, height=1, fg_color=COLORS["border"]).grid(
            row=2, column=0, sticky="ew")

        # ── Manual entry
        manual = ctk.CTkFrame(right, fg_color="transparent")
        manual.grid(row=3, column=0, sticky="ew",
                    padx=SPACING["md"], pady=SPACING["sm"])
        manual.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            manual,
            text="Χειροκίνητη εισαγωγή:",
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, SPACING["xs"]))

        self._manual_entry = ctk.CTkEntry(
            manual,
            placeholder_text="Σειριακός αριθμός...",
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            height=34,
            font=("Roboto", FONT_SIZES["base"]),
        )
        self._manual_entry.grid(row=1, column=0, sticky="ew",
                                padx=(0, SPACING["sm"]))
        self._manual_entry.bind("<Return>", lambda _e: self._add_manual())

        ctk.CTkButton(
            manual,
            text="+ Εισαγωγή",
            width=90, height=34,
            fg_color=COLORS["brand_blue"],
            hover_color=COLORS["brand_blue_light"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["sm"]),
            corner_radius=6,
            command=self._add_manual,
        ).grid(row=1, column=1)

    # ── Footer ────────────────────────────────────────────────────────────────

    def _build_footer(self):
        footer = ctk.CTkFrame(self, fg_color=COLORS["bg_surface"],
                              height=60, corner_radius=0)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_propagate(False)

        inner = ctk.CTkFrame(footer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=SPACING["lg"])

        ctk.CTkButton(
            inner, text="Ακύρωση",
            width=110, height=40,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_overlay"],
            text_color=COLORS["text_secondary"],
            font=("Roboto", FONT_SIZES["base"]),
            corner_radius=8,
            command=self._on_close,
        ).pack(side="left", pady=10)

        self._save_btn = ctk.CTkButton(
            inner,
            text="✓  Αποθήκευση  (0)",
            width=210, height=40,
            fg_color=COLORS["success"],
            hover_color=COLORS["success_hover"],
            text_color=COLORS["text_primary"],
            font=("Roboto", FONT_SIZES["base"], "bold"),
            corner_radius=8,
            command=self._save_all,
        )
        self._save_btn.pack(side="right", pady=10)

    # ══════════════════════════════════════════════════════ Camera

    def _start_camera(self):
        if not QR_AVAILABLE:
            self._cam_canvas.delete("all")
            self._cam_canvas.create_text(
                20, 20, anchor="nw",
                text="cv2 / pyzbar δεν βρέθηκαν.\n"
                     "pip install opencv-python pyzbar",
                fill=COLORS["danger"], font=("Roboto", 12),
            )
            return

        self._stop_camera()
        try:
            cam = cv2.VideoCapture(self._cam_index, cv2.CAP_DSHOW)
            if not cam.isOpened():
                cam = cv2.VideoCapture(self._cam_index)
            if not cam.isOpened():
                raise RuntimeError(f"Δεν ανοίγει η κάμερα {self._cam_index}")
            cam.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
            cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            cam.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            self.camera       = cam
            self.is_scanning  = True
            self._cam_thread  = threading.Thread(target=self._cam_loop, daemon=True)
            self._cam_thread.start()
        except Exception as exc:
            self._cam_canvas.delete("all")
            self._cam_canvas.create_text(
                20, 20, anchor="nw",
                text=f"Σφάλμα κάμερας:\n{exc}",
                fill=COLORS["danger"], font=("Roboto", 12),
            )

    def _stop_camera(self):
        self.is_scanning = False
        if self.camera:
            self.camera.release()
            self.camera = None
        if self._cam_thread:
            self._cam_thread.join(timeout=1.5)
            self._cam_thread = None

    def _next_camera(self):
        self._cam_index = (self._cam_index + 1) % 4
        self._cam_btn.configure(text=f"⇄  Κάμερα {self._cam_index}")
        self.after(50, self._start_camera)

    def _toggle_pause(self):
        self._paused = not self._paused
        if self._paused:
            self._pause_btn.configure(text="▶  Συνέχεια",
                                      hover_color=COLORS["success"])
            self._set_status("⏸  Παύση σάρωσης — πατήστε Συνέχεια", COLORS["warning"])
        else:
            self._pause_btn.configure(text="⏸  Παύση",
                                      hover_color=COLORS["warning"])
            self._set_status("Σκανάρετε QR ή barcode...", COLORS["text_secondary"])

    def _cam_loop(self):
        """Background camera thread — reads frames, decodes barcodes, pushes to UI."""
        if not (QR_AVAILABLE and PIL_AVAILABLE):
            return

        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        while self.is_scanning and self.camera:
            ok, frame = self.camera.read()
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
                    fmt = _FORMAT_LABELS.get(code.type, code.type)
                    self._handle_code(raw, fmt)

            rgb     = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            # Push frame update to main thread
            if self.is_scanning and self.winfo_exists():
                self.after(0, self._cam_canvas.update_image, pil_img)

            time.sleep(0.033)   # ~30 FPS

    # ══════════════════════════════════════════════════════ Barcode handling

    def _handle_code(self, raw: str, fmt: str):
        """Called from camera thread on each detected code."""
        parsed = self._parse(raw)
        if not parsed:
            return
        serial = parsed.get("serial", "").strip()
        if not serial:
            return

        if serial in self.scanned_items:
            return                  # already collected — ignore repeats

        now  = time.time()
        last = self._last_scan.get(serial, 0)
        if now - last < _SCAN_COOLDOWN_S:
            return
        self._last_scan[serial] = now

        parsed["_format"]     = fmt
        parsed["_scanned_at"] = datetime.now().strftime("%H:%M:%S")

        is_new = serial not in self.scanned_items
        self.scanned_items[serial] = parsed

        msg   = f"✓  Νέο: {serial}"       if is_new else f"↻  Ενημέρωση: {serial}"
        color = COLORS["success"]          if is_new else COLORS["warning"]

        self.after(0, self._set_status, msg, color)
        self.after(0, self._cam_canvas.trigger_flash)
        self.after(0, self._refresh_list)
        self.after(2600, lambda: (
            self._set_status("Σκανάρετε QR ή barcode...", COLORS["text_secondary"])
            if self.winfo_exists() and not self._paused else None
        ))

    def _parse(self, raw: str) -> Optional[Dict]:
        """Parse any barcode / QR payload into a dict with at least {'serial': ...}."""
        raw = raw.strip()
        if not raw:
            return None

        # 1. JSON payload
        if raw.startswith("{"):
            try:
                d = json.loads(raw)
                if isinstance(d, dict) and any(k in d for k in ("serial", "sn", "serial_number")):
                    d.setdefault("serial", d.get("sn") or d.get("serial_number", ""))
                    return d
            except Exception:
                pass

        # 2. URL query string  serial=X&manufacturer=Y
        if "=" in raw and "&" in raw:
            try:
                flat = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
                sn   = flat.get("serial") or flat.get("sn") or flat.get("serial_number")
                if sn:
                    flat["serial"] = sn
                    return flat
            except Exception:
                pass

        # 3. Pipe-separated  SERIAL|MANUFACTURER|MODEL|DATE
        if "|" in raw:
            parts  = [p.strip() for p in raw.split("|")]
            result: Dict = {"serial": parts[0]}
            for i, key in enumerate(["manufacturer", "model", "production_date", "color", "notes"], 1):
                if i < len(parts) and parts[i]:
                    result[key] = parts[i]
            return result

        # 4. Colon key:value lines  (e.g. "SN:ABC123\nMFR:Bosch")
        if ":" in raw:
            key_map = {
                "sn": "serial", "serial": "serial", "s/n": "serial",
                "serial_number": "serial", "serialnumber": "serial",
                "manufacturer": "manufacturer", "mfr": "manufacturer",
                "brand": "manufacturer", "model": "model",
                "color": "color", "colour": "color",
                "date": "production_date", "production_date": "production_date",
                "notes": "notes",
            }
            lines = raw.replace("\r", "").split("\n")
            d: Dict = {}
            for line in lines:
                if ":" in line:
                    k, _, v = line.partition(":")
                    mapped  = key_map.get(k.strip().lower())
                    if mapped:
                        d[mapped] = v.strip()
            if "serial" in d:
                return d
            if len(lines) == 1:
                _, _, v = raw.partition(":")
                return {"serial": v.strip()}

        # 5. Plain text → entire string is the serial number
        return {"serial": raw}

    # ══════════════════════════════════════════════════════ List rendering

    def _set_status(self, msg: str, color: str):
        if self.winfo_exists() and hasattr(self, "_status_lbl"):
            self._status_lbl.configure(text=msg, text_color=color)

    def _refresh_list(self):
        for w in self._list_scroll.winfo_children():
            w.destroy()

        count = len(self.scanned_items)
        self._list_count_lbl.configure(text=f"Σκαναρισμένα: {count}")
        self._save_btn.configure(text=f"✓  Αποθήκευση  ({count})")

        if count == 0:
            ctk.CTkLabel(
                self._list_scroll,
                text="Σκανάρετε ένα barcode\nή εισάγετε χειροκίνητα.",
                font=("Roboto", FONT_SIZES["sm"]),
                text_color=COLORS["text_muted"],
                justify="center",
            ).pack(pady=SPACING["xl"])
            return

        for serial, data in self.scanned_items.items():
            self._render_item_card(serial, data)

    def _render_item_card(self, serial: str, data: Dict):
        fmt = data.get("_format", "")
        ts  = data.get("_scanned_at", "")
        mfr = data.get("manufacturer", "")

        card = ctk.CTkFrame(
            self._list_scroll,
            fg_color=COLORS["bg_elevated"],
            corner_radius=8,
        )
        card.pack(fill="x", pady=(0, SPACING["xs"]), padx=2)
        card.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=SPACING["md"], pady=SPACING["sm"])

        # Top row: serial number + remove button
        top = ctk.CTkFrame(inner, fg_color="transparent")
        top.pack(fill="x")
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top,
            text=serial,
            font=("Roboto", FONT_SIZES["base"], "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            top, text="✕",
            width=26, height=26,
            fg_color="transparent",
            hover_color=COLORS["danger"],
            text_color=COLORS["text_muted"],
            font=("Roboto", FONT_SIZES["base"], "bold"),
            corner_radius=4,
            command=lambda s=serial: self._remove(s),
        ).pack(side="right")

        # Bottom row: format badge + details
        btm = ctk.CTkFrame(inner, fg_color="transparent")
        btm.pack(fill="x", pady=(SPACING["xs"], 0))

        if fmt:
            ctk.CTkLabel(
                btm,
                text=f"  {fmt}  ",
                fg_color=COLORS["brand_blue"],
                text_color=COLORS["text_primary"],
                font=("Roboto", FONT_SIZES["xs"], "bold"),
                corner_radius=4,
            ).pack(side="left")

        details = " · ".join(filter(None, [mfr, ts]))
        if details:
            ctk.CTkLabel(
                btm,
                text=details,
                font=("Roboto", FONT_SIZES["xs"]),
                text_color=COLORS["text_muted"],
                anchor="w",
            ).pack(side="left", padx=(SPACING["sm"], 0))

    # ══════════════════════════════════════════════════════ List actions

    def _remove(self, serial: str):
        self.scanned_items.pop(serial, None)
        self._refresh_list()

    def _clear_all(self):
        if not self.scanned_items:
            return
        if messagebox.askyesno(
            "Καθαρισμός",
            "Καθαρισμός όλων των σκαναρισμένων;",
            parent=self,
        ):
            self.scanned_items.clear()
            self._refresh_list()

    # ══════════════════════════════════════════════════════ Manual entry

    def _add_manual(self):
        text = self._manual_entry.get().strip()
        if not text:
            return
        parsed = self._parse(text)
        if not parsed or not parsed.get("serial"):
            messagebox.showerror("Σφάλμα", "Μη έγκυρος σειριακός αριθμός.", parent=self)
            return
        serial                    = parsed["serial"]
        parsed["_format"]         = "Manual"
        parsed["_scanned_at"]     = datetime.now().strftime("%H:%M:%S")
        self.scanned_items[serial] = parsed
        self._manual_entry.delete(0, "end")
        self._refresh_list()
        self._set_status(f"✓  Χειροκίνητα: {serial}", COLORS["success"])

    # ══════════════════════════════════════════════════════ Save / close

    def _save_all(self):
        if not self.scanned_items:
            messagebox.showwarning(
                "Χωρίς αντικείμενα",
                "Σκανάρετε ή εισάγετε σειριακούς πρώτα.",
                parent=self,
            )
            return
        items = list(self.scanned_items.values())
        self._on_close()
        if self.on_complete_callback:
            self.on_complete_callback(items)

    def _on_close(self):
        self._stop_camera()
        try:
            self.grab_release()
            self.destroy()
        except Exception:
            pass


# =============================================================================
# PUBLIC HELPER
# =============================================================================

def open_qr_scanner(
    parent,
    context: str = "warehouse",
    customer_id: Optional[int] = None,
    db_path: str = "warehouse.db",
    on_complete_callback: Optional[Callable] = None,
) -> QRScannerModal:
    """Open the QR/Barcode scanner modal and return it."""
    return QRScannerModal(
        parent=parent,
        context=context,
        customer_id=customer_id,
        db_path=db_path,
        on_complete_callback=on_complete_callback,
    )
