# ui/desktop/main_window.py
"""
Main Window — App shell with sidebar navigation
"""

import customtkinter as ctk
from tkinter import messagebox
from pathlib import Path
from ui.desktop.theme import COLORS, SPACING, FONT_SIZES, SIDEBAR_WIDTH, NAV_BUTTON_HEIGHT, LOGO_SIZE
from ui.desktop.icons import ICONS, NAV_ICONS
from ui.desktop.login_widget import LoginWidget


class MainWindow(ctk.CTk):
    """Main application window with authentication and tab system"""

    def __init__(self, db_path: str = "warehouse.db"):
        super().__init__()

        self.db_path = db_path
        self.current_tab = None
        self.tabs = {}

        # Import auth manager
        from ui.desktop.auth_manager import get_auth_manager
        self.auth_manager = get_auth_manager(db_path)

        # Configure window
        self.title("Warehouse Manager")
        self.geometry("1400x900")
        self.minsize(1200, 700)

        # Set appearance
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Try to set icon
        try:
            icon_path = Path("assets/icon.ico")
            if icon_path.exists():
                self.iconbitmap(str(icon_path))
        except:
            pass

        # Check auth
        if self.auth_manager.auto_login():
            self._show_main_app()
        else:
            self._show_login_screen()

        self.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _show_login_screen(self):
        """Show login screen"""
        for w in self.winfo_children():
            w.destroy()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        container = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        container.grid(row=0, column=0, sticky="nsew")

        login = LoginWidget(container, self.auth_manager, self._on_login_success)
        login.pack(fill="both", expand=True)

    def _on_login_success(self):
        """Called when login succeeds"""
        self._show_main_app()

    def _show_main_app(self):
        """Show main application after login"""
        for w in self.winfo_children():
            w.destroy()

        self.tabs = {}
        self.current_tab = None

        # Configure grid
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)

        # Sidebar
        self._create_sidebar()

        # Main content area
        self.content_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        self.content_frame.grid_rowconfigure(0, weight=1)
        self.content_frame.grid_columnconfigure(0, weight=1)

        # Load initial tab
        self._load_initial_tab()

    def _create_sidebar(self):
        """Create left sidebar with navigation"""
        sidebar = ctk.CTkFrame(self, width=SIDEBAR_WIDTH, fg_color=COLORS["bg_surface"], corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        self.sidebar = sidebar

        # Top brand-red accent strip
        ctk.CTkFrame(sidebar, height=4, fg_color=COLORS["brand_red"], corner_radius=0).pack(fill="x")

        # Logo section
        logo_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        logo_frame.pack(pady=SPACING["lg"])

        logo_path = Path("assets/logo.png")
        if logo_path.exists():
            try:
                from PIL import Image
                img = Image.open(logo_path)
                img = img.resize((LOGO_SIZE, LOGO_SIZE), Image.Resampling.LANCZOS)
                logo = ctk.CTkImage(img, img, size=(LOGO_SIZE, LOGO_SIZE))
                ctk.CTkLabel(logo_frame, image=logo, text="").pack()
                self._logo_photo = logo
            except:
                pass

        # Company name
        ctk.CTkLabel(
            sidebar,
            text="WAREHOUSE MANAGER",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"]
        ).pack(pady=SPACING["lg"])

        # Nav buttons (icon + label)
        nav_items = [
            (NAV_ICONS["warehouse"],  "Αποθήκη",     "warehouse",  "warehouse.view"),
            (NAV_ICONS["customers"],  "Πελάτες",     "customers",  "customers.view"),
            (NAV_ICONS["suppliers"],  "Προμηθευτές", "suppliers",  "suppliers.view"),
            (NAV_ICONS["quotations"], "Προσφορές",   "quotations", "quotations.view"),
            (NAV_ICONS["reports"],    "Αναφορές",    "reports",    "reports.view"),
            (NAV_ICONS["scanner"],    "Σαρωτής",     "scanner",    "warehouse.view"),
            ("📋",                    "Ελεγχος",     "audit_log",  "audit.view"),
        ]

        for icon_glyph, label, tab_id, perm in nav_items:
            if self.auth_manager.has_permission(perm):
                self._create_nav_button(f"  {icon_glyph}   {label}", tab_id)

        # Spacer
        ctk.CTkFrame(sidebar, fg_color="transparent").pack(expand=True)

        # Divider
        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=SPACING["md"])

        # Settings nav item
        self._create_nav_button(f"  {NAV_ICONS['settings']}   Ρυθμίσεις", "settings")

        # Divider
        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=SPACING["md"])

        # User card — avatar + name + role
        user = self.auth_manager.get_current_user()
        if user:
            full_name = user.get("full_name", "User")
            initials = "".join(part[:1].upper() for part in full_name.split()[:2]) or "?"

            user_card = ctk.CTkFrame(sidebar, fg_color=COLORS["bg_elevated"], corner_radius=10)
            user_card.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])

            inner = ctk.CTkFrame(user_card, fg_color="transparent")
            inner.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])

            avatar = ctk.CTkLabel(
                inner,
                text=initials,
                width=36,
                height=36,
                corner_radius=18,
                fg_color=COLORS["brand_blue_light"],
                text_color=COLORS["text_primary"],
                font=("Roboto", FONT_SIZES["base"], "bold"),
            )
            avatar.pack(side="left", padx=(0, SPACING["md"]))

            info = ctk.CTkFrame(inner, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                info,
                text=full_name,
                text_color=COLORS["text_primary"],
                font=("Roboto", FONT_SIZES["base"], "bold"),
                anchor="w",
            ).pack(anchor="w", fill="x")

            ctk.CTkLabel(
                info,
                text=self.auth_manager.get_role_label(),
                text_color=COLORS["text_secondary"],
                font=("Roboto", FONT_SIZES["xs"]),
                anchor="w",
            ).pack(anchor="w", fill="x")

        # Logout button
        ctk.CTkButton(
            sidebar,
            text=f"\u23FB  Αποσύνδεση",
            font=("Roboto", FONT_SIZES["base"], "bold"),
            height=42,
            corner_radius=8,
            fg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            command=self._logout
        ).pack(fill="x", padx=SPACING["md"], pady=(0, SPACING["md"]))

    def _create_nav_button(self, label: str, tab_id: str):
        """Create a navigation button with a left-edge accent strip."""
        wrapper = ctk.CTkFrame(self.sidebar, fg_color="transparent",
                               height=NAV_BUTTON_HEIGHT + SPACING["xs"] * 2)
        wrapper.pack(fill="x", padx=SPACING["md"], pady=(SPACING["xs"], SPACING["xs"]))
        wrapper.pack_propagate(False)

        # 3-px left accent strip — colored when active, transparent otherwise
        accent = ctk.CTkFrame(wrapper, width=3, fg_color="transparent", corner_radius=2)
        accent.pack(side="left", fill="y", padx=(0, SPACING["xs"]))
        setattr(self, f"nav_accent_{tab_id}", accent)

        btn = ctk.CTkButton(
            wrapper,
            text=label,
            font=("Roboto", FONT_SIZES["base"]),
            height=NAV_BUTTON_HEIGHT,
            corner_radius=8,
            fg_color="transparent",
            hover_color=COLORS["bg_elevated"],
            text_color=COLORS["text_secondary"],
            anchor="w",
            command=lambda: self._switch_tab(tab_id)
        )
        btn.pack(side="left", fill="both", expand=True)
        setattr(self, f"nav_btn_{tab_id}", btn)

    def _switch_tab(self, tab_id: str):
        """Switch to a tab"""

        # Hide current tab
        if self.current_tab and self.current_tab in self.tabs:
            self.tabs[self.current_tab].grid_forget()

        # Create or show tab
        if tab_id not in self.tabs:
            self._create_tab(tab_id)

        if tab_id in self.tabs:
            self.tabs[tab_id].grid(row=0, column=0, sticky="nsew")
            self.current_tab = tab_id
            self._update_nav_buttons()

    def _create_tab(self, tab_id: str):
        """Create a tab dynamically"""
        try:
            if tab_id == "warehouse":
                from ui.desktop.warehouse_tab import WarehouseTab
                tab = WarehouseTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "customers":
                from ui.desktop.customers_tab import CustomersTab
                tab = CustomersTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "suppliers":
                from ui.desktop.suppliers_tab import SuppliersTab
                tab = SuppliersTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "quotations":
                from ui.desktop.quotations_tab import QuotationsTab
                tab = QuotationsTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "reports":
                from ui.desktop.reports_tab import ReportsTab
                tab = ReportsTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "scanner":
                from ui.desktop.scanner_tab import ScannerTab
                tab = ScannerTab(self.content_frame, db_path=self.db_path)
            elif tab_id == "audit_log":
                from ui.desktop.audit_log_tab import AuditLogTab
                tab = AuditLogTab(self.content_frame, db_path=self.db_path)
                tab.auth_manager = self.auth_manager
            elif tab_id == "settings":
                from ui.desktop.settings_tab import SettingsTab
                tab = SettingsTab(self.content_frame, db_path=self.db_path,
                                  auth_manager=self.auth_manager)
            else:
                return

            tab.grid(row=0, column=0, sticky="nsew")
            self.tabs[tab_id] = tab
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            # Write full traceback to log so we can diagnose
            try:
                from pathlib import Path
                Path("logs/tab_errors.txt").write_text(
                    f"Tab: {tab_id}\nError: {e}\n\n{err}", encoding="utf-8"
                )
            except Exception:
                pass
            messagebox.showerror("Error", f"Failed to load tab {tab_id}: {e}\n\nSee logs/tab_errors.txt")

    def _update_nav_buttons(self):
        """Update nav button styling — active tab gets a filled brand pill + left accent strip."""
        all_tabs = ["warehouse", "customers", "suppliers", "quotations", "reports", "scanner", "audit_log", "settings"]
        for tab_id in all_tabs:
            btn    = getattr(self, f"nav_btn_{tab_id}",    None)
            accent = getattr(self, f"nav_accent_{tab_id}", None)
            if btn:
                if tab_id == self.current_tab:
                    btn.configure(
                        fg_color=COLORS["brand_blue"],
                        text_color=COLORS["text_primary"],
                        border_width=0,
                    )
                    if accent:
                        accent.configure(fg_color=COLORS["nav_accent"])
                else:
                    btn.configure(
                        fg_color="transparent",
                        text_color=COLORS["text_secondary"],
                        border_width=0,
                    )
                    if accent:
                        accent.configure(fg_color="transparent")

    def _show_settings(self):
        """Show settings panel"""
        from ui.desktop.components import SlidePanel

        panel = SlidePanel(
            self.content_frame,
            width=SPACING["2xl"] * 16,
            title="Ρυθμίσεις",
            on_close=lambda: None
        )
        panel.grid(row=0, column=1, sticky="nsew")

        content = panel.get_content_frame()

        # Tabs for different sections
        tabs_frame = ctk.CTkFrame(content, fg_color="transparent")
        tabs_frame.pack(fill="x", pady=SPACING["md"])

        sections = ["Εταιρεία", "Χρήστες", "Κωδικός", "Αντίγραφα", "Διακομιστής"]

        for section in sections:
            ctk.CTkButton(
                tabs_frame,
                text=section,
                fg_color="transparent",
                hover_color=COLORS["bg_elevated"],
                command=lambda s=section: self._show_settings_section(content, s)
            ).pack(side="left", padx=SPACING["sm"])

    def _show_settings_section(self, parent, section: str):
        """Show a settings section"""
        # Clear existing
        for widget in parent.winfo_children()[1:]:
            widget.destroy()

        if section == "Εταιρεία":
            self._create_company_settings(parent)
        elif section == "Χρήστες":
            self._create_user_settings(parent)
        elif section == "Κωδικός":
            self._create_password_settings(parent)
        elif section == "Αντίγραφα":
            self._create_backup_settings(parent)
        elif section == "Διακομιστής":
            self._create_server_settings(parent)

    def _create_company_settings(self, parent):
        """Company information section"""
        ctk.CTkLabel(parent, text="Στοιχεία Εταιρείας", font=("Roboto", FONT_SIZES["lg"], "bold")).pack(anchor="w")

        fields = ["Επωνυμία", "Διεύθυνση", "Τηλέφωνο", "Email", "ΑΦΜ", "Website"]
        for field in fields:
            ctk.CTkLabel(parent, text=field, text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(SPACING["md"], 0))
            ctk.CTkEntry(parent, fg_color=COLORS["bg_elevated"]).pack(fill="x", pady=(0, SPACING["md"]))

    def _create_user_settings(self, parent):
        """User management section"""
        if not self.auth_manager.has_permission('users.view'):
            ctk.CTkLabel(parent, text="Δεν έχετε πρόσβαση", text_color=COLORS["danger"]).pack()
            return

        ctk.CTkLabel(parent, text="Διαχείριση Χρηστών", font=("Roboto", FONT_SIZES["lg"], "bold")).pack(anchor="w")
        ctk.CTkLabel(parent, text="User management table would go here").pack(anchor="w", pady=SPACING["lg"])

    def _create_password_settings(self, parent):
        """Password change section"""
        ctk.CTkLabel(parent, text="Αλλαγή Κωδικού", font=("Roboto", FONT_SIZES["lg"], "bold")).pack(anchor="w")

        ctk.CTkLabel(parent, text="Παλιός κωδικός", text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(SPACING["md"], 0))
        ctk.CTkEntry(parent, fg_color=COLORS["bg_elevated"], show="●").pack(fill="x", pady=(0, SPACING["md"]))

        ctk.CTkLabel(parent, text="Νέος κωδικός", text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(SPACING["md"], 0))
        ctk.CTkEntry(parent, fg_color=COLORS["bg_elevated"], show="●").pack(fill="x", pady=(0, SPACING["md"]))

        ctk.CTkButton(parent, text="Αποθήκευση", fg_color=COLORS["success"]).pack(fill="x", pady=SPACING["lg"])

    def _create_backup_settings(self, parent):
        """Backup section"""
        ctk.CTkLabel(parent, text="Αντίγραφα Ασφαλείας", font=("Roboto", FONT_SIZES["lg"], "bold")).pack(anchor="w")
        ctk.CTkLabel(parent, text="Last backup: Never", text_color=COLORS["text_secondary"]).pack(anchor="w", pady=SPACING["md"])
        ctk.CTkButton(parent, text="Δημιουργία Αντιγράφου", fg_color=COLORS["success"]).pack(fill="x")

    def _create_server_settings(self, parent):
        """Server info section"""
        ctk.CTkLabel(parent, text="Διακομιστής", font=("Roboto", FONT_SIZES["lg"], "bold")).pack(anchor="w")
        ctk.CTkLabel(parent, text="API Server: https://localhost:8443", text_color=COLORS["text_secondary"]).pack(anchor="w", pady=SPACING["sm"])
        ctk.CTkLabel(parent, text="Mobile App: https://YOUR-IP:8443/mobile/", text_color=COLORS["text_secondary"]).pack(anchor="w", pady=SPACING["sm"])
        ctk.CTkLabel(parent, text="Status: ONLINE", text_color=COLORS["success"]).pack(anchor="w", pady=SPACING["sm"])

    def _load_initial_tab(self):
        """Load the first available tab"""
        tab_order = ["warehouse", "customers", "suppliers", "quotations", "reports"]
        for tab_id in tab_order:
            if hasattr(self, f"nav_btn_{tab_id}"):
                self._switch_tab(tab_id)
                break

    def _logout(self):
        """Logout"""
        self.auth_manager.logout()
        self._show_login_screen()

    def _on_closing(self):
        """Close application"""
        self.destroy()
