// Sync Manager Module
// Handles offline queue and automatic sync

const SyncManager = {
    isOnline: navigator.onLine,
    isSyncing: false,
    lastSyncTime: null,
    syncInterval: null,

    // Operation types
    OPERATIONS: {
        CREATE_SERIAL: 'create_serial',
        UPDATE_SERIAL: 'update_serial',
        CREATE_CUSTOMER: 'create_customer',
        UPDATE_CUSTOMER: 'update_customer',
        CREATE_PRODUCT: 'create_product',
        UPDATE_PRODUCT: 'update_product',
        CREATE_QUOTATION: 'create_quotation',
        UPDATE_QUOTATION: 'update_quotation',
        DELETE_QUOTATION: 'delete_quotation',
    },

    // Initialize sync manager
    async init() {
        console.log('SyncManager: Initializing...');

        // Load last sync time
        this.lastSyncTime = localStorage.getItem('lastSyncTime');

        // Setup online/offline listeners
        window.addEventListener('online', () => this.handleOnline());
        window.addEventListener('offline', () => this.handleOffline());

        // Update initial status
        this.isOnline = navigator.onLine;
        this.updateStatusIndicator();

        // Start periodic sync check
        this.startPeriodicSync();

        // If online, try to sync pending
        if (this.isOnline) {
            setTimeout(() => this.syncPending(), 2000);
        }

        console.log('SyncManager: Initialized, online:', this.isOnline);
    },

    // Handle coming online
    async handleOnline() {
        console.log('SyncManager: Back online!');
        this.isOnline = true;
        this.updateStatusIndicator();

        Utils.showToast('Συνδεση αποκαταστάθηκε', 'success');

        // Auto-sync pending operations
        await this.syncPending();
    },

    // Handle going offline
    handleOffline() {
        console.log('SyncManager: Gone offline');
        this.isOnline = false;
        this.updateStatusIndicator();

        Utils.showToast('Εκτος συνδεσης - Οι αλλαγες θα συγχρονιστουν αργοτερα', 'warning');
    },

    // Queue an operation for sync
    async queueOperation(type, data, entityId = null) {
        const operation = {
            timestamp: Date.now(),
            type: type,
            data: data,
            entityId: entityId,
            retries: 0,
            created_at: new Date().toISOString()
        };

        await Database.addPending(operation);
        console.log('SyncManager: Queued operation:', type);

        // Update dashboard
        this.updatePendingCount();

        // If online, try to sync immediately
        if (this.isOnline && !this.isSyncing) {
            setTimeout(() => this.syncPending(), 500);
        }

        return operation;
    },

    // Sync all pending operations
    async syncPending() {
        if (!this.isOnline) {
            console.log('SyncManager: Offline, skipping sync');
            return { synced: 0, failed: 0 };
        }

        if (this.isSyncing) {
            console.log('SyncManager: Already syncing');
            return { synced: 0, failed: 0 };
        }

        this.isSyncing = true;
        let synced = 0;
        let failed = 0;

        try {
            const pending = await Database.getPending();

            if (!pending || pending.length === 0) {
                console.log('SyncManager: No pending operations');
                return { synced: 0, failed: 0 };
            }

            console.log('SyncManager: Syncing', pending.length, 'operations...');

            // Sort by timestamp (oldest first)
            pending.sort((a, b) => a.timestamp - b.timestamp);

            for (const operation of pending) {
                try {
                    await this.executeOperation(operation);
                    await Database.removePending(operation.timestamp);
                    synced++;
                    console.log('SyncManager: Synced:', operation.type);
                } catch (error) {
                    console.error('SyncManager: Failed to sync:', operation.type, error);
                    failed++;

                    // Increment retry count
                    operation.retries = (operation.retries || 0) + 1;

                    // If too many retries, remove from queue
                    if (operation.retries >= 5) {
                        console.log('SyncManager: Removing failed operation after 5 retries');
                        await Database.removePending(operation.timestamp);
                    }
                }
            }

            // Update last sync time
            this.lastSyncTime = new Date().toISOString();
            localStorage.setItem('lastSyncTime', this.lastSyncTime);

            // Create backup after successful sync
            if (synced > 0) {
                try {
                    await API.createBackup();
                    console.log('SyncManager: Backup created after sync');
                } catch (e) {
                    console.log('SyncManager: Backup skipped:', e.message);
                }
            }

            // Update UI
            this.updatePendingCount();
            this.updateStatusIndicator();

            if (synced > 0) {
                Utils.showToast(`Συγχρονισμος: ${synced} αλλαγες`, 'success');
            }

        } catch (error) {
            console.error('SyncManager: Sync error:', error);
        } finally {
            this.isSyncing = false;
        }

        return { synced, failed };
    },

    // Execute a single operation
    async executeOperation(operation) {
        const { type, data, entityId } = operation;

        switch (type) {
            case this.OPERATIONS.CREATE_SERIAL:
                return await API.createSerial(data);

            case this.OPERATIONS.UPDATE_SERIAL:
                return await API.updateSerial(entityId, data);

            case this.OPERATIONS.CREATE_CUSTOMER:
                return await API.createCustomer(data);

            case this.OPERATIONS.UPDATE_CUSTOMER:
                return await API.updateCustomer(entityId, data);

            case this.OPERATIONS.CREATE_PRODUCT:
                return await API.createProduct(data);

            case this.OPERATIONS.UPDATE_PRODUCT:
                return await API.updateProduct(entityId, data);

            case this.OPERATIONS.CREATE_QUOTATION:
                return await API.createQuotation(data);

            case this.OPERATIONS.UPDATE_QUOTATION:
                return await API.updateQuotation(entityId, data);

            case this.OPERATIONS.DELETE_QUOTATION:
                return await API.deleteQuotation(entityId);

            default:
                throw new Error('Unknown operation type: ' + type);
        }
    },

    // Start periodic sync (every 30 seconds)
    startPeriodicSync() {
        if (this.syncInterval) {
            clearInterval(this.syncInterval);
        }

        this.syncInterval = setInterval(async () => {
            if (this.isOnline && !this.isSyncing) {
                const pending = await Database.getPending();
                if (pending && pending.length > 0) {
                    await this.syncPending();
                }
            }
        }, 30000); // 30 seconds

        console.log('SyncManager: Periodic sync started');
    },

    // Update pending count on dashboard
    async updatePendingCount() {
        try {
            const pending = await Database.getPending();
            const count = pending ? pending.length : 0;

            const element = document.getElementById('dashPendingSync');
            if (element) {
                element.textContent = count;

                // Add visual indicator if pending
                const card = element.closest('.dashboard-card');
                if (card) {
                    if (count > 0) {
                        card.style.borderColor = '#ff9800';
                        card.style.borderWidth = '2px';
                    } else {
                        card.style.borderColor = '';
                        card.style.borderWidth = '';
                    }
                }
            }
        } catch (error) {
            console.error('SyncManager: Error updating pending count:', error);
        }
    },

    // Update status indicator in UI
    updateStatusIndicator() {
        // Update connection status in settings if visible
        const apiStatus = document.getElementById('settingsAPIStatus');
        if (apiStatus) {
            if (this.isOnline) {
                apiStatus.textContent = 'Συνδεδεμενο';
                apiStatus.style.color = '#4caf50';
            } else {
                apiStatus.textContent = 'Εκτος συνδεσης';
                apiStatus.style.color = '#f44336';
            }
        }

        // Update last sync in settings if visible
        const lastSync = document.getElementById('settingsLastSync');
        if (lastSync && this.lastSyncTime) {
            const syncDate = new Date(this.lastSyncTime);
            const now = new Date();
            const diffMinutes = Math.floor((now - syncDate) / 60000);

            if (diffMinutes < 1) {
                lastSync.textContent = 'Μολις τωρα';
            } else if (diffMinutes < 60) {
                lastSync.textContent = `Πριν ${diffMinutes} λεπτα`;
            } else {
                lastSync.textContent = Utils.formatDate(this.lastSyncTime);
            }
        }
    },

    // Get sync status
    async getStatus() {
        const pending = await Database.getPending();
        return {
            isOnline: this.isOnline,
            isSyncing: this.isSyncing,
            pendingCount: pending ? pending.length : 0,
            lastSyncTime: this.lastSyncTime
        };
    },

    // Manual sync trigger
    async manualSync() {
        if (!this.isOnline) {
            Utils.showToast('Δεν υπαρχει συνδεση', 'error');
            return;
        }

        Utils.showLoading();

        try {
            // First sync pending operations
            const result = await this.syncPending();

            // Then refresh all data from server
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

            // Update last sync time
            this.lastSyncTime = new Date().toISOString();
            localStorage.setItem('lastSyncTime', this.lastSyncTime);

            this.updateStatusIndicator();
            this.updatePendingCount();

            Utils.showToast('Συγχρονισμος ολοκληρωθηκε!', 'success');

        } catch (error) {
            console.error('SyncManager: Manual sync error:', error);
            Utils.showToast('Σφαλμα συγχρονισμου', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Clear all pending (use with caution)
    async clearPending() {
        const confirmed = confirm('Διαγραφη ολων των εκκρεμων αλλαγων;\n\nΑυτη η ενεργεια δεν μπορει να αναιρεθει!');
        if (!confirmed) return;

        await Database.clearPending();
        this.updatePendingCount();
        Utils.showToast('Εκκρεμεις αλλαγες διαγραφηκαν', 'info');
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SyncManager;
}
