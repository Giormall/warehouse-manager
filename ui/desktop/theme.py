# ui/desktop/theme.py
"""
Warehouse Manager — Unified Theme System
Single source of truth for colors, fonts, spacing
"""

# ============================================================================
# COLORS
# ============================================================================

COLORS = {
    # Background layers
    "bg_base": "#0d1117",
    "bg_surface": "#111827",
    "bg_elevated": "#1a2535",
    "bg_overlay": "#1f2d40",

    # Brand accents
    "brand_blue": "#1a5a96",        # active nav fill  (was #133e6e — too dark)
    "brand_blue_light": "#2589d0",  # buttons/badges   (was #1d6fa8)
    "brand_red": "#d81f15",
    "nav_accent": "#2589d0",        # left-edge strip on active nav item

    # Semantic
    "success": "#16a34a",
    "success_hover": "#15803d",
    "danger": "#d81f15",
    "danger_hover": "#b91c1c",
    "warning": "#d97706",

    # Text
    "text_primary": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_muted": "#475569",

    # UI
    "border": "#1e3a52",
}

# ============================================================================
# TYPOGRAPHY
# ============================================================================

FONT_FAMILY = "Roboto"

FONT_SIZES = {
    "xs": 10,      # timestamps
    "sm": 12,      # labels
    "base": 13,    # body text
    "lg": 14,      # form inputs
    "xl": 16,      # section headers
    "2xl": 18,     # tab titles
    "3xl": 24,     # login title
    "4xl": 28,     # large login title
}

# ============================================================================
# SPACING
# ============================================================================

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "2xl": 32,
}

# ============================================================================
# COMPONENT DEFAULTS
# ============================================================================

BORDER_RADIUS = 8
BORDER_WIDTH = 1

# Sidebar
SIDEBAR_WIDTH = 220
NAV_BUTTON_HEIGHT = 48
LOGO_SIZE = 120

# Detail panels
DETAIL_PANEL_WIDTH = 300
SERIALS_PANEL_WIDTH = 280
SLIDE_PANEL_WIDTH_NARROW = 400
SLIDE_PANEL_WIDTH_WIDE = 500

# ============================================================================
# HELPER FUNCTION
# ============================================================================

def get_color(name: str) -> str:
    """Get color by token name. Raises KeyError if not found."""
    return COLORS[name]
