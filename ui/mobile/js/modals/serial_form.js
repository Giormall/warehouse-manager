// Serial Form Modal
// Create/Edit serial numbers with auto-backup

const SerialForm = {
    modalElement: null,
    currentSerial: null,
    products: [],
    customers: [],
    onSaveCallback: null,

    // Show serial form modal
    async show(serialData = null, onSaveCallback = null) {
        console.log('Serial Form: Opening...', serialData);

        // Prevent duplicate modals
        if (this.modalElement) {
            this.hide();
        }

        this.currentSerial = serialData;
        this.onSaveCallback = onSaveCallback;

        // Fetch required data
        Utils.showLoading();
        await Promise.all([
            this.fetchProducts(),
            this.fetchCustomers()
        ]);
        Utils.hideLoading();

        // Show modal
        this.showModal();
    },

    // Fetch products for dropdown
    async fetchProducts() {
        try {
            const response = await fetch(`${Config.API_BASE}/api/products`);
            const data = await response.json();
            this.products = data.products || [];
            console.log('Loaded', this.products.length, 'products');
        } catch (error) {
            console.error('Error fetching products:', error);
            this.products = [];
        }
    },

    // Fetch customers for dropdown
    async fetchCustomers() {
        try {
            const response = await fetch(`${Config.API_BASE}/api/customers`);
            const data = await response.json();
            this.customers = data.customers || [];
            console.log('Loaded', this.customers.length, 'customers');
        } catch (error) {
            console.error('Error fetching customers:', error);
            this.customers = [];
        }
    },

    // Show modal
    showModal() {
        console.log('Serial Form: Building modal...');

        const isEdit = this.currentSerial && this.currentSerial.id;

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
            overflow-y: auto;
        `;

        // Create modal content
        const content = document.createElement('div');
        content.style.cssText = `
            background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
            border-radius: 16px;
            width: 100%;
            max-width: 500px;
            max-height: 90vh;
            overflow-y: auto;
            position: relative;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
        `;

        // Header with gradient
        const header = document.createElement('div');
        header.style.cssText = `
            padding: 25px;
            border-bottom: 2px solid #1976d2;
            display: flex;
            justify-content: space-between;
            align-items: center;
            position: sticky;
            top: 0;
            background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
            z-index: 1;
            border-radius: 16px 16px 0 0;
        `;

        const title = document.createElement('h2');
        title.textContent = isEdit ? 'Επεξεργασια Σειριακου' : 'Νεος Σειριακος';
        title.style.cssText = `
            color: #ffffff;
            margin: 0;
            font-size: 22px;
            font-weight: 600;
        `;

        const closeBtn = document.createElement('button');
        closeBtn.innerHTML = 'X';
        closeBtn.style.cssText = `
            background: rgba(255, 255, 255, 0.2);
            border: none;
            color: #ffffff;
            font-size: 24px;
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

        // Form body
        const body = document.createElement('div');
        body.style.cssText = `
            padding: 25px;
            color: #ffffff;
        `;

        // Create form
        const form = document.createElement('form');
        form.id = 'serialForm';
        form.onsubmit = (e) => {
            e.preventDefault();
            this.saveSerial();
        };

        // Form fields HTML
        form.innerHTML = `
            <!-- Serial Number -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Σειριακος Αριθμος *
                </label>
                <input
                    type="text"
                    id="serialNumber"
                    required
                    value="${this.currentSerial?.serial_number || ''}"
                    placeholder="Εισαγετε σειριακο αριθμο..."
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        transition: all 0.3s;
                    "
                    onfocus="this.style.borderColor='#1976d2'; this.style.background='rgba(255, 255, 255, 0.15)';"
                    onblur="this.style.borderColor='rgba(25, 118, 210, 0.3)'; this.style.background='rgba(255, 255, 255, 0.1)';"
                >
            </div>

            <!-- Product Selection -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Προιον *
                </label>
                <select
                    id="productId"
                    required
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        cursor: pointer;
                    "
                >
                    <option value="">-- Επιλεξτε Προιον --</option>
                    ${this.products.map(p => `
                        <option value="${p.id}" ${this.currentSerial?.product_id === p.id ? 'selected' : ''}>
                            ${Utils.escapeHtml(p.name)} - ${Utils.formatCurrency(p.sale_price)}
                        </option>
                    `).join('')}
                </select>
            </div>

            <!-- Customer Selection -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Πελατης
                </label>
                <select
                    id="customerId"
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        cursor: pointer;
                    "
                >
                    <option value="">-- Χωρις Πελατη --</option>
                    ${this.customers.map(c => `
                        <option value="${c.id}" ${this.currentSerial?.customer_id === c.id ? 'selected' : ''}>
                            ${Utils.escapeHtml(c.code)} - ${Utils.escapeHtml(c.name)}
                        </option>
                    `).join('')}
                </select>
            </div>

            <!-- Status Selection -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Κατασταση *
                </label>
                <select
                    id="status"
                    required
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        cursor: pointer;
                    "
                >
                    <option value="Available" ${this.currentSerial?.status === 'Available' ? 'selected' : ''}>Διαθεσιμο</option>
                    <option value="Assigned" ${this.currentSerial?.status === 'Assigned' ? 'selected' : ''}>Αναθετημενο</option>
                    <option value="Faulty" ${this.currentSerial?.status === 'Faulty' ? 'selected' : ''}>Ελαττωματικο</option>
                </select>
            </div>

            <!-- Color Selection -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Χρωμα
                </label>
                <select
                    id="color"
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        cursor: pointer;
                    "
                >
                    <option value="White" ${this.currentSerial?.color === 'White' ? 'selected' : ''}>Λευκο</option>
                    <option value="Black" ${this.currentSerial?.color === 'Black' ? 'selected' : ''}>Μαυρο</option>
                </select>
            </div>

            <!-- Installation Date -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Ημερομηνια Εγκαταστασης
                </label>
                <input
                    type="date"
                    id="installDate"
                    value="${this.currentSerial?.installation_date?.split('T')[0] || ''}"
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                    "
                >
            </div>

            <!-- Location -->
            <div style="margin-bottom: 20px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Τοποθεσια
                </label>
                <input
                    type="text"
                    id="location"
                    value="${this.currentSerial?.location || ''}"
                    placeholder="π.χ. Γραφειο, Αποθηκη..."
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                    "
                >
            </div>

            <!-- Notes -->
            <div style="margin-bottom: 25px;">
                <label style="display: block; color: #b0bec5; font-size: 14px; margin-bottom: 8px; font-weight: 500;">
                    Σημειωσεις
                </label>
                <textarea
                    id="notes"
                    rows="3"
                    placeholder="Προσθεστε σημειωσεις..."
                    style="
                        width: 100%;
                        padding: 12px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(25, 118, 210, 0.3);
                        border-radius: 8px;
                        color: #ffffff;
                        font-size: 16px;
                        resize: vertical;
                        font-family: inherit;
                    "
                >${this.currentSerial?.notes || ''}</textarea>
            </div>

            <!-- Action Buttons -->
            <div style="display: flex; gap: 12px; margin-top: 30px;">
                <button
                    type="button"
                    onclick="SerialForm.hide()"
                    style="
                        flex: 1;
                        padding: 14px;
                        background: rgba(255, 255, 255, 0.1);
                        border: 2px solid rgba(255, 255, 255, 0.2);
                        color: #ffffff;
                        border-radius: 8px;
                        font-size: 16px;
                        font-weight: 600;
                        cursor: pointer;
                        transition: all 0.3s;
                    "
                >
                    Ακυρωση
                </button>
                <button
                    type="submit"
                    style="
                        flex: 2;
                        padding: 14px;
                        background: linear-gradient(135deg, #4caf50 0%, #45a049 100%);
                        border: none;
                        color: #ffffff;
                        border-radius: 8px;
                        font-size: 16px;
                        font-weight: 600;
                        cursor: pointer;
                        transition: all 0.3s;
                        box-shadow: 0 4px 12px rgba(76, 175, 80, 0.3);
                    "
                >
                    ${isEdit ? 'Ενημερωση' : 'Αποθηκευση'}
                </button>
            </div>
        `;

        body.appendChild(form);

        // Assemble modal
        content.appendChild(header);
        content.appendChild(body);
        this.modalElement.appendChild(content);

        // Close on overlay click
        this.modalElement.onclick = (e) => {
            if (e.target === this.modalElement) {
                this.hide();
            }
        };

        document.body.appendChild(this.modalElement);

        // Focus first input
        setTimeout(() => {
            const firstInput = document.getElementById('serialNumber');
            if (firstInput) firstInput.focus();
        }, 100);

        console.log('Serial Form: Modal displayed');
    },

    // Save serial with offline support
    async saveSerial() {
        console.log('Serial Form: Saving...');

        // Get form values
        const serialNumber = document.getElementById('serialNumber').value.trim();
        const productId = document.getElementById('productId').value;
        const customerId = document.getElementById('customerId').value || null;
        const status = document.getElementById('status').value;
        const color = document.getElementById('color').value;
        const installDate = document.getElementById('installDate').value || null;
        const location = document.getElementById('location').value.trim();
        const notes = document.getElementById('notes').value.trim();

        // Validate
        if (!serialNumber) {
            Utils.showToast('Εισαγετε σειριακο αριθμο', 'error');
            return;
        }

        if (!productId) {
            Utils.showToast('Επιλεξτε προιον', 'error');
            return;
        }

        // Get manufacturer from product
        const selectedProduct = this.products.find(p => p.id == productId);
        const manufacturer = selectedProduct ? selectedProduct.brand : '';

        // Prepare data
        const serialData = {
            serial_number: serialNumber,
            product_id: parseInt(productId),
            manufacturer: manufacturer,
            customer_id: customerId ? parseInt(customerId) : null,
            status: status,
            color: color,
            installation_date: installDate,
            location: location,
            notes: notes || null
        };

        const isEdit = this.currentSerial && this.currentSerial.id;

        // Check if offline - use SyncManager queue
        if (!Utils.isOnline() && typeof SyncManager !== 'undefined') {
            console.log('Serial Form: Offline - queuing operation');
            
            const operationType = isEdit 
                ? SyncManager.OPERATIONS.UPDATE_SERIAL 
                : SyncManager.OPERATIONS.CREATE_SERIAL;
            
            await SyncManager.queueOperation(
                operationType,
                serialData,
                isEdit ? this.currentSerial.id : null
            );

            // Save locally to database for immediate display
            const localSerial = {
                ...serialData,
                id: isEdit ? this.currentSerial.id : Date.now(), // temp ID
                product_name: selectedProduct?.name || '',
                customer_name: this.customers.find(c => c.id == customerId)?.name || '',
                created_at: new Date().toISOString(),
                _pending: true // Mark as pending sync
            };
            
            // Save to local DB
            const serials = await Database.getSerials();
            if (isEdit) {
                const idx = serials.findIndex(s => s.id === this.currentSerial.id);
                if (idx >= 0) serials[idx] = localSerial;
            } else {
                serials.push(localSerial);
            }
            await Database.saveSerials(serials);

            Utils.showToast(
                isEdit ? 'Σειριακος αποθηκευτηκε (offline)' : 'Σειριακος δημιουργηθηκε (offline)',
                'warning'
            );

            this.hide();
            return;
        }

        // Online - save directly
        Utils.showLoading();

        try {
            const url = isEdit
                ? `${Config.API_BASE}/api/serials/${this.currentSerial.id}`
                : `${Config.API_BASE}/api/serials`;

            const method = isEdit ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method: method,
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(serialData)
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `API error: ${response.status}`);
            }

            const result = await response.json();
            console.log('Serial saved:', result);

            // AUTO-BACKUP: Trigger backup after successful save
            this.triggerBackup();

            // Show success
            Utils.showToast(
                isEdit ? 'Σειριακος ενημερωθηκε!' : 'Σειριακος δημιουργηθηκε!',
                'success'
            );

            // Close modal
            this.hide();

            // Call callback if provided
            if (this.onSaveCallback && typeof this.onSaveCallback === 'function') {
                this.onSaveCallback(result);
            }

            // Refresh current screen
            if (typeof SerialsScreen !== 'undefined' && SerialsScreen.loadSerials) {
                SerialsScreen.loadSerials();
            }
            if (typeof Dashboard !== 'undefined' && Dashboard.loadStats) {
                Dashboard.loadStats();
            }

        } catch (error) {
            console.error('Serial Form: Save error:', error);
            
            // If network error, queue for later
            if (error.message.includes('fetch') || error.message.includes('network')) {
                if (typeof SyncManager !== 'undefined') {
                    const operationType = isEdit 
                        ? SyncManager.OPERATIONS.UPDATE_SERIAL 
                        : SyncManager.OPERATIONS.CREATE_SERIAL;
                    
                    await SyncManager.queueOperation(operationType, serialData, isEdit ? this.currentSerial.id : null);
                    Utils.showToast('Αποθηκευτηκε για συγχρονισμο', 'warning');
                    this.hide();
                    return;
                }
            }
            
            Utils.showToast('Αποτυχια: ' + error.message, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Trigger backup in background (non-blocking)
    triggerBackup() {
        // Fire and forget - don't wait for response
        if (typeof API !== 'undefined' && API.createBackup) {
            API.createBackup()
                .then(result => {
                    console.log('Auto-backup after serial save:', result.message || 'success');
                })
                .catch(error => {
                    console.log('Auto-backup skipped:', error.message);
                });
        }
    },

    // Hide modal
    hide() {
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
            this.currentSerial = null;
            this.onSaveCallback = null;
            console.log('Serial Form: Modal closed');
        }
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SerialForm;
}
