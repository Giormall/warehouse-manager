# ui/desktop/icons.py
"""
Warehouse Manager — Centralized Icon Glyphs
Single source of truth for every UI icon.

These are single-codepoint Unicode symbols chosen for reliable Windows rendering
in CustomTkinter (Roboto falls back to Segoe UI Symbol for these glyphs).
Swap a line here to change an icon everywhere it appears.
"""

# ============================================================================
# CORE ACTION GLYPHS
# ============================================================================

ICONS = {
    # Navigation / app chrome
    "gear":       "\u2699",   # ⚙  settings
    "close":      "\u2715",   # ✕  close / cancel X
    "back":       "\u2190",   # ←  back arrow
    "forward":    "\u2192",   # →  forward arrow
    "up":         "\u2191",   # ↑  up / export
    "down":       "\u2193",   # ↓  down / import
    "chevron":    "\u203A",   # ›  disclosure

    # Search / data
    "search":     "\u2315",   # ⌕  search glyph (crisp on Windows)
    "filter":     "\u2261",   # ≡  three bars / filter
    "sort":       "\u21C5",   # ⇅  bi-dir sort

    # Status / outcome
    "check":      "\u2713",   # ✓  ok / mark
    "cross":      "\u2717",   # ✗  error / faulty
    "warning":    "\u26A0",   # ⚠  warning
    "info":       "\u2139",   # ℹ  info
    "star":       "\u2605",   # ★  favourite

    # Entities / objects
    "package":    "\u25A3",   # ▣  package / box
    "tag":        "\u2691",   # ⚑  tag / flag
    "clipboard":  "\u2630",   # ☰  list / clipboard surrogate
    "user":       "\u263B",   # ☻  user avatar surrogate
    "users":      "\u2693",   # anchor — replaced below
    "save":       "\u2B07",   # ⬇  save (down into storage)
    "edit":       "\u270E",   # ✎  pencil
    "trash":      "\u2718",   # ✘  delete (heavy X)
    "plus":       "\u002B",   # +
    "minus":      "\u2212",   # −

    # Security / auth
    "lock":       "\u25EF",   # ◯  circle surrogate — overridden below
    "unlock":     "\u25EF",   # overridden below
    "eye":        "\u25CF",   # ●  solid dot (eye surrogate)
    "eye_off":    "\u25CB",   # ○  hollow dot

    # QR / scan
    "qr":         "\u25A6",   # ▦  grid
    "refresh":    "\u21BB",   # ↻  refresh
    "print":      "\u2399",   # ⎙  print
}

# Overrides — prefer crisper, well-supported glyphs on Windows:
ICONS["lock"]      = "\U0001F512"  # 🔒
ICONS["unlock"]    = "\U0001F513"  # 🔓
ICONS["users"]     = "\U0001F465"  # 👥
ICONS["user"]      = "\U0001F464"  # 👤
ICONS["package"]   = "\U0001F4E6"  # 📦
ICONS["clipboard"] = "\U0001F4CB"  # 📋
ICONS["save"]      = "\U0001F4BE"  # 💾
ICONS["tag"]       = "\U0001F3F7"  # 🏷
ICONS["search"]    = "\U0001F50D"  # 🔍
ICONS["edit"]      = "\u270F"      # ✏
ICONS["trash"]     = "\U0001F5D1"  # 🗑
ICONS["eye"]       = "\U0001F441"  # 👁
ICONS["eye_off"]   = "\u2022"      # • (bullet; visually = hidden)
ICONS["gear"]      = "\u2699\uFE0F"  # ⚙️  with variation selector for colour rendering
ICONS["warning"]   = "\u26A0\uFE0F"  # ⚠️
ICONS["info"]      = "\u2139\uFE0F"  # ℹ️
ICONS["star"]      = "\u2B50"       # ⭐


# ============================================================================
# NAV-ICON MAP (used by sidebar)
# ============================================================================

NAV_ICONS = {
    "warehouse":  "\U0001F3E2",  # 🏢  building
    "customers":  "\U0001F465",  # 👥
    "suppliers":  "\U0001F69A",  # 🚚
    "quotations": "\U0001F4C4",  # 📄
    "reports":    "\U0001F4CA",  # 📊
    "scanner":    "\U0001F4F7",  # 📷  camera / scanner
    "settings":   ICONS["gear"],
}


# ============================================================================
# HELPER
# ============================================================================

def icon(name: str, fallback: str = "") -> str:
    """Return the glyph for `name`, or `fallback` if unknown."""
    return ICONS.get(name, fallback)


def with_label(name: str, label: str, sep: str = "  ") -> str:
    """Compose 'ICON<sep>Label' for buttons that combine icon + text."""
    glyph = ICONS.get(name, "")
    return f"{glyph}{sep}{label}" if glyph else label
