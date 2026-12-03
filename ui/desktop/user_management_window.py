# user_management_window.py
"""
User Management Window
Separate window for managing users (admin/manager only)
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional
from ui.desktop.icons import ICONS


class UserManagementWindow(ctk.CTkToplevel):
    """
    Separate window for user management.
    Only accessible by Admin and Manager roles.
    """
    
    def __init__(self, parent, auth_manager):
        """
        Initialize User Management Window
        
        Args:
            parent: Parent window
            auth_manager: AuthManager instance
        """
        super().__init__(parent)
        
        self.auth_manager = auth_manager
        self.selected_user_id: Optional[int] = None
        
        # Window setup
        self.title(" Διαχείριση Χρηστών - Warehouse Manager")
        self.geometry("900x600")
        self.minsize(800, 500)
        
        # Center on parent
        self.transient(parent)
        self.grab_set()
        
        # Colors
        self.colors = {
            'bg': '#0a1929',
            'card': '#132f4c',
            'card_hover': '#1a3a52',
            'accent': '#0288d1',
            'success': '#4caf50',
            'warning': '#ff9800',
            'danger': '#f44336',
            'text': '#ffffff',
            'text_secondary': '#b0bec5'
        }
        
        self.configure(fg_color=self.colors['bg'])
        
        self.setup_ui()
        self.load_users()
        self._auto_select_first()

        # Focus
        self.focus()
    
    def setup_ui(self):
        """Setup the UI"""
        # Header
        header = ctk.CTkFrame(self, fg_color=self.colors['card'], height=60)
        header.pack(fill="x", padx=0, pady=0)
        header.pack_propagate(False)
        
        header_label = ctk.CTkLabel(
            header,
            text=" Διαχείριση Χρηστών",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=self.colors['text']
        )
        header_label.pack(side="left", padx=20, pady=15)
        
        # Current user info
        current_user = self.auth_manager.get_current_user()
        if current_user:
            user_info = ctk.CTkLabel(
                header,
                text=f" {current_user['full_name']} ({self.auth_manager.get_role_label()})",
                font=ctk.CTkFont(size=13),
                text_color=self.colors['text_secondary']
            )
            user_info.pack(side="right", padx=20)
        
        # Main content - split into left (list) and right (form)
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Left panel - User list
        left_panel = ctk.CTkFrame(content, fg_color=self.colors['card'], corner_radius=12)
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        # List header
        list_header = ctk.CTkFrame(left_panel, fg_color="transparent")
        list_header.pack(fill="x", padx=15, pady=15)
        
        list_title = ctk.CTkLabel(
            list_header,
            text=f"{ICONS['users']}  Λίστα Χρηστών",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=self.colors['text']
        )
        list_title.pack(side="left")
        
        # Add user button
        add_btn = ctk.CTkButton(
            list_header,
            text=f"{ICONS['plus']}  Νέος",
            width=80,
            height=32,
            fg_color=self.colors['success'],
            hover_color="#388e3c",
            command=self.new_user
        )
        add_btn.pack(side="right")
        
        # Users list (scrollable)
        self.users_frame = ctk.CTkScrollableFrame(
            left_panel,
            fg_color="transparent"
        )
        self.users_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Right panel - User form
        right_panel = ctk.CTkFrame(content, fg_color=self.colors['card'], corner_radius=12, width=350)
        right_panel.pack(side="right", fill="y", padx=(10, 0))
        right_panel.pack_propagate(False)
        
        # Form header
        self.form_title = ctk.CTkLabel(
            right_panel,
            text=" Επεξεργασία Χρήστη",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=self.colors['text']
        )
        self.form_title.pack(pady=15)
        
        # Form fields
        form_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        form_frame.pack(fill="x", padx=20, pady=10)
        
        # Username
        ctk.CTkLabel(
            form_frame,
            text="Username:",
            font=ctk.CTkFont(size=13),
            text_color=self.colors['text_secondary'],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.username_entry = ctk.CTkEntry(
            form_frame,
            height=40,
            font=ctk.CTkFont(size=14),
            fg_color=self.colors['card_hover'],
            border_color="#2d5a7b"
        )
        self.username_entry.pack(fill="x", pady=(0, 15))
        
        # Full Name
        ctk.CTkLabel(
            form_frame,
            text="Ονοματεπώνυμο:",
            font=ctk.CTkFont(size=13),
            text_color=self.colors['text_secondary'],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.fullname_entry = ctk.CTkEntry(
            form_frame,
            height=40,
            font=ctk.CTkFont(size=14),
            fg_color=self.colors['card_hover'],
            border_color="#2d5a7b"
        )
        self.fullname_entry.pack(fill="x", pady=(0, 15))
        
        # Password
        ctk.CTkLabel(
            form_frame,
            text="Κωδικός (κενό = χωρίς αλλαγή):",
            font=ctk.CTkFont(size=13),
            text_color=self.colors['text_secondary'],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.password_entry = ctk.CTkEntry(
            form_frame,
            height=40,
            font=ctk.CTkFont(size=14),
            fg_color=self.colors['card_hover'],
            border_color="#2d5a7b",
            show="●"
        )
        self.password_entry.pack(fill="x", pady=(0, 15))
        
        # Role
        ctk.CTkLabel(
            form_frame,
            text="Ρόλος:",
            font=ctk.CTkFont(size=13),
            text_color=self.colors['text_secondary'],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        # Get manageable roles
        manageable_roles = self.auth_manager.get_manageable_roles()
        role_options = [f"{self.auth_manager.ROLES.get(r, r)}" for r in manageable_roles]
        
        self.role_var = ctk.StringVar(value="")
        self.role_combo = ctk.CTkComboBox(
            form_frame,
            height=40,
            font=ctk.CTkFont(size=14),
            fg_color=self.colors['card_hover'],
            border_color="#2d5a7b",
            button_color=self.colors['accent'],
            dropdown_fg_color=self.colors['card'],
            values=role_options,
            variable=self.role_var
        )
        self.role_combo.pack(fill="x", pady=(0, 20))
        
        # Store role mapping
        self.role_mapping = {self.auth_manager.ROLES.get(r, r): r for r in manageable_roles}
        self.role_reverse = {r: self.auth_manager.ROLES.get(r, r) for r in manageable_roles}
        
        # Action buttons
        btn_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
        btn_frame.pack(fill="x", pady=10)
        
        self.save_btn = ctk.CTkButton(
            btn_frame,
            text=f"{ICONS['save']}  Αποθήκευση",
            height=45,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=self.colors['success'],
            hover_color="#388e3c",
            command=self.save_user
        )
        self.save_btn.pack(fill="x", pady=(0, 10))
        
        self.delete_btn = ctk.CTkButton(
            btn_frame,
            text=f"{ICONS['trash']}  Διαγραφή",
            height=45,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=self.colors['danger'],
            hover_color="#c62828",
            command=self.delete_user
        )
        self.delete_btn.pack(fill="x", pady=(0, 10))
        
        self.cancel_btn = ctk.CTkButton(
            btn_frame,
            text=f"{ICONS['close']}  Ακύρωση",
            height=45,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.clear_form
        )
        self.cancel_btn.pack(fill="x")
        
        # Initially hide delete button and disable form
        self.delete_btn.pack_forget()
        self.set_form_state(False)
    
    def load_users(self):
        """Load and display users"""
        # Clear current list
        for widget in self.users_frame.winfo_children():
            widget.destroy()
        
        users = self.auth_manager.get_all_users()
        current_user = self.auth_manager.get_current_user()
        
        if not users:
            no_users = ctk.CTkLabel(
                self.users_frame,
                text="Δεν βρέθηκαν χρήστες",
                font=ctk.CTkFont(size=14),
                text_color=self.colors['text_secondary']
            )
            no_users.pack(pady=20)
            return
        
        for user in users:
            self.create_user_card(user, is_current=(current_user and user['id'] == current_user['id']))
    
    def _auto_select_first(self):
        users = self.auth_manager.get_all_users()
        first = next((u for u in users if self.auth_manager.can_manage_role(u['role'])), None)
        if first:
            self.select_user(first)

    def create_user_card(self, user: dict, is_current: bool = False):
        """Create a user card in the list"""
        # Determine if current user can manage this user
        can_manage = self.auth_manager.can_manage_role(user['role'])
        
        card = ctk.CTkFrame(
            self.users_frame,
            fg_color=self.colors['card_hover'] if is_current else "transparent",
            corner_radius=8,
            border_width=1 if can_manage else 0,
            border_color=self.colors['accent'] if can_manage else "transparent"
        )
        card.pack(fill="x", pady=5)
        
        # Make clickable if can manage
        if can_manage:
            card.bind("<Button-1>", lambda e, u=user: self.select_user(u))
            card.bind("<Enter>", lambda e: card.configure(fg_color=self.colors['card_hover']))
            card.bind("<Leave>", lambda e: card.configure(
                fg_color=self.colors['card_hover'] if (is_current or self.selected_user_id == user['id']) else "transparent"
            ))
        
        # Content frame
        content = ctk.CTkFrame(card, fg_color="transparent")
        content.pack(fill="x", padx=15, pady=12)
        content.bind("<Button-1>", lambda e, u=user: self.select_user(u) if can_manage else None)
        
        # Left side - name and username
        left = ctk.CTkFrame(content, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)
        left.bind("<Button-1>", lambda e, u=user: self.select_user(u) if can_manage else None)
        
        name_label = ctk.CTkLabel(
            left,
            text=user['full_name'],
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=self.colors['text'],
            anchor="w"
        )
        name_label.pack(fill="x")
        name_label.bind("<Button-1>", lambda e, u=user: self.select_user(u) if can_manage else None)
        
        username_label = ctk.CTkLabel(
            left,
            text=f"@{user['username']}",
            font=ctk.CTkFont(size=12),
            text_color=self.colors['text_secondary'],
            anchor="w"
        )
        username_label.pack(fill="x")
        username_label.bind("<Button-1>", lambda e, u=user: self.select_user(u) if can_manage else None)
        
        # Right side - role badge
        role_label = self.auth_manager.get_role_label(user['role'])
        role_colors = {
            'admin': '#e91e63',
            'manager': '#9c27b0',
            'apothikarios': '#2196f3',
            'technician': '#ff9800',
            'kls': '#4caf50'
        }
        badge_color = role_colors.get(user['role'], '#607d8b')
        
        role_badge = ctk.CTkLabel(
            content,
            text=role_label,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=badge_color,
            corner_radius=12,
            text_color="#ffffff",
            padx=12,
            pady=4
        )
        role_badge.pack(side="right")
        
        # Current user indicator
        if is_current:
            you_badge = ctk.CTkLabel(
                content,
                text="(εσύ)",
                font=ctk.CTkFont(size=11),
                text_color=self.colors['text_secondary']
            )
            you_badge.pack(side="right", padx=(0, 10))
        
        # Lock icon if can't manage
        if not can_manage:
            lock_label = ctk.CTkLabel(
                content,
                text=ICONS["lock"],
                font=ctk.CTkFont(size=14)
            )
            lock_label.pack(side="right", padx=(0, 5))
    
    def select_user(self, user: dict):
        """Select a user for editing"""
        self.selected_user_id = user['id']
        
        # Update form
        self.form_title.configure(text=f" Επεξεργασία: {user['full_name']}")
        
        self.username_entry.delete(0, "end")
        self.username_entry.insert(0, user['username'])
        self.username_entry.configure(state="disabled")  # Can't change username
        
        self.fullname_entry.delete(0, "end")
        self.fullname_entry.insert(0, user['full_name'])
        
        self.password_entry.delete(0, "end")
        
        # Set role
        role_label = self.role_reverse.get(user['role'], user['role'])
        self.role_var.set(role_label)
        
        # Show delete button (except for self)
        current_user = self.auth_manager.get_current_user()
        if current_user and user['id'] != current_user['id']:
            self.delete_btn.pack(fill="x", pady=(0, 10), after=self.save_btn)
        else:
            self.delete_btn.pack_forget()
        
        self.set_form_state(True)
        
        # Refresh list to show selection
        self.load_users()
    
    def new_user(self):
        """Prepare form for new user"""
        self.selected_user_id = None
        self.form_title.configure(text=" Νέος Χρήστης")
        
        self.username_entry.configure(state="normal")
        self.username_entry.delete(0, "end")
        self.fullname_entry.delete(0, "end")
        self.password_entry.delete(0, "end")
        self.role_var.set("")
        
        self.delete_btn.pack_forget()
        self.set_form_state(True)
        
        self.username_entry.focus()
    
    def clear_form(self):
        """Clear the form"""
        self.selected_user_id = None
        self.form_title.configure(text=" Επιλέξτε χρήστη")
        
        self.username_entry.configure(state="normal")
        self.username_entry.delete(0, "end")
        self.fullname_entry.delete(0, "end")
        self.password_entry.delete(0, "end")
        self.role_var.set("")
        
        self.delete_btn.pack_forget()
        self.set_form_state(False)
        
        self.load_users()
    
    def set_form_state(self, enabled: bool):
        """Enable or disable form fields"""
        state = "normal" if enabled else "disabled"
        self.fullname_entry.configure(state=state)
        self.password_entry.configure(state=state)
        self.role_combo.configure(state=state)
        self.save_btn.configure(state=state)
        self.cancel_btn.configure(state=state)
    
    def save_user(self):
        """Save user (create or update)"""
        username = self.username_entry.get().strip()
        full_name = self.fullname_entry.get().strip()
        password = self.password_entry.get()
        role_label = self.role_var.get()
        role = self.role_mapping.get(role_label, "")
        
        # Validate
        if not full_name:
            messagebox.showerror("Σφάλμα", "Εισάγετε ονοματεπώνυμο")
            return
        
        if not role:
            messagebox.showerror("Σφάλμα", "Επιλέξτε ρόλο")
            return
        
        if self.selected_user_id:
            # Update existing user
            success, message = self.auth_manager.update_user(
                self.selected_user_id,
                full_name=full_name,
                password=password if password else None,
                role=role
            )
        else:
            # Create new user
            if not username:
                messagebox.showerror("Σφάλμα", "Εισάγετε username")
                return
            if not password:
                messagebox.showerror("Σφάλμα", "Εισάγετε κωδικό για νέο χρήστη")
                return
            
            success, message = self.auth_manager.create_user(
                username=username,
                full_name=full_name,
                password=password,
                role=role
            )
        
        if success:
            messagebox.showinfo("Επιτυχία", message)
            self.clear_form()
        else:
            messagebox.showerror("Σφάλμα", message)
    
    def delete_user(self):
        """Delete selected user"""
        if not self.selected_user_id:
            return
        
        # Confirm
        confirm = messagebox.askyesno(
            "Επιβεβαίωση Διαγραφής",
            "Είστε σίγουροι ότι θέλετε να διαγράψετε αυτόν τον χρήστη;\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί."
        )
        
        if not confirm:
            return
        
        success, message = self.auth_manager.delete_user(self.selected_user_id)
        
        if success:
            messagebox.showinfo("Επιτυχία", message)
            self.clear_form()
        else:
            messagebox.showerror("Σφάλμα", message)
