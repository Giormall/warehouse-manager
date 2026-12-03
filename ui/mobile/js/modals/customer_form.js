// Customer Form Modal
// Create/Edit customer with auto-backup

const CustomerForm = {
    modalElement: null,
    currentCustomer: null,
    isEditMode: false,
    onSaveCallback: null,

    // Show form (create or edit)
    show(customer = null, onSave = null) {
        console.log('CustomerForm:', customer ? 'Edit' : 'Create', 'mode');

        this.currentCustomer = customer;
        this.isEditMode = !!customer;
        this.onSaveCallback = onSave;

        this.createModal();
    },

    // Create modal
    createModal() {
        // Remove existing
        if (this.modalElement) {
            this.modalElement.remove();
        }

        // Create overlay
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

        // Create content
        const content = document.createElement('div');
        content.style.cssText = `
            background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
            border-radius: 16px;
            width: 100%;
            max-width: 500px;
            max-height: 90vh;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
        `;

        // Header
        const header = document.createElement('div');
        header.style.cssText = `
            padding: 20px 25px;
            background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
            display: flex;
            justify-content: space-between;
            align-items: center;
        `;

        header.innerHTML = `
            <h2 style="color: #ffffff; margin: 0; font-size: 20px; font-weight: 600;">
                ${this.isEditMode ? 'Επεξεργασια Πελατη' : 'Νεος Πελατης'}
            </h2>
            <button id="customerFormClose" style="
                background: rgba(255,255,255,0.2);
                border: none;
                color: #fff;
                font-size: 24px;
                cursor: pointer;
                padding: 5px 10px;
                border-radius: 8px;
            "></button>
        `;

        // Body
        const body = document.createElement('div');
        body.style.cssText = `
            padding: 25px;
            overflow-y: auto;
            flex: 1;
        `;

        const customer = this.currentCustomer || {};

        body.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <!-- Code -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Κωδικος
                    </label>
                    <input type="text" id="customerCode" value="${customer.code || ''}" 
                        placeholder="π.χ. 0001"
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            box-sizing: border-box;
                        ">
                </div>

                <!-- Name -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Ονομα / Επωνυμια *
                    </label>
                    <input type="text" id="customerName" value="${customer.name || ''}" 
                        placeholder="Ονομα πελατη"
                        required
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            box-sizing: border-box;
                        ">
                </div>

                <!-- Phone -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Τηλεφωνο
                    </label>
                    <input type="tel" id="customerPhone" value="${customer.phone || ''}" 
                        placeholder="69xxxxxxxx"
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            box-sizing: border-box;
                        ">
                </div>

                <!-- Email -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Email
                    </label>
                    <input type="email" id="customerEmail" value="${customer.email || ''}" 
                        placeholder="email@example.com"
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            box-sizing: border-box;
                        ">
                </div>

                <!-- Address -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Διευθυνση
                    </label>
                    <textarea id="customerAddress" rows="2" 
                        placeholder="Διευθυνση πελατη"
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            resize: vertical;
                            box-sizing: border-box;
                        ">${customer.address || ''}</textarea>
                </div>

                <!-- Notes -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Σημειωσεις
                    </label>
                    <textarea id="customerNotes" rows="3" 
                        placeholder="Σημειωσεις..."
                        style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            resize: vertical;
                            box-sizing: border-box;
                        ">${customer.notes || ''}</textarea>
                </div>
            </div>
        `;

        // Footer
        const footer = document.createElement('div');
        footer.style.cssText = `
            padding: 20px 25px;
            border-top: 1px solid rgba(255,255,255,0.1);
            display: flex;
            gap: 12px;
        `;

        footer.innerHTML = `
            <button id="customerFormCancel" style="
                flex: 1;
                padding: 14px;
                background: rgba(255,255,255,0.1);
                border: 1px solid rgba(255,255,255,0.2);
                color: #ffffff;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 600;
                cursor: pointer;
            ">Ακυρωση</button>
            <button id="customerFormSave" style="
                flex: 1;
                padding: 14px;
                background: linear-gradient(135deg, #4caf50 0%, #45a049 100%);
                border: none;
                color: #ffffff;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 600;
                cursor: pointer;
            ">Αποθηκευση</button>
        `;

        // Assemble
        content.appendChild(header);
        content.appendChild(body);
        content.appendChild(footer);
        this.modalElement.appendChild(content);

        // Close on overlay click
        this.modalElement.onclick = (e) => {
            if (e.target === this.modalElement) this.hide();
        };

        document.body.appendChild(this.modalElement);

        // Event listeners
        document.getElementById('customerFormClose').onclick = () => this.hide();
        document.getElementById('customerFormCancel').onclick = () => this.hide();
        document.getElementById('customerFormSave').onclick = () => this.save();

        // Focus first input
        document.getElementById('customerCode').focus();
    },

    // Save customer with offline support
    async save() {
        const name = document.getElementById('customerName').value.trim();

        // Validation
        if (!name) {
            Utils.showToast('Το ονομα ειναι υποχρεωτικο', 'error');
            return;
        }

        const data = {
            code: document.getElementById('customerCode').value.trim(),
            name: name,
            phone: document.getElementById('customerPhone').value.trim(),
            email: document.getElementById('customerEmail').value.trim(),
            address: document.getElementById('customerAddress').value.trim(),
            notes: document.getElementById('customerNotes').value.trim(),
        };

        // Check if offline - use SyncManager queue
        if (!Utils.isOnline() && typeof SyncManager !== 'undefined') {
            console.log('CustomerForm: Offline - queuing operation');
            
            const operationType = this.isEditMode 
                ? SyncManager.OPERATIONS.UPDATE_CUSTOMER 
                : SyncManager.OPERATIONS.CREATE_CUSTOMER;
            
            await SyncManager.queueOperation(
                operationType,
                data,
                this.isEditMode ? this.currentCustomer.id : null
            );

            // Save locally
            const localCustomer = {
                ...data,
                id: this.isEditMode ? this.currentCustomer.id : Date.now(),
                _pending: true
            };
            
            const customers = await Database.getCustomers();
            if (this.isEditMode) {
                const idx = customers.findIndex(c => c.id === this.currentCustomer.id);
                if (idx >= 0) customers[idx] = localCustomer;
            } else {
                customers.push(localCustomer);
            }
            await Database.saveCustomers(customers);

            Utils.showToast(
                this.isEditMode ? 'Πελατης αποθηκευτηκε (offline)' : 'Πελατης δημιουργηθηκε (offline)',
                'warning'
            );

            if (typeof Customers !== 'undefined') {
                await Customers.loadCustomers();
            }
            this.hide();
            return;
        }

        // Online - save directly
        Utils.showLoading();

        try {
            let result;

            if (this.isEditMode) {
                result = await API.updateCustomer(this.currentCustomer.id, data);
                Utils.showToast('Πελατης ενημερωθηκε', 'success');
            } else {
                result = await API.createCustomer(data);
                Utils.showToast('Πελατης δημιουργηθηκε', 'success');
            }

            // AUTO-BACKUP
            if (typeof API !== 'undefined' && API.createBackup) {
                API.createBackup()
                    .then(res => console.log('Auto-backup after customer save:', res.message || 'success'))
                    .catch(err => console.log('Auto-backup skipped:', err.message));
            }

            if (this.onSaveCallback) {
                this.onSaveCallback(result);
            }

            if (typeof Customers !== 'undefined') {
                await Customers.loadCustomers();
            }

            this.hide();

        } catch (error) {
            console.error('CustomerForm save error:', error);
            
            // If network error, queue for later
            if (typeof SyncManager !== 'undefined') {
                const operationType = this.isEditMode 
                    ? SyncManager.OPERATIONS.UPDATE_CUSTOMER 
                    : SyncManager.OPERATIONS.CREATE_CUSTOMER;
                await SyncManager.queueOperation(operationType, data, this.isEditMode ? this.currentCustomer.id : null);
                Utils.showToast('Αποθηκευτηκε για συγχρονισμο', 'warning');
                this.hide();
                return;
            }
            
            Utils.showToast('Σφαλμα αποθηκευσης', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Hide modal
    hide() {
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
        }
        this.currentCustomer = null;
        this.isEditMode = false;
        this.onSaveCallback = null;
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CustomerForm;
}
