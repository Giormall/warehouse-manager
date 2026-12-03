// API Module
// Handles all server communication
// Similar to API calls in desktop app

const API = {

    // Make API call with timeout
    async call(endpoint, options = {}) {
        const url = `${Config.API_BASE}${endpoint}`;
        const timeout = options.timeout || 10000; // 10 second default timeout

        try {
            // Create abort controller for timeout
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), timeout);

            const response = await fetch(url, {
                ...options,
                signal: controller.signal,
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers,
                },
            });

            clearTimeout(timeoutId);

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();

        } catch (error) {
            // Handle timeout
            if (error.name === 'AbortError') {
                console.error(`API Timeout (${endpoint}): Request took longer than ${timeout}ms`);
                throw new Error('TIMEOUT: Ο server δεν απαντά. Ελέγξτε ότι τρέχει.');
            }

            console.error(`API Error (${endpoint}):`, error);

            // If offline and not GET, queue for later
            if (!navigator.onLine && options.method !== 'GET') {
                await this.queueOfflineRequest(endpoint, options);
                throw new Error('OFFLINE_QUEUED');
            }

            throw error;
        }
    },

    // Queue offline requests
    async queueOfflineRequest(endpoint, options) {
        const request = {
            endpoint,
            options,
            timestamp: Date.now(),
        };

        await Database.addPending(request);
        console.log('[UP] Queued for sync:', endpoint);
    },

    // Sync pending requests
    async syncPending() {
        if (!navigator.onLine) return 0;

        const pending = await Database.getPending();
        if (!pending || pending.length === 0) return 0;

        let synced = 0;

        for (const request of pending) {
            try {
                await this.call(request.endpoint, request.options);
                await Database.removePending(request.timestamp);
                synced++;
            } catch (error) {
                console.error('Sync failed:', error);
            }
        }

        return synced;
    },

    // Health check
    async checkHealth() {
        return await this.call('/api/health');
    },

    // Products - Returns array directly
    async getProducts() {
        const response = await this.call('/api/products');
        return response.products || [];  // Extract array from {products: [...], count: N}
    },

    async getProduct(id) {
        const response = await this.call(`/api/products/${id}`);
        return response.product || null;
    },

    async createProduct(data) {
        return await this.call('/api/products', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },

    async updateProduct(id, data) {
        return await this.call(`/api/products/${id}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },

    async deleteProduct(id) {
        return await this.call(`/api/products/${id}`, {
            method: 'DELETE',
        });
    },

    // Customers - Returns array directly
    async getCustomers() {
        const response = await this.call('/api/customers');
        return response.customers || [];  // Extract array
    },

    async getCustomer(id) {
        const response = await this.call(`/api/customers/${id}`);
        return response.customer || null;
    },

    async createCustomer(data) {
        return await this.call('/api/customers', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },

    async updateCustomer(id, data) {
        return await this.call(`/api/customers/${id}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },

    async deleteCustomer(id) {
        return await this.call(`/api/customers/${id}`, {
            method: 'DELETE',
        });
    },

    // Serials - Returns array directly
    async getSerials() {
        const response = await this.call('/api/serials');
        return response.serials || [];  // Extract array
    },

    async getSerial(id) {
        const response = await this.call(`/api/serials/${id}`);
        return response.serial || null;
    },

    async createSerial(data) {
        return await this.call('/api/serials', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },

    async updateSerial(id, data) {
        return await this.call(`/api/serials/${id}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },

    async deleteSerial(id) {
        return await this.call(`/api/serials/${id}`, {
            method: 'DELETE',
        });
    },

    // Suppliers - Returns array directly
    async getSuppliers() {
        const response = await this.call('/api/suppliers');
        return response.suppliers || [];  // Extract array
    },

    // Quotations - Returns array directly
    async getQuotations() {
        const response = await this.call('/api/quotations');
        return response.quotations || [];  // Extract array
    },

    async getQuotation(id) {
        const response = await this.call(`/api/quotations/${id}`);
        return response.quotation || null;
    },

    async createQuotation(data) {
        return await this.call('/api/quotations', {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },

    async updateQuotation(id, data) {
        return await this.call(`/api/quotations/${id}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },

    async deleteQuotation(id) {
        return await this.call(`/api/quotations/${id}`, {
            method: 'DELETE',
        });
    },

    // PDF Generation - Uses server-side generator (same as desktop)
    async generateQuotationPDF(quotationId, hidePrices = false) {
        // Returns URL to download PDF
        const response = await this.call(`/api/quotations/${quotationId}/pdf/url?hide_prices=${hidePrices}`);
        return response;
    },

    // Get PDF direct download URL
    getQuotationPDFDownloadUrl(quotationId, hidePrices = false) {
        return `${Config.API_BASE}/api/quotations/${quotationId}/pdf?hide_prices=${hidePrices}`;
    },

    // ========================================================================
    // SYNC & BACKUP METHODS
    // ========================================================================

    // Create backup on server
    async createBackup() {
        return await this.call('/api/sync/backup', { method: 'POST' });
    },

    // Get backup info
    async getBackupInfo() {
        return await this.call('/api/sync/backup/info');
    },

    // Restore from backup
    async restoreBackup() {
        return await this.call('/api/sync/backup/restore', { method: 'POST' });
    },

    // Get sync status
    async getSyncStatus() {
        return await this.call('/api/sync/status');
    },

    // ========================================================================
    // AUTO-SYNC WRAPPER METHODS
    // These methods trigger backup after successful operations
    // ========================================================================

    // Create serial with auto-backup
    async createSerialWithSync(data) {
        const result = await this.createSerial(data);
        // Trigger backup in background after successful creation
        this.createBackup().catch(e => console.log('Backup after serial create:', e.message));
        return result;
    },

    // Update serial with auto-backup  
    async updateSerialWithSync(id, data) {
        const result = await this.updateSerial(id, data);
        // Trigger backup in background
        this.createBackup().catch(e => console.log('Backup after serial update:', e.message));
        return result;
    },

    // Create customer with auto-backup
    async createCustomerWithSync(data) {
        const result = await this.createCustomer(data);
        this.createBackup().catch(e => console.log('Backup after customer create:', e.message));
        return result;
    },

    // Update customer with auto-backup
    async updateCustomerWithSync(id, data) {
        const result = await this.updateCustomer(id, data);
        this.createBackup().catch(e => console.log('Backup after customer update:', e.message));
        return result;
    },

    // Create product with auto-backup
    async createProductWithSync(data) {
        const result = await this.createProduct(data);
        this.createBackup().catch(e => console.log('Backup after product create:', e.message));
        return result;
    },

    // Update product with auto-backup
    async updateProductWithSync(id, data) {
        const result = await this.updateProduct(id, data);
        this.createBackup().catch(e => console.log('Backup after product update:', e.message));
        return result;
    },
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = API;
}