# ui/desktop/login_widget.py
"""
Desktop Login Widget — Centered card design
"""

import customtkinter as ctk
from PIL import Image
from pathlib import Path
from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from ui.desktop.icons import ICONS


class LoginWidget(ctk.CTkFrame):
    """Centered login card with modern styling"""

    def __init__(self, parent, auth_manager, on_login_success):
        super().__init__(parent, fg_color=COLORS["bg_base"])

        self.auth_manager = auth_manager
        self.on_login_success = on_login_success
        self.show_password = False

        # Center frame
        center = ctk.CTkFrame(self, fg_color="transparent")
        center.place(relx=0.5, rely=0.5, anchor="center")

        # Logo
        logo_path = Path(__file__).parent.parent.parent / "assets" / "logo.png"
        if logo_path.exists():
            try:
                logo_img = Image.open(logo_path)
                logo = ctk.CTkImage(logo_img, logo_img, size=(150, 150))
                ctk.CTkLabel(center, image=logo, text="").pack(pady=(0, SPACING["lg"]))
            except:
                pass

        # Title
        ctk.CTkLabel(
            center,
            text="Warehouse Manager",
            font=("Roboto", FONT_SIZES["3xl"], "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=(0, SPACING["sm"]))

        # Subtitle
        ctk.CTkLabel(
            center,
            text="Management System",
            font=("Roboto", FONT_SIZES["base"]),
            text_color=COLORS["text_secondary"]
        ).pack(pady=(0, SPACING["2xl"]))

        # Card
        card = ctk.CTkFrame(
            center,
            fg_color=COLORS["bg_surface"],
            corner_radius=16,
            border_width=1,
            border_color=COLORS["border"]
        )
        card.pack(padx=SPACING["2xl"], pady=SPACING["lg"], ipadx=SPACING["2xl"], ipady=SPACING["xl"])

        # Username
        ctk.CTkLabel(
            card,
            text="Username",
            text_color=COLORS["text_secondary"],
            font=("Roboto", FONT_SIZES["sm"])
        ).pack(fill="x", padx=SPACING["lg"], pady=(SPACING["lg"], SPACING["sm"]))

        self.username_entry = ctk.CTkEntry(
            card,
            placeholder_text="Εισάγετε username",
            height=45,
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"]
        )
        self.username_entry.pack(fill="x", padx=SPACING["lg"], pady=(0, SPACING["lg"]))
        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus())

        # Password
        ctk.CTkLabel(
            card,
            text="Κωδικός",
            text_color=COLORS["text_secondary"],
            font=("Roboto", FONT_SIZES["sm"])
        ).pack(fill="x", padx=SPACING["lg"], pady=(0, SPACING["sm"]))

        pwd_frame = ctk.CTkFrame(card, fg_color="transparent")
        pwd_frame.pack(fill="x", padx=SPACING["lg"], pady=(0, SPACING["lg"]))

        self.password_entry = ctk.CTkEntry(
            pwd_frame,
            placeholder_text="Εισάγετε κωδικό",
            height=45,
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            show="●"
        )
        self.password_entry.pack(side="left", fill="both", expand=True)
        self.password_entry.bind("<Return>", lambda e: self.attempt_login())

        self.toggle_btn = ctk.CTkButton(
            pwd_frame,
            text=ICONS["eye_off"],
            font=("Segoe UI Symbol", 16),
            width=45,
            height=45,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["border"],
            text_color=COLORS["text_secondary"],
            command=self._toggle_password
        )
        self.toggle_btn.pack(side="right", padx=(SPACING["sm"], 0))

        # Error message
        self.error_label = ctk.CTkLabel(
            card,
            text="",
            text_color=COLORS["danger"],
            font=("Roboto", FONT_SIZES["sm"]),
            wraplength=280
        )
        self.error_label.pack(fill="x", padx=SPACING["lg"], pady=(0, SPACING["md"]))

        # Login button
        self.login_btn = ctk.CTkButton(
            card,
            text="Σύνδεση",
            height=50,
            font=("Roboto", FONT_SIZES["lg"], "bold"),
            fg_color=COLORS["brand_blue_light"],
            hover_color=COLORS["brand_blue"],
            command=self.attempt_login
        )
        self.login_btn.pack(fill="x", padx=SPACING["lg"], pady=(0, SPACING["lg"]))

        # Version
        ctk.CTkLabel(
            center,
            text="v1.0.0",
            text_color=COLORS["text_muted"],
            font=("Roboto", FONT_SIZES["xs"])
        ).pack(pady=(SPACING["lg"], 0))

        self.username_entry.focus()

    def _toggle_password(self):
        self.show_password = not self.show_password
        if self.show_password:
            self.password_entry.configure(show="")
            self.toggle_btn.configure(text=ICONS["eye"])
        else:
            self.password_entry.configure(show="●")
            self.toggle_btn.configure(text=ICONS["eye_off"])

    def attempt_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username:
            self.error_label.configure(text="Εισάγετε username")
            self.username_entry.focus()
            return

        if not password:
            self.error_label.configure(text="Εισάγετε κωδικό")
            self.password_entry.focus()
            return

        self.login_btn.configure(state="disabled", text="Σύνδεση...")
        self.update()

        success, message = self.auth_manager.login(username, password)

        if success:
            self.username_entry.delete(0, "end")
            self.password_entry.delete(0, "end")
            self.on_login_success()
        else:
            self.error_label.configure(text=message)
            self.password_entry.delete(0, "end")
            self.password_entry.focus()

        self.login_btn.configure(state="normal", text="Σύνδεση")
