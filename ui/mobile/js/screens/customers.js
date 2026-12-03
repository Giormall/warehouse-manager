// Customers Screen Module - Updated Design
// Clean 2-column table layout (Code + Name only)

const Customers = {

    // State
    customers: [],
    filteredCustomers: [],

    // Initialize customers screen
    async init() {
        console.log('Customers: Initializing...');

        // Setup search input
        const searchInput = document.getElementById('customerSearch');
        if (searchInput) {
            searchInput.addEventListener('input', Utils.debounce((e) => {
                this.filterCustomers(e.target.value);
            }, 300));
        }
    },

    // Load customers data
    async loadCustomers() {
        Utils.showLoadingTable('customersList', 2); // 2 columns now

        try {
            // Get from database (cached)
            this.customers = await Database.getCustomers();

            // If online, try to refresh from server
            if (Utils.isOnline()) {
                try {
                    const freshData = await API.getCustomers();
                    await Database.saveCustomers(freshData);
                    this.customers = freshData;
                } catch (error) {
                    console.warn('Customers: Using cached data');
                }
            }

            // Sort by code (numeric)
            this.customers.sort((a, b) => {
                const codeA = parseInt(a.code) || 0;
                const codeB = parseInt(b.code) || 0;
                return codeA - codeB;
            });

            // Display all customers
            this.filteredCustomers = [...this.customers];
            this.displayCustomers();

            console.log(`Customers: Loaded ${this.customers.length} customers`);

        } catch (error) {
            console.error('Customers: Load error:', error);
            Utils.showToast('Σφάλμα φόρτωσης πελατών', 'error');
            Utils.showEmptyTable('customersList', 'Σφάλμα φόρτωσης δεδομένων', 2);
        }
    },

    // Filter customers by search query
    filterCustomers(query) {
        if (!query || query.trim() === '') {
            // Show all
            this.filteredCustomers = [...this.customers];
        } else {
            // Filter by code or name
            // Support 4-digit code search or name search
            this.filteredCustomers = Utils.filterBySearch(
                this.customers,
                query,
                ['code', 'name']
            );
        }

        this.displayCustomers();
    },

    // Display customers in 2-column table
    displayCustomers() {
        const tbody = document.getElementById('customersList');
        if (!tbody) return;

        if (this.filteredCustomers.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="2" class="empty-message">
                        ${this.customers.length === 0 ? 'Δεν υπάρχουν πελάτες' : 'Δεν βρέθηκαν πελάτες'}
                    </td>
                </tr>
            `;
            return;
        }

        // Display only CODE and NAME (2 columns)
        tbody.innerHTML = this.filteredCustomers.map(customer => `
            <tr onclick="Customers.selectCustomer(${customer.id})">
                <td>${Utils.escapeHtml(customer.code || '-')}</td>
                <td>${Utils.escapeHtml(customer.name || '-')}</td>
            </tr>
        `).join('');
    },

    // Select customer (open history modal)
    async selectCustomer(customerId) {
        console.log('Customers: Selected customer:', customerId);

        // Vibrate feedback
        Utils.vibrate(50);

        // Find customer name
        const customer = this.customers.find(c => c.id === customerId);
        const customerName = customer ? customer.name : 'Άγνωστος Πελάτης';

        // Show customer history modal with name
        await CustomerHistory.show(customerId, customerName);
    },

    // Refresh customers from server
    async refresh() {
        if (!Utils.isOnline()) {
            Utils.showToast('Χωρίς σύνδεση', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            const customers = await API.getCustomers();
            await Database.saveCustomers(customers);

            await this.loadCustomers();

            Utils.showToast('Πελάτες ενημερώθηκαν', 'success');

        } catch (error) {
            console.error('Customers: Refresh error:', error);
            Utils.showToast('Σφάλμα ενημέρωσης', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Show customers screen
    async show() {
        console.log('Customers: Showing...');

        // Load customers
        await this.loadCustomers();

        // Clear search
        const searchInput = document.getElementById('customerSearch');
        if (searchInput) {
            searchInput.value = '';
        }
    },

    // Hide customers screen
    hide() {
        console.log('Customers: Hiding...');
    },
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Customers;
}