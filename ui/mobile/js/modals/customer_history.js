// Customer History Modal - With QR Scanner

const CustomerHistory = {
    modalElement: null,
    currentCustomerId: null,
    currentCustomerName: null,
    serials: [],
    quotations: [],
    html5QrCode: null,
    isScanning: false,

    // Show customer history modal
    async show(customerId, customerName) {
        console.log('Customer History: Loading customer:', customerId);

        if (this.modalElement) {
            this.hide();
        }

        this.currentCustomerId = customerId;
        this.currentCustomerName = customerName;

        Utils.showLoading();

        try {
            const [serials, quotations, customerInfo] = await Promise.all([
                this.fetchSerials(customerId),
                this.fetchQuotations(customerId),
                this.fetchCustomerInfo(customerId)
            ]);

            this.serials = serials;
            this.quotations = quotations;

            Utils.hideLoading();
            this.showModal(customerName, customerInfo, serials, quotations);

        } catch (error) {
            Utils.hideLoading();
            console.error('Customer History: Error:', error);
            Utils.showToast('Σφαλμα φορτωσης', 'error');
        }
    },

    async fetchCustomerInfo(customerId) {
        try {
            const response = await fetch(`${Config.API_BASE}/api/customers/${customerId}`);
            const data = await response.json();
            return data.customer || {};
        } catch (error) {
            return {};
        }
    },

    async fetchSerials(customerId) {
        try {
            const response = await fetch(`${Config.API_BASE}/api/serials?customer_id=${customerId}`);
            const data = await response.json();
            return data.serials || [];
        } catch (error) {
            return [];
        }
    },

    async fetchQuotations(customerId) {
        try {
            const response = await fetch(`${Config.API_BASE}/api/quotations?customer_id=${customerId}`);
            const data = await response.json();
            return data.quotations || [];
        } catch (error) {
            return [];
        }
    },

    calculateStats(serials) {
        const assignedSerials = serials.filter(s => s.status === 'Assigned');
        const products = new Set(assignedSerials.map(s => s.product_id)).size;
        return {
            totalSerials: assignedSerials.length,
            totalProducts: products
        };
    },

    showModal(customerName, customerInfo, serials, quotations) {
        const stats = this.calculateStats(serials);
        const assignedSerials = serials.filter(s => s.status === 'Assigned');

        this.modalElement = document.createElement('div');
        this.modalElement.className = 'modal-overlay';
        this.modalElement.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.9);
            z-index: 9999;
            overflow-y: auto;
        `;

        const content = document.createElement('div');
        content.style.cssText = `
            background: #0a1929;
            min-height: 100%;
            padding-bottom: 100px;
        `;

        content.innerHTML = `
            <!-- Header -->
            <div style="
                background: #132f4c;
                padding: 15px 20px;
                position: sticky;
                top: 0;
                z-index: 10;
                border-bottom: 1px solid #1e3a52;
            ">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <div style="color: #fff; font-size: 18px; font-weight: 600;">Ιστορικο Πελατη</div>
                        <div style="color: #1976d2; font-size: 15px; margin-top: 2px;">${Utils.escapeHtml(customerName)}</div>
                    </div>
                    <button id="closeHistoryBtn" style="
                        background: rgba(255,255,255,0.1);
                        border: none;
                        color: #fff;
                        font-size: 20px;
                        padding: 8px 14px;
                        border-radius: 8px;
                        cursor: pointer;
                    "></button>
                </div>
            </div>

            <!-- QR SCAN BUTTON -->
            <div style="padding: 15px; background: #132f4c; margin: 15px; border-radius: 12px;">
                <button id="scanAssignBtn" style="
                    width: 100%;
                    padding: 16px;
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    border: none;
                    color: #fff;
                    border-radius: 10px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 10px;
                ">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M9.5 6.5v3h-3v-3h3M11 5H5v6h6V5zm-1.5 9.5v3h-3v-3h3M11 13H5v6h6v-6zm6.5-6.5v3h-3v-3h3M19 5h-6v6h6V5zm-6 8h1.5v1.5H13V13zm1.5 1.5H16V16h-1.5v-1.5zm1.5 0h1.5V16H16v-1.5zm-3 3H13v1.5h1.5V16zm1.5 0h1.5v1.5H15V16zm1.5 0h1.5v1.5H16.5V16zm1.5 0H19v1.5h-1.5V16zm0-3H19v1.5h-1.5v-1.5z"/>
                    </svg>
                    Σκαναρε για Εκχωρηση
                </button>
            </div>

            <!-- Customer Info -->
            <div style="
                background: #132f4c;
                margin: 0 15px 15px;
                border-radius: 10px;
                padding: 15px;
            ">
                <div style="color: #b0bec5; font-size: 12px; margin-bottom: 10px;">ΣΤΟΙΧΕΙΑ ΠΕΛΑΤΗ</div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                    <div>
                        <div style="color: #90a4ae; font-size: 11px;">Κωδικος</div>
                        <div style="color: #fff; font-size: 14px;">${Utils.escapeHtml(customerInfo.code || '-')}</div>
                    </div>
                    <div>
                        <div style="color: #90a4ae; font-size: 11px;">Τηλεφωνο</div>
                        <div style="color: #fff; font-size: 14px;">${Utils.escapeHtml(customerInfo.phone || '-')}</div>
                    </div>
                    <div style="grid-column: span 2;">
                        <div style="color: #90a4ae; font-size: 11px;">Διευθυνση</div>
                        <div style="color: #fff; font-size: 14px;">${Utils.escapeHtml(customerInfo.address || '-')}</div>
                    </div>
                </div>
            </div>

            <!-- Stats -->
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; padding: 0 15px; margin-bottom: 15px;">
                <div style="background: #132f4c; border-radius: 10px; padding: 15px; text-align: center;">
                    <div style="color: #1976d2; font-size: 28px; font-weight: bold;">${stats.totalSerials}</div>
                    <div style="color: #90a4ae; font-size: 11px;">Serials</div>
                </div>
                <div style="background: #132f4c; border-radius: 10px; padding: 15px; text-align: center;">
                    <div style="color: #fff; font-size: 28px; font-weight: bold;">${stats.totalProducts}</div>
                    <div style="color: #90a4ae; font-size: 11px;">Προιοντα</div>
                </div>
                <div style="background: #132f4c; border-radius: 10px; padding: 15px; text-align: center;">
                    <div style="color: #ed6c02; font-size: 28px; font-weight: bold;">${quotations.length}</div>
                    <div style="color: #90a4ae; font-size: 11px;">Προσφορες</div>
                </div>
            </div>

            <!-- Serials Section -->
            <div style="padding: 0 15px; margin-bottom: 20px;">
                <div style="color: #1976d2; font-size: 16px; font-weight: 600; margin-bottom: 10px; padding-bottom: 8px; border-bottom: 1px solid #1e3a52;">
                    Σειριακοι Αριθμοι (${assignedSerials.length})
                </div>
                ${assignedSerials.length > 0 ? `
                    <div id="serialsList">
                        ${assignedSerials.map(serial => this.renderSerialCard(serial)).join('')}
                    </div>
                ` : `
                    <div style="text-align: center; padding: 30px; color: #90a4ae;">
                        Δεν υπαρχουν εκχωρημενες συσκευες
                    </div>
                `}
            </div>

            <!-- Quotations Section -->
            <div style="padding: 0 15px;">
                <div style="color: #1976d2; font-size: 16px; font-weight: 600; margin-bottom: 10px; padding-bottom: 8px; border-bottom: 1px solid #1e3a52;">
                    Προσφορες (${quotations.length})
                </div>
                ${quotations.length > 0 ? `
                    <div>${quotations.map(quot => this.renderQuotationCard(quot)).join('')}</div>
                ` : `
                    <div style="text-align: center; padding: 30px; color: #90a4ae;">
                        Δεν υπαρχουν προσφορες
                    </div>
                `}
            </div>
        `;

        this.modalElement.appendChild(content);

        // Event handlers
        this.modalElement.querySelector('#closeHistoryBtn').onclick = () => this.hide();
        this.modalElement.querySelector('#scanAssignBtn').onclick = () => this.openScannerForAssignment();

        this.modalElement.onclick = (e) => {
            if (e.target === this.modalElement) this.hide();
        };

        // Serial action handlers
        this.modalElement.querySelectorAll('.serial-action-btn').forEach(btn => {
            btn.onclick = (e) => {
                const action = e.currentTarget.dataset.action;
                const serialId = e.currentTarget.dataset.serialId;
                this.handleSerialAction(action, serialId);
            };
        });

        document.body.appendChild(this.modalElement);
    },

    // Open scanner for direct assignment
    async openScannerForAssignment() {
        const scannerModal = document.createElement('div');
        scannerModal.id = 'assignScannerModal';
        scannerModal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: #0a1929;
            z-index: 10001;
            display: flex;
            flex-direction: column;
        `;

        scannerModal.innerHTML = `
            <!-- Header -->
            <div style="
                padding: 15px 20px;
                background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <h2 style="color: #fff; margin: 0; font-size: 18px;">Εκχωρηση σε ${Utils.escapeHtml(this.currentCustomerName)}</h2>
                    <div style="color: rgba(255,255,255,0.8); font-size: 12px;">Σκαναρε σειριακο για αμεση εκχωρηση</div>
                </div>
                <button id="closeScannerBtn" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 8px 14px;
                    border-radius: 8px;
                    cursor: pointer;
                "></button>
            </div>

            <!-- Scanner -->
            <div style="padding: 15px; background: #000;">
                <div id="assignQrReader" style="width: 100%; height: 250px; border-radius: 12px; overflow: hidden;"></div>
            </div>

            <!-- Status -->
            <div id="scannerStatus" style="
                padding: 10px 20px;
                background: #132f4c;
                color: #b0bec5;
                text-align: center;
                font-size: 14px;
            ">Εκκινηση καμερας...</div>

            <!-- Manual Input -->
            <div style="padding: 15px; background: #132f4c; margin: 15px; border-radius: 12px;">
                <div style="color: #b0bec5; font-size: 12px; margin-bottom: 8px;">Χειροκινητη Εισαγωγη</div>
                <div style="display: flex; gap: 10px;">
                    <input type="text" id="manualSerialInput" placeholder="Σειριακος αριθμος..." style="
                        flex: 1;
                        padding: 12px;
                        background: #0a1929;
                        border: 1px solid #1e3a52;
                        border-radius: 8px;
                        color: #fff;
                        font-size: 14px;
                    ">
                    <button id="manualAssignBtn" style="
                        padding: 12px 20px;
                        background: #4caf50;
                        border: none;
                        color: #fff;
                        border-radius: 8px;
                        font-size: 14px;
                        cursor: pointer;
                    ">Εκχωρηση</button>
                </div>
            </div>

            <!-- Recent Assignments -->
            <div style="flex: 1; overflow-y: auto; padding: 0 15px;">
                <div style="color: #b0bec5; font-size: 12px; margin-bottom: 10px;">ΠΡΟΣΤΑΤΑ ΕΚΧΩΡΗΘΗΚΑΝ</div>
                <div id="recentAssignments" style="color: #64748b; font-style: italic;">
                    Καμια εκχωρηση ακομα...
                </div>
            </div>
        `;

        document.body.appendChild(scannerModal);

        // Close button
        document.getElementById('closeScannerBtn').onclick = () => {
            this.stopScanner();
            scannerModal.remove();
        };

        // Manual assign
        document.getElementById('manualAssignBtn').onclick = () => {
            const input = document.getElementById('manualSerialInput');
            const serial = input.value.trim();
            if (serial) {
                this.assignSerialToCustomer(serial);
                input.value = '';
            }
        };

        document.getElementById('manualSerialInput').onkeypress = (e) => {
            if (e.key === 'Enter') {
                const serial = e.target.value.trim();
                if (serial) {
                    this.assignSerialToCustomer(serial);
                    e.target.value = '';
                }
            }
        };

        // Start scanner
        await this.startAssignmentScanner();
    },

    // Start scanner for assignment
    async startAssignmentScanner() {
        const statusEl = document.getElementById('scannerStatus');

        try {
            // Load library if needed
            if (typeof Html5Qrcode === 'undefined') {
                await new Promise((resolve, reject) => {
                    const script = document.createElement('script');
                    script.src = 'https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js';
                    script.onload = resolve;
                    script.onerror = reject;
                    document.head.appendChild(script);
                });
            }

            this.html5QrCode = new Html5Qrcode("assignQrReader");
            const cameras = await Html5Qrcode.getCameras();

            if (!cameras || cameras.length === 0) {
                statusEl.textContent = 'Δεν βρεθηκε καμερα';
                return;
            }

            let cameraId = cameras[0].id;
            const backCamera = cameras.find(c => 
                c.label.toLowerCase().includes('back') || 
                c.label.toLowerCase().includes('rear')
            );
            if (backCamera) cameraId = backCamera.id;

            await this.html5QrCode.start(
                cameraId,
                { fps: 10, qrbox: { width: 250, height: 150 } },
                (decodedText) => this.onSerialScanned(decodedText),
                () => {}
            );

            this.isScanning = true;
            statusEl.innerHTML = '<span style="color: #4caf50;">● </span>Σαρωση ενεργη';

        } catch (error) {
            console.error('Scanner error:', error);
            statusEl.innerHTML = '<span style="color: #f44336;">Σφαλμα καμερας</span>';
        }
    },

    // Stop scanner
    stopScanner() {
        if (this.html5QrCode && this.isScanning) {
            try {
                this.html5QrCode.stop();
            } catch (e) {}
        }
        this.isScanning = false;
        this.html5QrCode = null;
    },

    // On serial scanned
    onSerialScanned(serial) {
        console.log('Scanned serial for assignment:', serial);
        Utils.vibrate(100);
        this.assignSerialToCustomer(serial.trim());
    },

    // Assign serial to customer
    async assignSerialToCustomer(serialNumber) {
        const statusEl = document.getElementById('scannerStatus');
        
        try {
            // First, find the serial in database
            const searchResponse = await fetch(`${Config.API_BASE}/api/serials?search=${encodeURIComponent(serialNumber)}`);
            const searchData = await searchResponse.json();
            
            const serial = (searchData.serials || []).find(s => 
                s.serial_number.toLowerCase() === serialNumber.toLowerCase()
            );
            
            if (!serial) {
                Utils.showToast(`Σειριακος "${serialNumber}" δεν βρεθηκε`, 'error');
                statusEl.innerHTML = '<span style="color: #f44336;"> </span>Δεν βρεθηκε: ' + serialNumber;
                return;
            }
            
            if (serial.status === 'Assigned' && serial.customer_id) {
                Utils.showToast(`Ηδη εκχωρημενος σε αλλον πελατη`, 'warning');
                statusEl.innerHTML = '<span style="color: #ff9800;">! </span>Ηδη εκχωρημενος';
                return;
            }
            
            // Assign to customer
            const response = await fetch(`${Config.API_BASE}/api/serials/${serial.id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    customer_id: this.currentCustomerId,
                    status: 'Assigned'
                })
            });
            
            if (response.ok) {
                Utils.showToast(` ${serialNumber} εκχωρηθηκε`, 'success');
                statusEl.innerHTML = '<span style="color: #4caf50;"> </span>Εκχωρηθηκε: ' + serialNumber;
                
                // Add to recent list
                this.addToRecentAssignments(serialNumber, serial.product_name);
                
            } else {
                throw new Error('Failed to assign');
            }
            
        } catch (error) {
            console.error('Assignment error:', error);
            Utils.showToast('Σφαλμα εκχωρησης', 'error');
            statusEl.innerHTML = '<span style="color: #f44336;"> </span>Σφαλμα';
        }
    },

    // Add to recent assignments display
    addToRecentAssignments(serialNumber, productName) {
        const container = document.getElementById('recentAssignments');
        
        // Remove placeholder text if exists
        if (container.querySelector('div[style*="font-style: italic"]')) {
            container.innerHTML = '';
        }
        
        const item = document.createElement('div');
        item.style.cssText = `
            padding: 12px;
            background: rgba(76, 175, 80, 0.2);
            border-radius: 8px;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
        `;
        item.innerHTML = `
            <span style="color: #4caf50; margin-right: 10px; font-size: 18px;"></span>
            <div>
                <div style="color: #fff; font-weight: 500;">${Utils.escapeHtml(serialNumber)}</div>
                ${productName ? `<div style="color: #b0bec5; font-size: 12px;">${Utils.escapeHtml(productName)}</div>` : ''}
            </div>
        `;
        
        container.insertBefore(item, container.firstChild);
    },

    renderSerialCard(serial) {
        const installDate = serial.installation_date ? Utils.formatDate(serial.installation_date) : '-';

        return `
            <div style="
                background: #132f4c;
                border-radius: 8px;
                padding: 12px;
                margin-bottom: 10px;
            ">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div style="flex: 1;">
                        <div style="color: #1976d2; font-size: 14px; font-weight: 600;">
                            ${Utils.escapeHtml(serial.serial_number)}
                        </div>
                        <div style="color: #fff; font-size: 13px; margin-top: 4px;">
                            ${Utils.escapeHtml(serial.product_name || '-')}
                        </div>
                        <div style="color: #90a4ae; font-size: 12px; margin-top: 2px;">
                            ${Utils.escapeHtml(serial.product_brand || '-')}
                        </div>
                    </div>
                </div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #1e3a52;">
                    <div>
                        <div style="color: #90a4ae; font-size: 10px;">Τοποθεσια</div>
                        <div style="color: #fff; font-size: 12px;">${Utils.escapeHtml(serial.location || '-')}</div>
                    </div>
                    <div>
                        <div style="color: #90a4ae; font-size: 10px;">Εγκατασταση</div>
                        <div style="color: #fff; font-size: 12px;">${installDate}</div>
                    </div>
                </div>
                <div style="display: flex; gap: 8px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #1e3a52;">
                    <button class="serial-action-btn" data-action="edit" data-serial-id="${serial.id}" style="
                        flex: 1;
                        padding: 8px;
                        background: rgba(25, 118, 210, 0.2);
                        border: 1px solid #1976d2;
                        color: #1976d2;
                        border-radius: 6px;
                        font-size: 11px;
                        cursor: pointer;
                    ">️ Επεξεργασια</button>
                    <button class="serial-action-btn" data-action="return" data-serial-id="${serial.id}" style="
                        flex: 1;
                        padding: 8px;
                        background: rgba(46, 125, 50, 0.2);
                        border: 1px solid #2e7d32;
                        color: #4caf50;
                        border-radius: 6px;
                        font-size: 11px;
                        cursor: pointer;
                    ">Επιστροφη</button>
                    <button class="serial-action-btn" data-action="faulty" data-serial-id="${serial.id}" style="
                        flex: 1;
                        padding: 8px;
                        background: rgba(211, 47, 47, 0.2);
                        border: 1px solid #d32f2f;
                        color: #f44336;
                        border-radius: 6px;
                        font-size: 11px;
                        cursor: pointer;
                    ">Χαλασμενο</button>
                </div>
            </div>
        `;
    },

    renderQuotationCard(quot) {
        const date = quot.date ? Utils.formatDate(quot.date) : '-';
        const total = quot.total_amount ? Utils.formatCurrency(quot.total_amount) : '-';

        return `
            <div style="
                background: #132f4c;
                border-radius: 8px;
                padding: 12px;
                margin-bottom: 10px;
            ">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <div style="color: #1976d2; font-size: 14px; font-weight: 600;">
                            ${Utils.escapeHtml(quot.quote_number || '-')}
                        </div>
                        <div style="color: #90a4ae; font-size: 12px; margin-top: 2px;">${date}</div>
                    </div>
                    <div style="text-align: right;">
                        <div style="color: #fff; font-size: 16px; font-weight: 600;">${total}</div>
                    </div>
                </div>
            </div>
        `;
    },

    async handleSerialAction(action, serialId) {
        const serial = this.serials.find(s => s.id == serialId);
        if (!serial) return;

        if (action === 'edit') {
            this.editSerial(serial);
        } else if (action === 'return') {
            if (confirm(`Επιστροφη του ${serial.serial_number} στην αποθηκη;`)) {
                await this.returnSerial(serialId);
            }
        } else if (action === 'faulty') {
            if (confirm(`Σημανση του ${serial.serial_number} ως χαλασμενου;`)) {
                await this.markFaulty(serialId);
            }
        }
    },

    // Edit serial
    editSerial(serial) {
        // Close history modal temporarily
        const customerId = this.currentCustomerId;
        const customerName = this.currentCustomerName;
        this.hide();
        
        // Open SerialForm
        if (typeof SerialForm !== 'undefined') {
            SerialForm.show({
                id: serial.id,
                serial_number: serial.serial_number,
                product_id: serial.product_id,
                customer_id: serial.customer_id,
                status: serial.status,
                location: serial.location || '',
                installation_date: serial.installation_date || '',
                notes: serial.notes || '',
                color: serial.color || ''
            }, () => {
                // Callback after save - reopen history
                setTimeout(() => {
                    CustomerHistory.show(customerId, customerName);
                }, 300);
            });
        }
    },

    async returnSerial(serialId) {
        Utils.showLoading();
        try {
            await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    status: 'Available',
                    customer_id: null,
                    installation_date: null,
                    location: ''
                })
            });

            Utils.showToast('Επεστρεψε στην αποθηκη', 'success');
            this.hide();
            await this.show(this.currentCustomerId, this.currentCustomerName);
        } catch (error) {
            Utils.showToast('Σφαλμα', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    async markFaulty(serialId) {
        Utils.showLoading();
        try {
            await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    status: 'Faulty',
                    customer_id: null
                })
            });

            Utils.showToast('Σημανθηκε ως χαλασμενο', 'success');
            this.hide();
            await this.show(this.currentCustomerId, this.currentCustomerName);
        } catch (error) {
            Utils.showToast('Σφαλμα', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    hide() {
        this.stopScanner();
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
        }
        document.getElementById('assignScannerModal')?.remove();
    }
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = CustomerHistory;
}
