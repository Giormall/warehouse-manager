// User Management Module
// Handles user CRUD operations for admin/manager

const Users = {
    // Cached users list
    users: [],

    // Check if current user can access user management
    canAccess() {
        return Auth.hasPermission('users.view');
    },

    // Load and display users list
    async loadUsers() {
        if (!this.canAccess()) {
            console.warn('Users: Access denied');
            return;
        }

        try {
            const response = await fetch(
                `${Config.API_BASE}/api/users?token=${Auth.getToken()}`
            );
            
            if (!response.ok) throw new Error('Failed to load users');
            
            const data = await response.json();
            this.users = data.users || [];
            
            console.log('Users: Loaded', this.users.length, 'users');
            return this.users;
            
        } catch (error) {
            console.error('Users: Load error:', error);
            Utils.showToast('Σφάλμα φόρτωσης χρηστών', 'error');
            return [];
        }
    },

    // Show user management modal
    async showManagementModal() {
        if (!this.canAccess()) {
            Utils.showToast('Δεν έχετε πρόσβαση', 'error');
            return;
        }

        Utils.showLoading();
        await this.loadUsers();
        Utils.hideLoading();

        // Create modal
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.id = 'usersModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.9);
            z-index: 10000;
            display: flex;
            flex-direction: column;
        `;

        modal.innerHTML = `
            <!-- Header -->
            <div style="
                padding: 20px;
                background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <h2 style="color: #fff; margin: 0; font-size: 20px;">Διαχείριση Χρηστών</h2>
                    <div style="color: rgba(255,255,255,0.8); font-size: 14px; margin-top: 4px;">
                        ${this.users.length} χρήστες
                    </div>
                </div>
                <button onclick="Users.closeModal()" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 24px;
                    padding: 8px 14px;
                    border-radius: 8px;
                    cursor: pointer;
                "></button>
            </div>

            <!-- Add User Button -->
            <div style="padding: 15px; background: rgba(19, 47, 76, 0.95);">
                <button onclick="Users.showCreateModal()" style="
                    width: 100%;
                    padding: 14px;
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    border: none;
                    color: #fff;
                    border-radius: 8px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                ">+ Νέος Χρήστης</button>
            </div>

            <!-- Users List -->
            <div id="usersList" style="
                flex: 1;
                overflow-y: auto;
                padding: 15px;
                background: var(--primary-bg);
            ">
                ${this.renderUsersList()}
            </div>
        `;

        document.body.appendChild(modal);
    },

    // Render users list HTML
    renderUsersList() {
        if (this.users.length === 0) {
            return `
                <div style="text-align: center; padding: 40px; color: #b0bec5;">
                    Δεν υπάρχουν χρήστες
                </div>
            `;
        }

        return this.users.map(user => {
            const canManage = Auth.canManageRole(user.role);
            const isSelf = Auth.getUser()?.id === user.id;
            
            return `
                <div style="
                    background: rgba(19, 47, 76, 0.85);
                    border-radius: 12px;
                    padding: 16px;
                    margin-bottom: 12px;
                    border: 1px solid rgba(30, 58, 95, 0.8);
                ">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                        <div>
                            <div style="color: #fff; font-size: 17px; font-weight: 600;">
                                ${Utils.escapeHtml(user.full_name)}
                                ${isSelf ? '<span style="color: #4caf50; font-size: 12px;"> (Εσείς)</span>' : ''}
                            </div>
                            <div style="color: #b0bec5; font-size: 14px; margin-top: 4px;">
                                @${Utils.escapeHtml(user.username)}
                            </div>
                            <div style="
                                display: inline-block;
                                margin-top: 8px;
                                padding: 4px 10px;
                                background: ${this.getRoleColor(user.role)};
                                border-radius: 12px;
                                font-size: 12px;
                                color: #fff;
                            ">
                                ${Auth.ROLES[user.role] || user.role}
                            </div>
                        </div>
                        
                        ${canManage || isSelf ? `
                            <div style="display: flex; gap: 8px;">
                                <button onclick="Users.showEditModal(${user.id})" style="
                                    background: rgba(25, 118, 210, 0.3);
                                    border: 1px solid rgba(25, 118, 210, 0.5);
                                    color: #42a5f5;
                                    padding: 8px 12px;
                                    border-radius: 6px;
                                    cursor: pointer;
                                    font-size: 14px;
                                ">Επεξεργασία</button>
                                
                                ${canManage && !isSelf ? `
                                    <button onclick="Users.confirmDelete(${user.id}, '${Utils.escapeHtml(user.full_name)}')" style="
                                        background: rgba(244, 67, 54, 0.3);
                                        border: 1px solid rgba(244, 67, 54, 0.5);
                                        color: #ff6b6b;
                                        padding: 8px 12px;
                                        border-radius: 6px;
                                        cursor: pointer;
                                        font-size: 14px;
                                    ">Διαγραφή</button>
                                ` : ''}
                            </div>
                        ` : ''}
                    </div>
                </div>
            `;
        }).join('');
    },

    // Get color for role badge
    getRoleColor(role) {
        const colors = {
            'admin': '#e91e63',
            'manager': '#9c27b0',
            'apothikarios': '#2196f3',
            'technician': '#4caf50',
            'kls': '#ff9800'
        };
        return colors[role] || '#607d8b';
    },

    // Show create user modal
    showCreateModal() {
        const currentRole = Auth.getRole();
        
        // Get available roles based on current user
        let availableRoles = [];
        if (currentRole === 'admin') {
            availableRoles = ['admin', 'manager', 'apothikarios', 'technician', 'kls'];
        } else if (currentRole === 'manager') {
            availableRoles = ['apothikarios', 'technician', 'kls'];
        }

        const formModal = document.createElement('div');
        formModal.className = 'modal-overlay';
        formModal.id = 'userFormModal';
        formModal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.95);
            z-index: 10001;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        `;

        formModal.innerHTML = `
            <div style="
                background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
                border-radius: 16px;
                width: 100%;
                max-width: 400px;
                overflow: hidden;
            ">
                <!-- Header -->
                <div style="
                    padding: 20px;
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                ">
                    <h3 style="color: #fff; margin: 0;">Νέος Χρήστης</h3>
                    <button onclick="Users.closeFormModal()" style="
                        background: rgba(255,255,255,0.2);
                        border: none;
                        color: #fff;
                        font-size: 20px;
                        padding: 5px 10px;
                        border-radius: 6px;
                        cursor: pointer;
                    "></button>
                </div>

                <!-- Form -->
                <div style="padding: 20px;">
                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Username *
                        </label>
                        <input type="text" id="userFormUsername" placeholder="πχ. giannis" style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Ονοματεπώνυμο *
                        </label>
                        <input type="text" id="userFormFullName" placeholder="πχ. Γιάννης Παπαδόπουλος" style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Κωδικός *
                        </label>
                        <input type="password" id="userFormPassword" placeholder="Εισάγετε κωδικό" style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    <div style="margin-bottom: 20px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Ρόλος *
                        </label>
                        <select id="userFormRole" style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                            ${availableRoles.map(r => `
                                <option value="${r}">${Auth.ROLES[r]}</option>
                            `).join('')}
                        </select>
                    </div>

                    <div id="userFormError" style="
                        display: none;
                        padding: 12px;
                        background: rgba(244, 67, 54, 0.2);
                        border: 1px solid rgba(244, 67, 54, 0.5);
                        border-radius: 8px;
                        color: #ff6b6b;
                        margin-bottom: 16px;
                        font-size: 14px;
                    "></div>

                    <button onclick="Users.createUser()" style="
                        width: 100%;
                        padding: 14px;
                        background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                        border: none;
                        color: #fff;
                        border-radius: 8px;
                        font-size: 16px;
                        font-weight: 600;
                        cursor: pointer;
                    ">Δημιουργία</button>
                </div>
            </div>
        `;

        document.body.appendChild(formModal);
        document.getElementById('userFormUsername').focus();
    },

    // Show edit user modal
    async showEditModal(userId) {
        const user = this.users.find(u => u.id === userId);
        if (!user) return;

        const isSelf = Auth.getUser()?.id === userId;
        const canManage = Auth.canManageRole(user.role);
        const currentRole = Auth.getRole();
        
        // Get available roles
        let availableRoles = [];
        if (currentRole === 'admin') {
            availableRoles = ['admin', 'manager', 'apothikarios', 'technician', 'kls'];
        } else if (currentRole === 'manager') {
            availableRoles = ['apothikarios', 'technician', 'kls'];
        }

        const formModal = document.createElement('div');
        formModal.className = 'modal-overlay';
        formModal.id = 'userFormModal';
        formModal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.95);
            z-index: 10001;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        `;

        formModal.innerHTML = `
            <div style="
                background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
                border-radius: 16px;
                width: 100%;
                max-width: 400px;
                overflow: hidden;
            ">
                <!-- Header -->
                <div style="
                    padding: 20px;
                    background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                ">
                    <h3 style="color: #fff; margin: 0;">Επεξεργασία Χρήστη</h3>
                    <button onclick="Users.closeFormModal()" style="
                        background: rgba(255,255,255,0.2);
                        border: none;
                        color: #fff;
                        font-size: 20px;
                        padding: 5px 10px;
                        border-radius: 6px;
                        cursor: pointer;
                    "></button>
                </div>

                <!-- Form -->
                <div style="padding: 20px;">
                    <input type="hidden" id="userFormId" value="${userId}">
                    
                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Username
                        </label>
                        <input type="text" value="${Utils.escapeHtml(user.username)}" disabled style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.05);
                            border: 1px solid rgba(255,255,255,0.1);
                            border-radius: 8px;
                            color: #888;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Ονοματεπώνυμο *
                        </label>
                        <input type="text" id="userFormFullName" value="${Utils.escapeHtml(user.full_name)}" style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    <div style="margin-bottom: 16px;">
                        <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                            Νέος Κωδικός (αφήστε κενό για να μείνει ο ίδιος)
                        </label>
                        <input type="password" id="userFormPassword" placeholder="Νέος κωδικός..." style="
                            width: 100%;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            border-radius: 8px;
                            color: #fff;
                            font-size: 16px;
                            box-sizing: border-box;
                        ">
                    </div>

                    ${canManage && !isSelf ? `
                        <div style="margin-bottom: 20px;">
                            <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                                Ρόλος *
                            </label>
                            <select id="userFormRole" style="
                                width: 100%;
                                padding: 12px;
                                background: rgba(255,255,255,0.1);
                                border: 1px solid rgba(255,255,255,0.2);
                                border-radius: 8px;
                                color: #fff;
                                font-size: 16px;
                                box-sizing: border-box;
                            ">
                                ${availableRoles.map(r => `
                                    <option value="${r}" ${user.role === r ? 'selected' : ''}>${Auth.ROLES[r]}</option>
                                `).join('')}
                            </select>
                        </div>
                    ` : `
                        <div style="margin-bottom: 20px;">
                            <label style="color: #b0bec5; font-size: 13px; display: block; margin-bottom: 6px;">
                                Ρόλος
                            </label>
                            <div style="
                                padding: 12px;
                                background: rgba(255,255,255,0.05);
                                border: 1px solid rgba(255,255,255,0.1);
                                border-radius: 8px;
                                color: #888;
                            ">${Auth.ROLES[user.role]}</div>
                            <input type="hidden" id="userFormRole" value="${user.role}">
                        </div>
                    `}

                    <div id="userFormError" style="
                        display: none;
                        padding: 12px;
                        background: rgba(244, 67, 54, 0.2);
                        border: 1px solid rgba(244, 67, 54, 0.5);
                        border-radius: 8px;
                        color: #ff6b6b;
                        margin-bottom: 16px;
                        font-size: 14px;
                    "></div>

                    <button onclick="Users.updateUser()" style="
                        width: 100%;
                        padding: 14px;
                        background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                        border: none;
                        color: #fff;
                        border-radius: 8px;
                        font-size: 16px;
                        font-weight: 600;
                        cursor: pointer;
                    ">Αποθήκευση</button>
                </div>
            </div>
        `;

        document.body.appendChild(formModal);
    },

    // Create new user
    async createUser() {
        const username = document.getElementById('userFormUsername').value.trim();
        const fullName = document.getElementById('userFormFullName').value.trim();
        const password = document.getElementById('userFormPassword').value;
        const role = document.getElementById('userFormRole').value;
        const errorDiv = document.getElementById('userFormError');

        // Validate
        if (!username || !fullName || !password || !role) {
            errorDiv.textContent = 'Συμπληρώστε όλα τα πεδία';
            errorDiv.style.display = 'block';
            return;
        }

        if (username.length < 3) {
            errorDiv.textContent = 'Το username πρέπει να είναι τουλάχιστον 3 χαρακτήρες';
            errorDiv.style.display = 'block';
            return;
        }

        if (password.length < 4) {
            errorDiv.textContent = 'Ο κωδικός πρέπει να είναι τουλάχιστον 4 χαρακτήρες';
            errorDiv.style.display = 'block';
            return;
        }

        try {
            const response = await fetch(`${Config.API_BASE}/api/users?token=${Auth.getToken()}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, full_name: fullName, password, role })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || 'Failed to create user');
            }

            Utils.showToast('Ο χρήστης δημιουργήθηκε', 'success');
            this.closeFormModal();
            
            // Refresh list
            await this.loadUsers();
            document.getElementById('usersList').innerHTML = this.renderUsersList();

        } catch (error) {
            console.error('Create user error:', error);
            errorDiv.textContent = error.message;
            errorDiv.style.display = 'block';
        }
    },

    // Update existing user
    async updateUser() {
        const userId = document.getElementById('userFormId').value;
        const fullName = document.getElementById('userFormFullName').value.trim();
        const password = document.getElementById('userFormPassword').value;
        const roleEl = document.getElementById('userFormRole');
        const role = roleEl ? roleEl.value : null;
        const errorDiv = document.getElementById('userFormError');

        // Validate
        if (!fullName) {
            errorDiv.textContent = 'Το ονοματεπώνυμο είναι υποχρεωτικό';
            errorDiv.style.display = 'block';
            return;
        }

        const updateData = { full_name: fullName };
        if (password) updateData.password = password;
        if (role) updateData.role = role;

        try {
            const response = await fetch(
                `${Config.API_BASE}/api/users/${userId}?token=${Auth.getToken()}`,
                {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(updateData)
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || 'Failed to update user');
            }

            // If updated self, update local data
            if (parseInt(userId) === Auth.getUser()?.id) {
                const user = Auth.getUser();
                user.full_name = fullName;
                localStorage.setItem('wms_user', JSON.stringify(user));
                Auth.currentUser = user;
                Login.updateUserInfo();
            }

            Utils.showToast('Οι αλλαγές αποθηκεύτηκαν', 'success');
            this.closeFormModal();
            
            // Refresh list
            await this.loadUsers();
            document.getElementById('usersList').innerHTML = this.renderUsersList();

        } catch (error) {
            console.error('Update user error:', error);
            errorDiv.textContent = error.message;
            errorDiv.style.display = 'block';
        }
    },

    // Confirm delete user
    confirmDelete(userId, userName) {
        if (confirm(`Είστε σίγουροι ότι θέλετε να διαγράψετε τον χρήστη "${userName}";`)) {
            this.deleteUser(userId);
        }
    },

    // Delete user
    async deleteUser(userId) {
        try {
            const response = await fetch(
                `${Config.API_BASE}/api/users/${userId}?token=${Auth.getToken()}`,
                { method: 'DELETE' }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || 'Failed to delete user');
            }

            Utils.showToast('Ο χρήστης διαγράφηκε', 'success');
            
            // Refresh list
            await this.loadUsers();
            document.getElementById('usersList').innerHTML = this.renderUsersList();
            
            // Update count
            const countEl = document.querySelector('#usersModal h2 + div');
            if (countEl) countEl.textContent = `${this.users.length} χρήστες`;

        } catch (error) {
            console.error('Delete user error:', error);
            Utils.showToast(error.message, 'error');
        }
    },

    // Close main modal
    closeModal() {
        const modal = document.getElementById('usersModal');
        if (modal) modal.remove();
    },

    // Close form modal
    closeFormModal() {
        const modal = document.getElementById('userFormModal');
        if (modal) modal.remove();
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Users;
}
