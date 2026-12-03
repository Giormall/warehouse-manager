// Customer Picker Modal
// Search and select customer for quotations

const CustomerPickerModal = {
    modalElement: null,
    customers: [],
    filteredCustomers: [],
    onSelectCallback: null,

    // Show customer picker modal
    async show(callback) {
        console.log('[USER] Customer Picker: Opening...');

        // Store callback
        this.onSelectCallback = callback;

        // Prevent duplicate modals
        if (this.modalElement) {
            console.log('[USER] Customer Picker: Modal already open');
            return;
        }

        Utils.showLoading();

        try {
            // Load customers
            await this.loadCustomers();

            Utils.hideLoading();

            // Show modal
            this.showModal();

        } catch (error) {
            console.error('Customer Picker: Error:', error);
            Utils.hideLoading();
            Utils.showToast('Σφάλμα φόρτωσης πελατών', 'error');
        }
    },

    // Load customers from database/API
    async loadCustomers() {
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
                    console.warn('Customer Picker: Using cached data');
                }
            }

            // Sort alphabetically
            this.customers.sort((a, b) => {
                const nameA = (a.name || '').toLowerCase();
                const nameB = (b.name || '').toLowerCase();
                return nameA.localeCompare(nameB);
            });

            this.filteredCustomers = [...this.customers];

            console.log(`[USER] Customer Picker: Loaded ${this.customers.length} customers`);

        } catch (error) {
            console.error('Customer Picker: Load error:', error);
            throw error;
        }
    },

    // Show modal
    showModal() {
        console.log('[USER] Customer Picker: Building modal...');

        // Create modal overlay
        this.modalElement = document.createElement('div');
        this.modalElement.className = 'modal-overlay';
        this.modalElement.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.85);
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        `;

        // Create modal content
        const content = document.createElement('div');
        content.style.cssText = `
            background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
            border-radius: 16px;
            width: 100%;
            max-width: 500px;
            max-height: 80vh;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
        `;

        // Header
        const header = document.createElement('div');
        header.style.cssText = `
            padding: 25px;
            background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
            border-bottom: 2px solid rgba(255, 255, 255, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-radius: 16px 16px 0 0;
        `;

        const title = document.createElement('h2');
        title.textContent = '[USER] Επιλογή Πελάτη';
        title.style.cssText = `
            color: #ffffff;
            margin: 0;
            font-size: 22px;
            font-weight: 600;
        `;

        const closeBtn = document.createElement('button');
        closeBtn.innerHTML = '';
        closeBtn.style.cssText = `
            background: rgba(255, 255, 255, 0.2);
            border: none;
            color: #ffffff;
            font-size: 28px;
            cursor: pointer;
            padding: 5px 12px;
            line-height: 1;
            border-radius: 8px;
            transition: all 0.2s;
        `;
        closeBtn.onmouseover = () => closeBtn.style.background = 'rgba(255, 255, 255, 0.3)';
        closeBtn.onmouseout = () => closeBtn.style.background = 'rgba(255, 255, 255, 0.2)';
        closeBtn.onclick = () => this.hide();

        header.appendChild(title);
        header.appendChild(closeBtn);

        // Search bar
        const searchContainer = document.createElement('div');
        searchContainer.style.cssText = `
            padding: 20px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        `;

        const searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.id = 'customerPickerSearch';
        searchInput.placeholder = '[SEARCH] Αναζήτηση πελάτη...';
        searchInput.style.cssText = `
            width: 100%;
            padding: 12px 15px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.2);
            border-radius: 8px;
            color: #ffffff;
            font-size: 16px;
            outline: none;
            transition: all 0.3s;
        `;
        searchInput.onfocus = () => {
            searchInput.style.background = 'rgba(255, 255, 255, 0.15)';
            searchInput.style.borderColor = '#1976d2';
        };
        searchInput.onblur = () => {
            searchInput.style.background = 'rgba(255, 255, 255, 0.1)';
            searchInput.style.borderColor = 'rgba(255, 255, 255, 0.2)';
        };
        searchInput.oninput = (e) => this.filterCustomers(e.target.value);

        searchContainer.appendChild(searchInput);

        // Customer list
        const listContainer = document.createElement('div');
        listContainer.id = 'customerPickerList';
        listContainer.style.cssText = `
            flex: 1;
            overflow-y: auto;
            padding: 10px;
        `;

        // Populate customer list
        this.displayCustomers(listContainer);

        // Assemble modal
        content.appendChild(header);
        content.appendChild(searchContainer);
        content.appendChild(listContainer);
        this.modalElement.appendChild(content);

        // Close on overlay click
        this.modalElement.onclick = (e) => {
            if (e.target === this.modalElement) {
                this.hide();
            }
        };

        document.body.appendChild(this.modalElement);

        // Focus search input
        setTimeout(() => searchInput.focus(), 100);

        console.log('[OK] Customer Picker: Modal displayed');
    },

    // Filter customers by search query
    filterCustomers(query) {
        if (!query || query.trim() === '') {
            this.filteredCustomers = [...this.customers];
        } else {
            const lowerQuery = query.toLowerCase();
            this.filteredCustomers = this.customers.filter(customer => {
                const name = (customer.name || '').toLowerCase();
                const code = (customer.code || '').toLowerCase();
                const phone = (customer.phone || '').toLowerCase();
                return name.includes(lowerQuery) ||
                       code.includes(lowerQuery) ||
                       phone.includes(lowerQuery);
            });
        }

        const listContainer = document.getElementById('customerPickerList');
        if (listContainer) {
            this.displayCustomers(listContainer);
        }
    },

    // Display customers in list
    displayCustomers(container) {
        if (this.filteredCustomers.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; padding: 40px 20px; color: #b0bec5;">
                    <div style="font-size: 48px; margin-bottom: 15px;">[SEARCH]</div>
                    <div style="font-size: 16px;">Δεν βρέθηκαν πελάτες</div>
                </div>
            `;
            return;
        }

        container.innerHTML = '';

        this.filteredCustomers.forEach(customer => {
            const customerCard = document.createElement('div');
            customerCard.style.cssText = `
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 15px;
                margin-bottom: 10px;
                cursor: pointer;
                transition: all 0.2s;
            `;
            customerCard.onmouseover = () => {
                customerCard.style.background = 'rgba(25, 118, 210, 0.2)';
                customerCard.style.borderColor = '#1976d2';
            };
            customerCard.onmouseout = () => {
                customerCard.style.background = 'rgba(255, 255, 255, 0.05)';
                customerCard.style.borderColor = 'rgba(255, 255, 255, 0.1)';
            };
            customerCard.onclick = () => this.selectCustomer(customer);

            const nameDiv = document.createElement('div');
            nameDiv.textContent = customer.name || '-';
            nameDiv.style.cssText = `
                color: #ffffff;
                font-size: 16px;
                font-weight: 600;
                margin-bottom: 5px;
            `;

            const detailsDiv = document.createElement('div');
            detailsDiv.style.cssText = `
                color: #b0bec5;
                font-size: 14px;
                display: flex;
                gap: 15px;
            `;

            const codeSpan = document.createElement('span');
            codeSpan.textContent = `[CLIP] ${customer.code || '-'}`;

            const phoneSpan = document.createElement('span');
            phoneSpan.textContent = ` ${customer.phone || '-'}`;

            detailsDiv.appendChild(codeSpan);
            detailsDiv.appendChild(phoneSpan);

            customerCard.appendChild(nameDiv);
            customerCard.appendChild(detailsDiv);

            container.appendChild(customerCard);
        });
    },

    // Select customer
    selectCustomer(customer) {
        console.log('[USER] Customer Picker: Selected customer:', customer.id);

        Utils.vibrate(50);

        // Call callback
        if (this.onSelectCallback) {
            this.onSelectCallback(customer);
        }

        // Close modal
        this.hide();
    },

    // Hide modal
    hide() {
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
            this.onSelectCallback = null;
            console.log('[USER] Customer Picker: Modal closed');
        }
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CustomerPickerModal;
}