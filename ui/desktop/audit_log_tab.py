# -*- coding: utf-8 -*-
"""
Audit Log Tab for Warehouse Manager — View and analyze system audit logs
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import List, Dict
import sqlite3
from utils.db import get_conn
from datetime import datetime, timedelta

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from ui.desktop.components import SearchBar, ToolbarButton, DataTable

try:
    from utils.audit_log import get_audit_logs, get_user_activity, get_entity_history, cleanup_old_logs
except ImportError:
    def get_audit_logs(**kwargs): return []
    def get_user_activity(*args, **kwargs): return {}
    def get_entity_history(*args, **kwargs): return []
    def cleanup_old_logs(*args): return 0


class AuditLogDatabaseManager:
    """Handle audit log database operations"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_all_users(self) -> List[Dict]:
        """Get all users for filtering"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT id, username, full_name FROM users ORDER BY full_name")
                return [dict(row) for row in cursor.fetchall()]
        except:
            return []

    def get_all_actions(self) -> List[str]:
        """Get all unique actions in audit log"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT action FROM audit_log ORDER BY action")
                return [row[0] for row in cursor.fetchall()]
        except:
            return []


class AuditLogTab(ctk.CTkFrame):
    """Audit Log viewer with filtering and user activity insights"""

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db_manager = AuditLogDatabaseManager(db_path)
        self.current_logs: List[Dict] = []

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._create_ui()
        self._load_logs()

    def _create_ui(self):
        """Create main UI"""
        main_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        main_frame.grid(row=0, column=0, sticky="nsew", padx=SPACING["lg"], pady=SPACING["lg"])
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)

        # Title
        ctk.CTkLabel(
            main_frame, text="📋 Αρχείο Ελέγχου (Audit Log)",
            font=("Roboto", FONT_SIZES["2xl"], "bold"),
            text_color=COLORS["text_primary"]
        ).grid(row=0, column=0, sticky="w", pady=(0, SPACING["lg"]))

        # Filter bar
        filter_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        filter_frame.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        filter_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(filter_frame, text="Φίλτρα:", text_color=COLORS["text_secondary"]).grid(
            row=0, column=0, sticky="w", padx=(0, SPACING["md"])
        )

        # User filter
        self.user_var = ctk.StringVar(value="Όλοι")
        users = [dict(id=0, full_name="Όλοι")] + self.db_manager.get_all_users()
        user_labels = [u["full_name"] for u in users]
        self.user_map = {u["full_name"]: u["id"] for u in users}

        ctk.CTkOptionMenu(
            filter_frame, values=user_labels, variable=self.user_var,
            fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
            text_color=COLORS["text_primary"], command=self._on_filter_change
        ).grid(row=0, column=1, sticky="w", padx=SPACING["md"])

        # Action filter
        self.action_var = ctk.StringVar(value="Όλες οι ενέργειες")
        actions = ["Όλες οι ενέργειες"] + self.db_manager.get_all_actions()

        ctk.CTkOptionMenu(
            filter_frame, values=actions, variable=self.action_var,
            fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
            text_color=COLORS["text_primary"], command=self._on_filter_change
        ).grid(row=0, column=2, sticky="w", padx=SPACING["md"])

        # Days filter
        self.days_var = ctk.StringVar(value="7")
        ctk.CTkOptionMenu(
            filter_frame, values=["1", "7", "30", "90"],
            variable=self.days_var,
            fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
            text_color=COLORS["text_primary"], command=self._on_filter_change
        ).grid(row=0, column=3, sticky="w", padx=SPACING["md"])

        ToolbarButton(filter_frame, text="Εκκαθάριση", style="secondary",
                     command=self._cleanup_old_logs).grid(row=0, column=4, sticky="e", padx=(SPACING["lg"], 0))

        # Data table
        self.table = DataTable(main_frame, columns=["Χρόνος", "Χρήστης", "Ενέργεια", "Οντότητα"])
        self.table.grid(row=2, column=0, sticky="nsew")

    def _on_filter_change(self, *args):
        """Handle filter changes"""
        self._load_logs()

    def _load_logs(self):
        """Load audit logs with filters"""
        try:
            user_id = self.user_map.get(self.user_var.get(), 0)
            action = self.action_var.get()
            if action == "Όλες οι ενέργειες":
                action = None
            days = int(self.days_var.get())

            from_date = (datetime.now() - timedelta(days=days)).isoformat()

            self.current_logs = get_audit_logs(
                limit=200,
                user_id=user_id if user_id else None,
                action=action,
                from_date=from_date
            )

            # Clear and populate table
            self.table.clear()
            for log in self.current_logs:
                timestamp = log.get("timestamp", "")
                if timestamp:
                    # Format datetime
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        timestamp = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except:
                        pass

                row = [
                    timestamp,
                    log.get("username", "—"),
                    log.get("action", "—"),
                    f"{log.get('entity_type', '—')} #{log.get('entity_id', '')}"
                ]
                self.table.add_row(row)

        except Exception as e:
            messagebox.showerror("Σφάλμα", f"Σφάλμα φόρτωσης αρχείου: {str(e)}")

    def _cleanup_old_logs(self):
        """Cleanup logs older than 90 days"""
        if messagebox.askyesno("Επιβεβαίωση", 
                              "Διαγραφή αρχείων παλαιότερων των 90 ημερών;"):
            try:
                deleted = cleanup_old_logs(days=90)
                messagebox.showinfo("Ολοκληρώθηκε", f"Διεγράφησαν {deleted} εγγραφές")
                self._load_logs()
            except Exception as e:
                messagebox.showerror("Σφάλμα", str(e))
