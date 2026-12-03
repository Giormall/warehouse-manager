// Database Module
// IndexedDB wrapper for offline storage
// Similar to database.py in desktop app

const Database = {
    db: null,

    // Initialize database
    async init() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(Config.DB_NAME, Config.DB_VERSION);

            request.onerror = () => reject(request.error);

            request.onsuccess = () => {
                this.db = request.result;
                console.log('[OK] Database initialized');
                resolve();
            };

            request.onupgradeneeded = (event) => {
                const db = event.target.result;

                // Products store
                if (!db.objectStoreNames.contains('products')) {
                    const store = db.createObjectStore('products', { keyPath: 'id' });
                    store.createIndex('name', 'name', { unique: false });
                    store.createIndex('brand', 'brand', { unique: false });
                }

                // Customers store
                if (!db.objectStoreNames.contains('customers')) {
                    const store = db.createObjectStore('customers', { keyPath: 'id' });
                    store.createIndex('name', 'name', { unique: false });
                    store.createIndex('code', 'code', { unique: false });
                }

                // Serials store
                if (!db.objectStoreNames.contains('serials')) {
                    const store = db.createObjectStore('serials', { keyPath: 'id', autoIncrement: true });
                    store.createIndex('serial_number', 'serial_number', { unique: false });
                    store.createIndex('customer_id', 'customer_id', { unique: false });
                    store.createIndex('product_id', 'product_id', { unique: false });
                }

                // Quotations store
                if (!db.objectStoreNames.contains('quotations')) {
                    db.createObjectStore('quotations', { keyPath: 'id' });
                }

                // Pending uploads (for offline mode)
                if (!db.objectStoreNames.contains('pending')) {
                    db.createObjectStore('pending', { keyPath: 'timestamp' });
                }

                console.log('[OK] Database schema created');
            };
        });
    },

    // Generic save method
    async save(storeName, data) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);

            const items = Array.isArray(data) ? data : [data];

            items.forEach(item => store.put(item));

            transaction.oncomplete = () => resolve();
            transaction.onerror = () => reject(transaction.error);
        });
    },

    // Generic get method
    async get(storeName, key = null) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readonly');
            const store = transaction.objectStore(storeName);

            const request = key ? store.get(key) : store.getAll();

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    },

    // Generic delete method
    async delete(storeName, key) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);

            const request = store.delete(key);

            request.onsuccess = () => resolve();
            request.onerror = () => reject(request.error);
        });
    },

    // Clear store
    async clear(storeName) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);

            const request = store.clear();

            request.onsuccess = () => resolve();
            request.onerror = () => reject(request.error);
        });
    },

    // Products methods
    async saveProducts(products) {
        // Ensure we're saving an array
        const productsArray = Array.isArray(products) ? products : [];
        return await this.save('products', productsArray);
    },

    async getProducts() {
        return await this.get('products') || [];
    },

    async getProduct(id) {
        return await this.get('products', id);
    },

    // Customers methods
    async saveCustomers(customers) {
        // Ensure we're saving an array
        const customersArray = Array.isArray(customers) ? customers : [];
        return await this.save('customers', customersArray);
    },

    async getCustomers() {
        return await this.get('customers') || [];
    },

    async getCustomer(id) {
        return await this.get('customers', id);
    },

    // Serials methods
    async saveSerials(serials) {
        // Ensure we're saving an array
        const serialsArray = Array.isArray(serials) ? serials : [];
        return await this.save('serials', serialsArray);
    },

    async getSerials() {
        return await this.get('serials') || [];
    },

    async getSerial(id) {
        return await this.get('serials', id);
    },

    async getSerialsByCustomer(customerId) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['serials'], 'readonly');
            const store = transaction.objectStore('serials');
            const index = store.index('customer_id');

            const request = index.getAll(customerId);

            request.onsuccess = () => resolve(request.result || []);
            request.onerror = () => reject(request.error);
        });
    },

    // Quotations methods
    async saveQuotations(quotations) {
        // Ensure we're saving an array
        const quotationsArray = Array.isArray(quotations) ? quotations : [];
        return await this.save('quotations', quotationsArray);
    },

    async getQuotations() {
        return await this.get('quotations') || [];
    },

    async getQuotation(id) {
        return await this.get('quotations', id);
    },

    async deleteQuotation(id) {
        return await this.delete('quotations', id);
    },

    async saveQuotation(quotation) {
        // Save single quotation
        return await this.save('quotations', quotation);
    },

    // Pending uploads methods
    async addPending(request) {
        return await this.save('pending', request);
    },

    async getPending() {
        return await this.get('pending') || [];
    },

    async removePending(timestamp) {
        return await this.delete('pending', timestamp);
    },

    async clearPending() {
        return await this.clear('pending');
    },

    // Statistics
    async getStats() {
        const [products, customers, serials, quotations] = await Promise.all([
            this.getProducts(),
            this.getCustomers(),
            this.getSerials(),
            this.getQuotations(),
        ]);

        return {
            products: products.length,
            customers: customers.length,
            serials: serials.length,
            quotations: quotations.length,
        };
    },
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Database;
}