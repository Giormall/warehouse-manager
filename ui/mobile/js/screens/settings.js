// Settings Screen Module - Updated with Auth
// User profile, user management, storage stats, sync status

const Settings = {

    // Initialize settings screen
    async init() {
        console.log('Settings: Initializing...');
    },

    // Load settings data (called when screen is shown)
    async loadSettings() {
        console.log('Settings: Loading...');
        
        // Update user profile
        this.updateUserProfile();
        
        // Show/hide user management based on role
        this.updateUserManagementVisibility();
        
        // Update theme selector
        this.updateThemeSelector();
        
        // Update storage stats
        await this.updateStorageStats();
        
        // Update sync status
        await this.updateSyncStatus();
        
        // Check API status
        this.checkAPIStatus();
    },

    // Update theme selector to match current theme
    updateThemeSelector() {
        const themeSelect = document.getElementById('themeSelect');
        if (themeSelect && window.themeManager) {
            themeSelect.value = themeManager.getTheme();
        }
    },

    // Update user profile section
    updateUserProfile() {
        const user = Auth.getUser();
        if (!user) return;
        
        // Update profile info
        const nameEl = document.getElementById('settingsUserName');
        if (nameEl) nameEl.textContent = user.full_name || '-';
        
        const usernameEl = document.getElementById('settingsUsername');
        if (usernameEl) usernameEl.textContent = '@' + (user.username || '-');
        
        const roleEl = document.getElementById('settingsUserRole');
        if (roleEl) roleEl.textContent = Auth.getRoleLabel() || '-';
    },

    // Show/hide user management button based on role
    updateUserManagementVisibility() {
        const userMgmtSection = document.getElementById('settingsUserManagement');
        if (userMgmtSection) {
            if (Auth.hasPermission('users.view')) {
                userMgmtSection.style.display = 'block';
            } else {
                userMgmtSection.style.display = 'none';
            }
        }
    },

    // Update storage statistics
    async updateStorageStats() {
        try {
            // Get counts from database
            const customersEl = document.getElementById('settingsCustomers');
            const productsEl = document.getElementById('settingsProducts');
            const serialsEl = document.getElementById('settingsSerials');
            const quotationsEl = document.getElementById('settingsQuotations');
            
            if (typeof Database !== 'undefined') {
                const customers = await Database.getCustomers();
                const products = await Database.getProducts();
                const serials = await Database.getSerials();
                const quotations = await Database.getQuotations();
                
                if (customersEl) customersEl.textContent = customers?.length || 0;
                if (productsEl) productsEl.textContent = products?.length || 0;
                if (serialsEl) serialsEl.textContent = serials?.length || 0;
                if (quotationsEl) quotationsEl.textContent = quotations?.length || 0;
            }
        } catch (error) {
            console.error('Settings: Error updating storage stats:', error);
        }
    },

    // Update sync status
    async updateSyncStatus() {
        // Use SyncManager if available
        if (typeof SyncManager !== 'undefined') {
            SyncManager.updateStatusIndicator();
            await SyncManager.updatePendingCount();
            return;
        }

        // Fallback to old method
        const lastSync = localStorage.getItem('lastSyncTime');
        const lastSyncEl = document.getElementById('settingsLastSync');

        if (lastSyncEl) {
            if (lastSync) {
                const syncDate = new Date(lastSync);
                const now = new Date();
                const diffMinutes = Math.floor((now - syncDate) / 60000);

                if (diffMinutes < 1) {
                    lastSyncEl.textContent = 'Μολις τωρα';
                } else if (diffMinutes < 60) {
                    lastSyncEl.textContent = `Πριν ${diffMinutes} λεπτα`;
                } else {
                    lastSyncEl.textContent = Utils.formatDate ? Utils.formatDate(lastSync) : lastSync;
                }
            } else {
                lastSyncEl.textContent = 'Ποτε';
            }
        }

        // Pending changes
        const pendingEl = document.getElementById('settingsPending');
        if (pendingEl && typeof Database !== 'undefined') {
            try {
                const pending = await Database.getPending();
                pendingEl.textContent = pending?.length || 0;
            } catch (e) {
                pendingEl.textContent = '0';
            }
        }
    },

    // Check API status
    async checkAPIStatus() {
        const statusEl = document.getElementById('settingsAPIStatus');
        if (!statusEl) return;
        
        try {
            const response = await fetch(`${Config.API_BASE}/api/health`);
            if (response.ok) {
                statusEl.textContent = 'Online';
                statusEl.style.color = '#4caf50';
            } else {
                statusEl.textContent = 'Error';
                statusEl.style.color = '#f44336';
            }
        } catch (error) {
            statusEl.textContent = 'Offline';
            statusEl.style.color = '#ff9800';
        }
    },

    // Show edit profile modal
    showEditProfile() {
        const user = Auth.getUser();
        if (!user) return;
        
        Utils.vibrate(50);

        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.id = 'editProfileModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.95);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        `;

        modal.innerHTML = `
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
                    <h3 style="color: #fff; margin: 0;">Επεξεργασία Προφίλ</h3>
                    <button onclick="Settings.closeEditProfile()" style="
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
                            Ονοματεπώνυμο
                        </label>
                        <input type="text" id="editProfileName" value="${Utils.escapeHtml(user.full_name)}" style="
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
                            Ρόλος
                        </label>
                        <div style="
                            padding: 12px;
                            background: rgba(255,255,255,0.05);
                            border: 1px solid rgba(255,255,255,0.1);
                            border-radius: 8px;
                            color: #888;
                        ">${Auth.getRoleLabel()}</div>
                    </div>

                    <div style="
                        border-top: 1px solid rgba(255,255,255,0.1);
                        padding-top: 16px;
                        margin-top: 16px;
                    ">
                        <div style="color: #b0bec5; font-size: 13px; margin-bottom: 12px;">Αλλαγή Κωδικού</div>
                        
                        <div style="margin-bottom: 12px;">
                            <input type="password" id="editProfileOldPassword" placeholder="Τρέχων κωδικός" style="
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
                        
                        <div style="margin-bottom: 12px;">
                            <input type="password" id="editProfileNewPassword" placeholder="Νέος κωδικός" style="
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
                    </div>

                    <div id="editProfileError" style="
                        display: none;
                        padding: 12px;
                        background: rgba(244, 67, 54, 0.2);
                        border: 1px solid rgba(244, 67, 54, 0.5);
                        border-radius: 8px;
                        color: #ff6b6b;
                        margin-bottom: 16px;
                        font-size: 14px;
                    "></div>

                    <button onclick="Settings.saveProfile()" style="
                        width: 100%;
                        padding: 14px;
                        background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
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

        document.body.appendChild(modal);
    },

    // Close edit profile modal
    closeEditProfile() {
        const modal = document.getElementById('editProfileModal');
        if (modal) modal.remove();
    },

    // Save profile changes
    async saveProfile() {
        const user = Auth.getUser();
        if (!user) return;

        const newName = document.getElementById('editProfileName').value.trim();
        const oldPassword = document.getElementById('editProfileOldPassword').value;
        const newPassword = document.getElementById('editProfileNewPassword').value;
        const errorDiv = document.getElementById('editProfileError');

        if (!newName) {
            errorDiv.textContent = 'Το ονοματεπώνυμο είναι υποχρεωτικό';
            errorDiv.style.display = 'block';
            return;
        }

        try {
            // Update name
            if (newName !== user.full_name) {
                const response = await fetch(
                    `${Config.API_BASE}/api/users/${user.id}?token=${Auth.getToken()}`,
                    {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ full_name: newName })
                    }
                );

                if (!response.ok) {
                    const data = await response.json();
                    throw new Error(data.detail || 'Failed to update name');
                }

                // Update local user data
                user.full_name = newName;
                localStorage.setItem('wms_user', JSON.stringify(user));
                Auth.currentUser = user;
            }

            // Change password if provided
            if (oldPassword && newPassword) {
                const response = await fetch(
                    `${Config.API_BASE}/api/users/${user.id}/password?token=${Auth.getToken()}`,
                    {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ 
                            old_password: oldPassword, 
                            new_password: newPassword 
                        })
                    }
                );

                if (!response.ok) {
                    const data = await response.json();
                    throw new Error(data.detail || 'Failed to change password');
                }
            }

            Utils.showToast('Οι αλλαγές αποθηκεύτηκαν', 'success');
            this.closeEditProfile();
            this.updateUserProfile();

        } catch (error) {
            console.error('Save profile error:', error);
            errorDiv.textContent = error.message;
            errorDiv.style.display = 'block';
        }
    },

    // Logout
    async logout() {
        Utils.vibrate(50);

        if (!confirm('Είστε σίγουροι ότι θέλετε να αποσυνδεθείτε;')) {
            return;
        }

        Utils.showLoading();

        try {
            await Auth.logout();
            Utils.showToast('Αποσύνδεση επιτυχής', 'success');
            
            // Show login screen
            Login.show();
            
        } catch (error) {
            console.error('Logout error:', error);
            Utils.showToast('Σφάλμα αποσύνδεσης', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Sync now - use SyncManager
    async syncNow() {
        // Use SyncManager if available
        if (typeof SyncManager !== 'undefined') {
            await SyncManager.manualSync();
            await this.updateStorageStats();
            return;
        }

        // Fallback to old method
        if (!Utils.isOnline()) {
            Utils.showToast('Χωρις συνδεση', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            const [productsRes, customersRes] = await Promise.all([
                fetch(`${Config.API_BASE}/api/products`),
                fetch(`${Config.API_BASE}/api/customers`)
            ]);

            if (productsRes.ok && customersRes.ok) {
                const productsData = await productsRes.json();
                const customersData = await customersRes.json();

                await Database.saveProducts(productsData.products || []);
                await Database.saveCustomers(customersData.customers || []);

                localStorage.setItem('lastSyncTime', new Date().toISOString());

                await this.updateStorageStats();
                await this.updateSyncStatus();

                Utils.showToast('Συγχρονισμος ολοκληρωθηκε', 'success');
            } else {
                throw new Error('Failed to fetch data');
            }

        } catch (error) {
            console.error('Settings: Sync error:', error);
            Utils.showToast('Σφαλμα συγχρονισμου', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Clear cache
    async clearCache() {
        Utils.vibrate(50);

        if (!confirm('Αυτό θα διαγράψει όλα τα τοπικά δεδομένα. Συνέχεια;')) {
            return;
        }

        Utils.showLoading();

        try {
            // Clear IndexedDB
            await Database.clear();

            // Keep auth token
            const token = localStorage.getItem('wms_token');
            const user = localStorage.getItem('wms_user');

            localStorage.clear();

            // Restore auth
            if (token) localStorage.setItem('wms_token', token);
            if (user) localStorage.setItem('wms_user', user);

            Utils.showToast('Η cache καθαρίστηκε', 'success');

            // Refresh page
            setTimeout(() => window.location.reload(), 1500);

        } catch (error) {
            console.error('Settings: Clear cache error:', error);
            Utils.showToast('Σφάλμα καθαρισμού cache', 'error');
        } finally {
            Utils.hideLoading();
        }
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Settings;
}
