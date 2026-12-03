// Dashboard Screen Module - Functional Cards

const Dashboard = {

    async init() {
        console.log('Dashboard: Initializing...');
        await this.loadStats();
        this.startAutoRefresh();
    },

    // Load statistics for dashboard cards
    async loadStats() {
        try {
            // Get pending sync count
            const pending = await Database.getPending();
            const pendingCount = pending ? pending.length : 0;

            // Get customers count
            const customers = await Database.getCustomers();
            const customersCount = customers ? customers.length : 0;

            // Get active quotations
            const activeQuotations = await this.getActiveQuotations();

            // Get unread messages count from API
            const unreadMessages = await this.getUnreadMessagesCount();

            // Update dashboard cards
            this.updateCards({
                pendingSync: pendingCount,
                customers: customersCount,
                activeQuotations: activeQuotations.length,
                unreadMessages: unreadMessages
            });

        } catch (error) {
            console.error('Dashboard: Error loading stats:', error);
        }
    },

    updateCards(data) {
        const el = (id) => document.getElementById(id);
        if (el('dashPendingSync')) el('dashPendingSync').textContent = data.pendingSync || 0;
        if (el('dashCustomers')) el('dashCustomers').textContent = data.customers || 0;
        if (el('dashActiveQuotations')) el('dashActiveQuotations').textContent = data.activeQuotations || 0;
        if (el('dashUnreadMessages')) el('dashUnreadMessages').textContent = data.unreadMessages || 0;
    },

    async getActiveQuotations() {
        try {
            const allQuotations = await Database.getQuotations();
            return allQuotations.filter(q => q.status === 'active' || q.status === 'Active');
        } catch (error) {
            return [];
        }
    },

    async getUnreadMessagesCount() {
        try {
            const currentUser = Auth.getUser();
            const userId = currentUser?.id || '';
            const response = await fetch(`${Config.API_BASE}/api/messages/unread-count?user_id=${userId}`);
            if (!response.ok) return 0;
            const data = await response.json();
            return data.unread_count || 0;
        } catch (error) {
            return 0;
        }
    },

    // =========================================================================
    // CARD CLICK HANDLERS
    // =========================================================================

    async showPendingSync() {
        Utils.vibrate(50);
        const pending = await Database.getPending();

        const modal = document.createElement('div');
        modal.id = 'pendingSyncModal';
        modal.style.cssText = `
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background: rgba(0,0,0,0.9); z-index: 10000;
            display: flex; align-items: center; justify-content: center; padding: 20px;
        `;

        modal.innerHTML = `
            <div style="background: #132f4c; border-radius: 16px; width: 100%; max-width: 500px;
                        max-height: 80vh; overflow: hidden; display: flex; flex-direction: column;">
                <div style="padding: 20px; background: linear-gradient(135deg, #ff9800 0%, #f57c00 100%);
                            display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <h3 style="color: #fff; margin: 0; font-size: 18px;">Αναμένουν Συγχρονισμό</h3>
                        <div style="color: rgba(255,255,255,0.8); font-size: 13px;">${pending?.length || 0} εγγραφές</div>
                    </div>
                    <button onclick="document.getElementById('pendingSyncModal').remove()" style="
                        background: rgba(255,255,255,0.2); border: none; color: #fff;
                        font-size: 20px; padding: 5px 10px; border-radius: 6px; cursor: pointer;"></button>
                </div>
                <div style="padding: 15px; overflow-y: auto; flex: 1;">
                    ${(!pending || pending.length === 0) ? `
                        <div style="text-align: center; padding: 40px 20px; color: #4caf50;">
                            <div style="font-size: 48px; margin-bottom: 15px;"></div>
                            <div style="font-size: 16px;">Όλα συγχρονισμένα!</div>
                        </div>
                    ` : pending.map(item => `
                        <div style="background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.1);
                                    border-radius: 8px; padding: 12px; margin-bottom: 10px;">
                            <div style="color: #ff9800; font-weight: 600;">${item.type || 'Unknown'}</div>
                            <div style="color: #b0bec5; font-size: 13px;">
                                ${item.data?.serial_number || item.data?.name || '-'}
                            </div>
                        </div>
                    `).join('')}
                </div>
                <div style="padding: 15px; border-top: 1px solid rgba(255,255,255,0.1);">
                    <button onclick="Dashboard.triggerSync()" style="
                        width: 100%; padding: 14px; background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                        border: none; color: #fff; border-radius: 8px; font-size: 15px; font-weight: 600; cursor: pointer;">
                        Συγχρονισμός Τώρα
                    </button>
                </div>
            </div>
        `;

        modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
        document.body.appendChild(modal);
    },

    async triggerSync() {
        document.getElementById('pendingSyncModal')?.remove();
        if (typeof SyncManager !== 'undefined') {
            await SyncManager.manualSync();
            await this.loadStats();
        }
    },

    async showActiveQuotations() {
        Utils.vibrate(50);
        await Navigation.showScreen('quotations');
    },

    // Navigate to Messages tab
    showUnreadMessages() {
        Utils.vibrate(50);
        Navigation.showScreen('messages');
    },

    // =========================================================================
    // REFRESH
    // =========================================================================

    async refresh() {
        if (!Utils.isOnline()) {
            Utils.showToast('Χωρίς σύνδεση', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            const [products, customers, serials, quotations] = await Promise.all([
                API.getProducts(),
                API.getCustomers(),
                API.getSerials(),
                API.getQuotations(),
            ]);

            await Promise.all([
                Database.saveProducts(products),
                Database.saveCustomers(customers),
                Database.saveSerials(serials),
                Database.saveQuotations(quotations),
            ]);

            await this.loadStats();
            Utils.showToast('Ενημερώθηκε!', 'success');

        } catch (error) {
            console.error('Dashboard: Refresh error:', error);
            Utils.showToast('Σφάλμα', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    startAutoRefresh() {
        setInterval(() => this.loadStats(), Config.SYNC_INTERVAL);
    },

    chartsVisible: false,
    
    async toggleCharts() {
        const container = document.getElementById('dashboardChartsContainer');
        if (!container) return;
        
        this.chartsVisible = !this.chartsVisible;
        
        if (this.chartsVisible) {
            container.style.display = 'block';
            if (window.dashboardCharts) {
                await dashboardCharts.init(container);
            }
        } else {
            container.style.display = 'none';
            if (window.dashboardCharts) {
                dashboardCharts.destroy();
            }
        }
    },

    async show() {
        await this.loadStats();
        if (Utils.isOnline()) {
            this.refresh().catch(err => console.warn('Background refresh failed:', err));
        }
    },

    hide() {}
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = Dashboard;
}
