# ui/desktop/settings_tab.py
"""
Settings Tab for Warehouse Manager — App configuration
"""

import customtkinter as ctk
from tkinter import messagebox
import sqlite3
from utils.db import get_conn
import hashlib
from datetime import datetime
from pathlib import Path

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from ui.desktop.components import ToolbarButton


class SettingsTab(ctk.CTkFrame):
    """Full-page settings tab with sectioned sidebar navigation"""

    _SECTIONS = [
        ("👤  Λογαριασμός",   "account"),
        ("🏢  Εταιρεία",      "company"),
        ("👥  Χρήστες",       "users"),
        ("💾  Αντίγραφα",     "backup"),
        ("📡  Διακομιστής",   "server"),
    ]

    def __init__(self, parent, db_path: str = "warehouse.db", auth_manager=None, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)
        self.db_path = db_path
        self.auth_manager = auth_manager

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._section_btns = {}
        self._active_section = None

        self._create_sidebar()
        self._content_area = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        self._content_area.grid(row=0, column=1, sticky="nsew", padx=SPACING["xl"], pady=SPACING["xl"])
        self._content_area.grid_rowconfigure(0, weight=1)
        self._content_area.grid_columnconfigure(0, weight=1)

        self._show_section("account")

    # ------------------------------------------------------------------ sidebar
    def _create_sidebar(self):
        sidebar = ctk.CTkFrame(self, fg_color=COLORS["bg_surface"], width=200, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(
            sidebar, text="Ρυθμίσεις",
            font=("Roboto", FONT_SIZES["xl"], "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(fill="x", padx=SPACING["lg"], pady=(SPACING["xl"], SPACING["lg"]))

        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=SPACING["md"], pady=(0, SPACING["md"]))

        for label, key in self._SECTIONS:
            btn = ctk.CTkButton(
                sidebar,
                text=label,
                font=("Roboto", FONT_SIZES["base"]),
                height=42,
                corner_radius=8,
                anchor="w",
                fg_color="transparent",
                hover_color=COLORS["bg_elevated"],
                text_color=COLORS["text_secondary"],
                command=lambda k=key: self._show_section(k),
            )
            btn.pack(fill="x", padx=SPACING["md"], pady=SPACING["xs"])
            self._section_btns[key] = btn

    def _show_section(self, key: str):
        # Update button styles
        for k, btn in self._section_btns.items():
            if k == key:
                btn.configure(fg_color=COLORS["brand_blue"], text_color=COLORS["text_primary"])
            else:
                btn.configure(fg_color="transparent", text_color=COLORS["text_secondary"])

        # Clear and rebuild content
        for w in self._content_area.winfo_children():
            w.destroy()

        scroll = ctk.CTkScrollableFrame(self._content_area, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        getattr(self, f"_section_{key}")(scroll)
        self._active_section = key

    # ------------------------------------------------------------------ helpers
    def _section_title(self, parent, text: str):
        ctk.CTkLabel(
            parent, text=text,
            font=("Roboto", FONT_SIZES["2xl"], "bold"),
            text_color=COLORS["text_primary"], anchor="w",
        ).pack(fill="x", pady=(0, SPACING["lg"]))
        ctk.CTkFrame(parent, height=1, fg_color=COLORS["border"]).pack(fill="x", pady=(0, SPACING["xl"]))

    def _field(self, parent, label: str, value: str = "", show: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(
            parent, text=label,
            font=("Roboto", FONT_SIZES["sm"]),
            text_color=COLORS["text_secondary"], anchor="w",
        ).pack(fill="x", pady=(SPACING["sm"], 2))
        entry = ctk.CTkEntry(
            parent,
            fg_color=COLORS["bg_elevated"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            height=38,
            show=show,
        )
        entry.pack(fill="x", pady=(0, SPACING["sm"]))
        if value:
            entry.insert(0, value)
        return entry

    # ------------------------------------------------------------------ sections
    def _section_account(self, parent):
        self._section_title(parent, "Λογαριασμός")

        user = self.auth_manager.get_current_user() if self.auth_manager else {}
        full_name = user.get("full_name", "") if user else ""
        username = user.get("username", "") if user else ""

        ctk.CTkLabel(parent, text="Πληροφορίες",
                     font=("Roboto", FONT_SIZES["base"], "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", pady=(0, SPACING["sm"]))

        name_lbl = ctk.CTkLabel(parent, text=f"Όνομα:  {full_name}",
                                 text_color=COLORS["text_secondary"], anchor="w")
        name_lbl.pack(fill="x")
        uname_lbl = ctk.CTkLabel(parent, text=f"Username:  {username}",
                                  text_color=COLORS["text_secondary"], anchor="w")
        uname_lbl.pack(fill="x", pady=(0, SPACING["xl"]))

        ctk.CTkLabel(parent, text="Αλλαγή Κωδικού",
                     font=("Roboto", FONT_SIZES["base"], "bold"),
                     text_color=COLORS["text_primary"], anchor="w").pack(fill="x", pady=(0, SPACING["sm"]))

        e_old = self._field(parent, "Τρέχων κωδικός", show="●")
        e_new = self._field(parent, "Νέος κωδικός", show="●")
        e_confirm = self._field(parent, "Επιβεβαίωση νέου κωδικού", show="●")

        def _change_password():
            old = e_old.get()
            new = e_new.get()
            confirm = e_confirm.get()
            if not old or not new:
                messagebox.showerror("Σφάλμα", "Συμπλήρωσε όλα τα πεδία.")
                return
            if new != confirm:
                messagebox.showerror("Σφάλμα", "Οι κωδικοί δεν ταιριάζουν.")
                return
            if len(new) < 4:
                messagebox.showerror("Σφάλμα", "Ο κωδικός πρέπει να έχει τουλάχιστον 4 χαρακτήρες.")
                return
            old_hash = hashlib.sha256(old.encode()).hexdigest()
            new_hash = hashlib.sha256(new.encode()).hexdigest()
            with get_conn(self.db_path) as conn:
                cur = conn.cursor()
                cur.execute("SELECT id FROM users WHERE username=? AND password_hash=?",
                            (username, old_hash))
                if not cur.fetchone():
                    messagebox.showerror("Σφάλμα", "Λάθος τρέχων κωδικός.")
                    return
                cur.execute("UPDATE users SET password_hash=?, updated_at=? WHERE username=?",
                            (new_hash, datetime.now().isoformat(), username))
                conn.commit()
            messagebox.showinfo("Επιτυχία", "Ο κωδικός άλλαξε επιτυχώς!")
            e_old.delete(0, "end")
            e_new.delete(0, "end")
            e_confirm.delete(0, "end")

        ToolbarButton(parent, text="Αποθήκευση κωδικού", style="success",
                      command=_change_password).pack(fill="x", pady=SPACING["lg"])

    def _section_company(self, parent):
        self._section_title(parent, "Στοιχεία Εταιρείας")
        ctk.CTkLabel(parent, text="Αυτά τα στοιχεία εμφανίζονται στις προσφορές PDF.",
                     text_color=COLORS["text_secondary"], anchor="w").pack(fill="x", pady=(0, SPACING["lg"]))

        # Load current company settings
        company_data = self._load_company_settings()

        fields_config = [
            ("company_name", "Επωνυμία *"),
            ("company_address", "Διεύθυνση"),
            ("company_phone", "Τηλέφωνο"),
            ("company_email", "Email"),
            ("company_tax_id", "ΑΦΜ"),
            ("company_website", "Website"),
        ]

        entries = {}
        for key, label in fields_config:
            value = company_data.get(key, "")
            # Default company name if not set
            if key == "company_name" and not value:
                value = "My Company"
            entries[key] = self._field(parent, label, value)

        def _save_company():
            try:
                data = {key: entries[key].get().strip() for key, _ in fields_config}
                company_name = data["company_name"]
                if not company_name:
                    messagebox.showerror("Σφάλμα", "Η επωνυμία είναι υποχρεωτική.")
                    return

                with get_conn(self.db_path) as conn:
                    cursor = conn.cursor()
                    for key, value in data.items():
                        cursor.execute(
                            "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
                            (key, value)
                        )
                    conn.commit()

                messagebox.showinfo("Επιτυχία", "Τα στοιχεία εταιρείας αποθηκεύτηκαν.")
            except Exception as e:
                messagebox.showerror("Σφάλμα", f"Σφάλμα αποθήκευσης: {str(e)}")

        ToolbarButton(parent, text="Αποθήκευση", style="success",
                      command=_save_company).pack(fill="x", pady=SPACING["lg"])

    def _load_company_settings(self) -> dict:
        """Load company settings from metadata table"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT key, value FROM metadata WHERE key LIKE 'company_%'")
                return {row["key"]: row["value"] for row in cursor.fetchall()}
        except:
            return {}

    def _section_users(self, parent):
        self._section_title(parent, "Διαχείριση Χρηστών")

        if self.auth_manager and not self.auth_manager.has_permission('users.view'):
            ctk.CTkLabel(parent, text="Δεν έχετε πρόσβαση σε αυτή την ενότητα.",
                         text_color=COLORS["danger"]).pack()
            return

        # Load users
        try:
            with get_conn(self.db_path) as conn:
                cur = conn.cursor()
                cur.execute("SELECT id, username, full_name, role FROM users ORDER BY id")
                users = [dict(r) for r in cur.fetchall()]
        except Exception as e:
            ctk.CTkLabel(parent, text=f"Σφάλμα: {e}", text_color=COLORS["danger"]).pack()
            return

        # User list
        for u in users:
            row = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"], corner_radius=8)
            row.pack(fill="x", pady=SPACING["xs"])
            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])

            ctk.CTkLabel(inner, text=u["full_name"],
                         font=("Roboto", FONT_SIZES["base"], "bold"),
                         text_color=COLORS["text_primary"], anchor="w").pack(side="left")
            ctk.CTkLabel(inner, text=f"@{u['username']}  ·  {u['role']}",
                         text_color=COLORS["text_secondary"], anchor="w").pack(side="left", padx=SPACING["md"])

        ctk.CTkLabel(parent, text="Για προσθήκη/διαγραφή χρηστών χρησιμοποίησε την οθόνη διαχείρισης χρηστών.",
                     text_color=COLORS["text_muted"], anchor="w").pack(fill="x", pady=(SPACING["lg"], 0))

        ToolbarButton(parent, text="Άνοιγμα Διαχείρισης Χρηστών", style="primary",
                      command=self._open_user_management).pack(fill="x", pady=SPACING["lg"])

    def _open_user_management(self):
        try:
            from ui.desktop.user_management_window import UserManagementWindow
            win = UserManagementWindow(self, auth_manager=self.auth_manager)
            win.focus()
        except Exception as e:
            messagebox.showerror("Σφάλμα", str(e))

    def _section_backup(self, parent):
        self._section_title(parent, "Αντίγραφα Ασφαλείας")

        backups_dir = Path("backups")
        backups = sorted(backups_dir.iterdir(), reverse=True) if backups_dir.exists() else []

        ctk.CTkLabel(parent, text=f"Υπάρχοντα αντίγραφα: {len(backups)}",
                     text_color=COLORS["text_secondary"], anchor="w").pack(fill="x", pady=(0, SPACING["lg"]))

        for b in backups[:5]:
            ctk.CTkLabel(parent, text=f"  {b.name}",
                         text_color=COLORS["text_muted"], anchor="w",
                         font=("Roboto", FONT_SIZES["xs"])).pack(fill="x")

        def _do_backup():
            try:
                from utils.backup import BackupManager
                bm = BackupManager(self.db_path)
                path = bm.create_backup()
                messagebox.showinfo("Backup", f"Αντίγραφο δημιουργήθηκε:\n{path}")
            except Exception as e:
                messagebox.showerror("Σφάλμα", str(e))

        ToolbarButton(parent, text="Δημιουργία Αντιγράφου Τώρα", style="success",
                      command=_do_backup).pack(fill="x", pady=SPACING["lg"])

    def _section_server(self, parent):
        self._section_title(parent, "Διακομιστής Mobile")

        import socket
        try:
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
        except Exception:
            local_ip = "—"

        info = [
            ("Τοπική IP", local_ip),
            ("API Port", "8443"),
            ("Mobile URL", f"https://{local_ip}:8443/mobile/"),
            ("HTTP Port", "8000"),
        ]

        for label, value in info:
            row = ctk.CTkFrame(parent, fg_color=COLORS["bg_surface"], corner_radius=8)
            row.pack(fill="x", pady=SPACING["xs"])
            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])
            ctk.CTkLabel(inner, text=label, text_color=COLORS["text_secondary"],
                         width=120, anchor="w").pack(side="left")
            ctk.CTkLabel(inner, text=value, text_color=COLORS["text_primary"],
                         font=("Roboto", FONT_SIZES["base"], "bold"), anchor="w").pack(side="left")

        ctk.CTkLabel(parent,
                     text="Ξεκίνα το mobile server με START_MOBILE.bat",
                     text_color=COLORS["text_muted"], anchor="w").pack(fill="x", pady=(SPACING["lg"], 0))
