# ui/desktop/reports_tab.py
"""
Reports/Tasks Tab for Warehouse Manager — Kanban board for task management
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional, List, Dict
import sqlite3
from utils.db import get_conn
from datetime import datetime

from ui.desktop.theme import COLORS, SPACING, FONT_SIZES
from ui.desktop.components import SearchBar, ToolbarButton, StatusBadge, StatCard


PRIORITY_COLORS = {
    "HIGH": COLORS["danger"],
    "MEDIUM": COLORS["warning"],
    "LOW": COLORS["text_muted"],
}

STATUS_COLUMNS = ["ΕΚΚΡΕΜΗΣ", "ΣΕ ΕΞΕΛΙΞΗ", "ΟΛΟΚΛΗΡΩΜΕΝΗ"]


# ============================================================================
# DATABASE MANAGER
# ============================================================================

class ReportsDatabaseManager:
    """Handle task/reports database operations"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path

    def get_tasks(self, search_term: str = "", status_filter: str = "") -> List[Dict]:
        """Get tasks with filters"""
        with get_conn(self.db_path) as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM tasks WHERE 1=1"
            params = []

            if search_term:
                query += " AND title LIKE ?"
                params.append(f"%{search_term}%")

            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            query += " ORDER BY created_at DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def update_task_status(self, task_id: int, status: str) -> tuple:
        """Update task status"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE tasks SET status = ? WHERE id = ?",
                    (status, task_id)
                )
                conn.commit()
                return True, "Ενημερώθηκε"
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"

    def delete_task(self, task_id: int) -> tuple:
        """Delete task"""
        try:
            with get_conn(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
                conn.commit()
                return True, "Διαγράφηκε"
        except Exception as e:
            return False, f"Σφάλμα: {str(e)}"


# ============================================================================
# REPORTS/TASKS TAB (KANBAN BOARD)
# ============================================================================

class ReportsTab(ctk.CTkFrame):
    """Reports tab with Kanban board"""

    def __init__(self, parent, db_path: str = "warehouse.db", **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_base"], **kwargs)

        self.db_path = db_path
        self.db_manager = ReportsDatabaseManager(db_path)
        self.tasks: Dict[str, List[Dict]] = {"ΕΚΚΡΕΜΗΣ": [], "ΣΕ ΕΞΕΛΙΞΗ": [], "ΟΛΟΚΛΗΡΩΜΕΝΗ": []}

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._create_ui()
        self._load_tasks()

    def _create_ui(self):
        """Create main UI"""
        main_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_base"])
        main_frame.grid(row=0, column=0, sticky="nsew", padx=SPACING["lg"], pady=SPACING["lg"])
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)

        # Stats bar
        stats = ctk.CTkFrame(main_frame, fg_color="transparent")
        stats.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        self._sc_total     = StatCard(stats, "Σύνολο",       "—", COLORS["brand_blue_light"])
        self._sc_pending   = StatCard(stats, "Εκκρεμείς",    "—", COLORS["warning"])
        self._sc_progress  = StatCard(stats, "Σε Εξέλιξη",   "—", COLORS["brand_blue_light"])
        self._sc_done      = StatCard(stats, "Ολοκληρωμένες","—", COLORS["success"])
        for idx, card in enumerate([self._sc_total, self._sc_pending, self._sc_progress, self._sc_done]):
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else SPACING["md"], 0))

        # Toolbar
        toolbar = ctk.CTkFrame(main_frame, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))

        ToolbarButton(toolbar, text="+ Νέα Εργασία", style="primary", command=self._new_task).pack(side="left")
        self.search_bar = SearchBar(toolbar, placeholder="Αναζήτηση...", on_change=self._on_search)
        self.search_bar.pack(side="right", fill="x", padx=(SPACING["xl"], 0))

        # Kanban board (3 columns)
        board = ctk.CTkFrame(main_frame, fg_color="transparent")
        board.grid(row=2, column=0, sticky="nsew")
        board.grid_rowconfigure(0, weight=1)
        board.grid_columnconfigure(0, weight=1)
        board.grid_columnconfigure(1, weight=1)
        board.grid_columnconfigure(2, weight=1)

        self.columns = {}
        for idx, status in enumerate(STATUS_COLUMNS):
            self.columns[status] = self._create_column(board, status, idx)

    def _create_column(self, parent, status: str, col_idx: int) -> ctk.CTkScrollableFrame:
        """Create a Kanban column"""
        column = ctk.CTkScrollableFrame(parent, fg_color=COLORS["bg_surface"], label_text=status)
        column.grid(row=0, column=col_idx, sticky="nsew", padx=SPACING["md"], pady=SPACING["sm"])
        return column

    def _on_search(self, term: str):
        self._load_tasks(search_term=term)

    def _load_tasks(self, search_term: str = ""):
        """Load tasks from database"""
        all_tasks = self.db_manager.get_tasks(search_term=search_term)

        for status in STATUS_COLUMNS:
            self.tasks[status] = [t for t in all_tasks if t.get('status') == status]

        pending   = len(self.tasks["ΕΚΚΡΕΜΗΣ"])
        progress  = len(self.tasks["ΣΕ ΕΞΕΛΙΞΗ"])
        done      = len(self.tasks["ΟΛΟΚΛΗΡΩΜΕΝΗ"])
        self._sc_total.set_value(pending + progress + done)
        self._sc_pending.set_value(pending)
        self._sc_progress.set_value(progress)
        self._sc_done.set_value(done)

        self._render_cards()

    def _render_cards(self):
        """Render task cards in columns"""
        for status in STATUS_COLUMNS:
            # Clear column
            for widget in self.columns[status].winfo_children():
                widget.destroy()

            # Add count badge
            count = len(self.tasks[status])
            header = ctk.CTkFrame(self.columns[status], fg_color="transparent")
            header.pack(fill="x", pady=(0, SPACING["md"]), padx=SPACING["sm"])
            ctk.CTkLabel(header, text=f"{status} ({count})", text_color=COLORS["text_secondary"], font=("Roboto", 12, "bold")).pack()

            # Add task cards
            for task in self.tasks[status]:
                self._render_task_card(self.columns[status], task)

    def _render_task_card(self, parent, task: Dict):
        """Render individual task card"""
        priority = task.get('priority', 'LOW')
        priority_color = PRIORITY_COLORS.get(priority, COLORS["text_muted"])

        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS["bg_elevated"],
            border_color=priority_color,
            border_width=2,
            corner_radius=10
        )
        card.pack(fill="x", padx=SPACING["md"], pady=SPACING["sm"])

        # Top row: priority badge
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=SPACING["md"], pady=(SPACING["md"], 0))
        StatusBadge(top, text=priority, color=priority_color).pack(side="right")

        # Title
        ctk.CTkLabel(
            card,
            text=task.get('title', 'Χωρίς τίτλο'),
            text_color=COLORS["text_primary"],
            font=("Roboto", 13, "bold"),
            anchor="w",
            wraplength=220,
            justify="left",
        ).pack(anchor="w", padx=SPACING["md"], pady=(SPACING["xs"], 0))

        # Due date
        due_date = task.get('due_date', '')
        if due_date:
            ctk.CTkLabel(
                card,
                text=f"Λήξη: {due_date}",
                text_color=COLORS["text_muted"],
                font=("Roboto", 10),
                anchor="w",
            ).pack(anchor="w", padx=SPACING["md"], pady=(SPACING["xs"], 0))

        # Buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(fill="x", padx=SPACING["md"], pady=SPACING["md"])

        ctk.CTkButton(
            btn_frame,
            text="Επεξεργασία",
            height=28,
            font=("Roboto", 11),
            fg_color=COLORS["brand_blue_light"],
            hover_color=COLORS["brand_blue"],
            command=lambda t=task: self._edit_task(t)
        ).pack(side="left", padx=(0, SPACING["xs"]), fill="x", expand=True)

        ctk.CTkButton(
            btn_frame,
            text="Διαγραφή",
            height=28,
            font=("Roboto", 11),
            fg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            command=lambda t=task: self._delete_task(t)
        ).pack(side="left", fill="x", expand=True)

    def _open_task_form(self, task: Optional[Dict] = None):
        """Open add/edit task dialog"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Νέα Εργασία" if not task else "Επεξεργασία Εργασίας")
        dialog.geometry("460x500")
        dialog.configure(fg_color=COLORS["bg_surface"])
        dialog.transient(self)
        dialog.grab_set()

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=SPACING["xl"], pady=SPACING["lg"])

        def _field(label, value=""):
            ctk.CTkLabel(scroll, text=label, text_color=COLORS["text_secondary"],
                         font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
            entry = ctk.CTkEntry(scroll, fg_color=COLORS["bg_elevated"], border_color=COLORS["border"],
                                 text_color=COLORS["text_primary"], height=38)
            entry.pack(fill="x")
            if value:
                entry.insert(0, str(value))
            return entry

        e_title = _field("Τίτλος *", task.get('title', '') if task else "")

        ctk.CTkLabel(scroll, text="Περιγραφή", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        e_desc = ctk.CTkTextbox(scroll, fg_color=COLORS["bg_elevated"], text_color=COLORS["text_primary"],
                                height=70, border_color=COLORS["border"], border_width=2)
        e_desc.pack(fill="x")
        if task and task.get('description'):
            e_desc.insert("1.0", task['description'])

        ctk.CTkLabel(scroll, text="Προτεραιότητα", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        priority_var = ctk.StringVar(value=task.get('priority', 'MEDIUM') if task else 'MEDIUM')
        ctk.CTkOptionMenu(scroll, values=["HIGH", "MEDIUM", "LOW"], variable=priority_var,
                          fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
                          text_color=COLORS["text_primary"]).pack(fill="x")

        ctk.CTkLabel(scroll, text="Κατάσταση", text_color=COLORS["text_secondary"],
                     font=("Roboto", 11), anchor="w").pack(fill="x", pady=(SPACING["md"], 2))
        status_var = ctk.StringVar(value=task.get('status', 'ΕΚΚΡΕΜΗΣ') if task else 'ΕΚΚΡΕΜΗΣ')
        ctk.CTkOptionMenu(scroll, values=STATUS_COLUMNS, variable=status_var,
                          fg_color=COLORS["bg_elevated"], button_color=COLORS["brand_blue"],
                          text_color=COLORS["text_primary"]).pack(fill="x")

        e_due = _field("Ημερομηνία (YYYY-MM-DD)", task.get('due_date', '') if task else "")

        def _save():
            title = e_title.get().strip()
            if not title:
                messagebox.showerror("Σφάλμα", "Ο τίτλος είναι υποχρεωτικός.", parent=dialog)
                return
            try:
                now = datetime.now().isoformat()
                with get_conn(self.db_path) as conn:
                    cursor = conn.cursor()
                    if task:
                        cursor.execute(
                            "UPDATE tasks SET title=?, description=?, priority=?, status=?, due_date=?, updated_at=? WHERE id=?",
                            (title, e_desc.get("1.0", "end").strip(), priority_var.get(),
                             status_var.get(), e_due.get().strip() or None, now, task['id'])
                        )
                    else:
                        cursor.execute(
                            "INSERT INTO tasks (title, description, priority, status, due_date, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                            (title, e_desc.get("1.0", "end").strip(), priority_var.get(),
                             status_var.get(), e_due.get().strip() or None, now, now)
                        )
                    conn.commit()
                dialog.destroy()
                self._load_tasks()
            except Exception as e:
                messagebox.showerror("Σφάλμα", str(e), parent=dialog)

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=SPACING["xl"], pady=SPACING["lg"])
        from ui.desktop.components import ToolbarButton
        ToolbarButton(btn_row, text="Αποθήκευση", style="success", command=_save).pack(side="left", fill="x", expand=True, padx=(0, SPACING["sm"]))
        ToolbarButton(btn_row, text="Άκυρο", style="secondary", command=dialog.destroy).pack(side="left", fill="x", expand=True)

    def _new_task(self):
        """Create new task"""
        self._open_task_form()

    def _edit_task(self, task: Dict):
        """Edit task"""
        self._open_task_form(task)

    def _delete_task(self, task: Dict):
        """Delete task"""
        if messagebox.askyesno("Επιβεβαίωση", f"Διαγραφή εργασίας '{task.get('title')}';\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί."):
            success, msg = self.db_manager.delete_task(task.get('id'))
            if success:
                self._load_tasks()
            else:
                messagebox.showerror("Σφάλμα", msg)
