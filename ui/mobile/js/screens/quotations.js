// Quotations Screen Module
// Complete quotation management with filters and CRUD operations

const Quotations = {
    // State
    quotations: [],
    filteredQuotations: [],
    currentFilter: {
        status: 'all', // all, active, completed
        dateFrom: null,
        dateTo: null
    },
    longPressTimer: null,
    longPressTarget: null,

    // Initialize quotations screen
    async init() {
        console.log('Quotations: Initializing...');

        // Setup search input
        const searchInput = document.getElementById('quotationSearch');
        if (searchInput) {
            searchInput.addEventListener('input', Utils.debounce((e) => {
                this.filterQuotations();
            }, 300));
        }

        // Setup filter buttons
        this.setupFilters();
    },

    // Setup filter buttons and inputs
    setupFilters() {
        // Status filter buttons
        const filterAll = document.getElementById('filterAll');
        const filterActive = document.getElementById('filterActive');
        const filterCompleted = document.getElementById('filterCompleted');

        if (filterAll) {
            filterAll.onclick = () => this.setStatusFilter('all');
        }
        if (filterActive) {
            filterActive.onclick = () => this.setStatusFilter('active');
        }
        if (filterCompleted) {
            filterCompleted.onclick = () => this.setStatusFilter('completed');
        }

        // Date range inputs
        const dateFrom = document.getElementById('dateFrom');
        const dateTo = document.getElementById('dateTo');

        if (dateFrom) {
            dateFrom.onchange = () => {
                this.currentFilter.dateFrom = dateFrom.value;
                this.filterQuotations();
            };
        }
        if (dateTo) {
            dateTo.onchange = () => {
                this.currentFilter.dateTo = dateTo.value;
                this.filterQuotations();
            };
        }

        // New quotation button
        const newBtn = document.getElementById('newQuotationBtn');
        if (newBtn) {
            newBtn.onclick = () => this.createNewQuotation();
        }

        // Refresh button
        const refreshBtn = document.getElementById('refreshQuotationsBtn');
        if (refreshBtn) {
            refreshBtn.onclick = () => this.refresh();
        }
    },

    // Set status filter
    setStatusFilter(status) {
        this.currentFilter.status = status;

        // Update button styles
        const buttons = {
            all: document.getElementById('filterAll'),
            active: document.getElementById('filterActive'),
            completed: document.getElementById('filterCompleted')
        };

        Object.keys(buttons).forEach(key => {
            const btn = buttons[key];
            if (btn) {
                if (key === status) {
                    btn.style.background = '#1976d2';
                    btn.style.color = '#ffffff';
                } else {
                    btn.style.background = 'rgba(255, 255, 255, 0.1)';
                    btn.style.color = '#b0bec5';
                }
            }
        });

        this.filterQuotations();
    },

    // Load quotations data
    async loadQuotations() {
        Utils.showLoadingTable('quotationsList', 3);

        try {
            // Get from database (cached)
            this.quotations = await Database.getQuotations();

            // If online, try to refresh from server
            if (Utils.isOnline()) {
                try {
                    const freshData = await API.getQuotations();
                    await Database.saveQuotations(freshData);
                    this.quotations = freshData;
                } catch (error) {
                    console.warn('Quotations: Using cached data');
                }
            }

            // Sort by date (newest first)
            this.quotations.sort((a, b) => {
                const dateA = new Date(a.created_at || a.date || 0);
                const dateB = new Date(b.created_at || b.date || 0);
                return dateB - dateA;
            });

            // Apply filters
            this.filterQuotations();

            console.log('Quotations: Loaded', this.quotations.length, 'quotations');

        } catch (error) {
            console.error('Quotations: Load error:', error);
            Utils.showToast('Σφάλμα φόρτωσης προσφορών', 'error');
            Utils.showEmptyTable('quotationsList', 'Σφάλμα φόρτωσης δεδομένων', 3);
        }
    },

    // Filter quotations by search, status, and date range
    filterQuotations() {
        let filtered = [...this.quotations];

        // Search filter
        const searchInput = document.getElementById('quotationSearch');
        if (searchInput && searchInput.value.trim()) {
            const query = searchInput.value.toLowerCase();
            filtered = filtered.filter(q => {
                const quoteNumber = (q.quote_number || '').toLowerCase();
                const customerName = (q.customer_name || '').toLowerCase();
                const subject = (q.subject || '').toLowerCase();
                return quoteNumber.includes(query) ||
                       customerName.includes(query) ||
                       subject.includes(query);
            });
        }

        // Status filter
        if (this.currentFilter.status !== 'all') {
            filtered = filtered.filter(q => q.status === this.currentFilter.status);
        }

        // Date range filter
        if (this.currentFilter.dateFrom) {
            const fromDate = new Date(this.currentFilter.dateFrom);
            filtered = filtered.filter(q => {
                const qDate = new Date(q.date || q.created_at);
                return qDate >= fromDate;
            });
        }
        if (this.currentFilter.dateTo) {
            const toDate = new Date(this.currentFilter.dateTo);
            filtered = filtered.filter(q => {
                const qDate = new Date(q.date || q.created_at);
                return qDate <= toDate;
            });
        }

        this.filteredQuotations = filtered;
        this.displayQuotations();
    },

    // Display quotations in table with long-press support
    displayQuotations() {
        const tbody = document.getElementById('quotationsList');
        if (!tbody) return;

        if (this.filteredQuotations.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-message">
                        ${this.quotations.length === 0 ? 'Δεν υπάρχουν προσφορές' : 'Δεν βρέθηκαν προσφορές'}
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = this.filteredQuotations.map(quotation => {
            const quoteNumber = Utils.escapeHtml(quotation.quote_number || '-');
            const customerName = Utils.escapeHtml(quotation.customer_name || '-');
            const date = quotation.date ? Utils.formatDate(quotation.date) : '-';
            const totalAmount = quotation.total_amount ? Utils.formatCurrency(quotation.total_amount) : '-';
            const statusIcon = quotation.status === 'active' ? '[GREEN]' : '[OK]';

            return `
                <tr data-quotation-id="${quotation.id}" class="quotation-row">
                    <td>${quoteNumber}</td>
                    <td>${customerName}</td>
                    <td>${date}</td>
                    <td>${totalAmount} ${statusIcon}</td>
                </tr>
            `;
        }).join('');

        // Add event listeners for long-press
        const rows = tbody.querySelectorAll('.quotation-row');
        rows.forEach(row => {
            const quotationId = parseInt(row.dataset.quotationId);

            // Click event (normal tap)
            row.onclick = (e) => {
                if (!this.longPressTimer) {
                    this.editQuotation(quotationId);
                }
            };

            // Touch events for long-press
            row.ontouchstart = (e) => {
                this.startLongPress(e, quotationId);
            };
            row.ontouchend = (e) => {
                this.endLongPress(e);
            };
            row.ontouchmove = (e) => {
                this.cancelLongPress();
            };

            // Mouse events for desktop testing
            row.onmousedown = (e) => {
                this.startLongPress(e, quotationId);
            };
            row.onmouseup = (e) => {
                this.endLongPress(e);
            };
            row.onmousemove = (e) => {
                if (this.longPressTimer) {
                    this.cancelLongPress();
                }
            };
        });
    },

    // Start long-press timer
    startLongPress(event, quotationId) {
        this.longPressTarget = quotationId;
        this.longPressTimer = setTimeout(() => {
            this.showQuotationMenu(quotationId, event);
        }, 500); // 500ms for long-press
    },

    // End long-press
    endLongPress(event) {
        if (this.longPressTimer) {
            clearTimeout(this.longPressTimer);
            this.longPressTimer = null;
            this.longPressTarget = null;
        }
    },

    // Cancel long-press
    cancelLongPress() {
        if (this.longPressTimer) {
            clearTimeout(this.longPressTimer);
            this.longPressTimer = null;
            this.longPressTarget = null;
        }
    },

    // Show quotation context menu
    showQuotationMenu(quotationId, event) {
        Utils.vibrate(50);

        const quotation = this.quotations.find(q => q.id === quotationId);
        if (!quotation) return;

        // Create menu
        const menu = document.createElement('div');
        menu.style.cssText = `
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: #132f4c;
            border-radius: 16px 16px 0 0;
            padding: 20px;
            z-index: 10000;
            box-shadow: 0 -4px 20px rgba(0, 0, 0, 0.5);
            animation: slideUp 0.3s ease;
        `;

        const overlay = document.createElement('div');
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.5);
            z-index: 9999;
        `;
        overlay.onclick = () => {
            overlay.remove();
            menu.remove();
        };

        const title = document.createElement('div');
        title.textContent = quotation.quote_number || 'Προσφορά';
        title.style.cssText = `
            color: #1976d2;
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 20px;
            text-align: center;
        `;
        menu.appendChild(title);

        // Menu buttons
        const buttons = [
            { icon: '️', text: 'Επεξεργασία', action: () => this.editQuotation(quotationId) },
            { icon: '', text: 'PDF', action: () => this.generatePDF(quotationId) },
            { icon: '️', text: 'Διαγραφή', action: () => this.deleteQuotation(quotationId), danger: true }
        ];

        buttons.forEach(btn => {
            const button = document.createElement('button');
            button.innerHTML = `${btn.icon} ${btn.text}`;
            button.style.cssText = `
                width: 100%;
                padding: 15px;
                background: ${btn.danger ? 'rgba(244, 67, 54, 0.2)' : 'rgba(255, 255, 255, 0.1)'};
                border: 1px solid ${btn.danger ? '#f44336' : 'rgba(255, 255, 255, 0.2)'};
                color: ${btn.danger ? '#f44336' : '#ffffff'};
                border-radius: 8px;
                font-size: 16px;
                font-weight: 500;
                cursor: pointer;
                margin-bottom: 10px;
                transition: all 0.2s;
            `;
            button.onmouseover = () => {
                button.style.background = btn.danger ? 'rgba(244, 67, 54, 0.3)' : 'rgba(255, 255, 255, 0.2)';
            };
            button.onmouseout = () => {
                button.style.background = btn.danger ? 'rgba(244, 67, 54, 0.2)' : 'rgba(255, 255, 255, 0.1)';
            };
            button.onclick = () => {
                overlay.remove();
                menu.remove();
                btn.action();
            };
            menu.appendChild(button);
        });

        document.body.appendChild(overlay);
        document.body.appendChild(menu);
    },

    // Create new quotation (customer first flow)
    async createNewQuotation() {
        console.log('Quotations: Creating new quotation...');

        Utils.vibrate(50);

        // Open customer picker first
        CustomerPickerModal.show((customer) => {
            console.log('Quotations: Customer selected:', customer.id);
            // Open quotation modal in create mode
            if (typeof QuotationModal !== 'undefined') {
                QuotationModal.show(null, customer);
            } else {
                Utils.showToast('QuotationModal δεν βρέθηκε', 'error');
            }
        });
    },

    // Edit quotation
    async editQuotation(quotationId) {
        console.log('Quotations: Editing quotation:', quotationId);

        Utils.vibrate(50);

        // Open quotation modal in edit mode
        if (typeof QuotationModal !== 'undefined') {
            await QuotationModal.show(quotationId);
        } else {
            Utils.showToast('QuotationModal δεν βρέθηκε', 'error');
        }
    },

    // Generate PDF - Shows dialog with options
    async generatePDF(quotationId) {
        console.log('Quotations: Generating PDF:', quotationId);

        const quotation = this.quotations.find(q => q.id === quotationId);
        if (!quotation) {
            Utils.showToast('Προσφορά δεν βρέθηκε', 'error');
            return;
        }

        // Check if online
        if (!Utils.isOnline()) {
            Utils.showToast('Απαιτείται σύνδεση για δημιουργία PDF', 'warning');
            return;
        }

        // Show PDF options dialog
        this.showPDFDialog(quotationId, quotation.quote_number);
    },

    // Show PDF options dialog
    showPDFDialog(quotationId, quoteNumber) {
        Utils.vibrate(50);

        // Create overlay
        const overlay = document.createElement('div');
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.6);
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        `;

        // Create dialog
        const dialog = document.createElement('div');
        dialog.style.cssText = `
            background: #132f4c;
            border-radius: 16px;
            padding: 25px;
            width: 100%;
            max-width: 350px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
            animation: fadeIn 0.2s ease;
        `;

        dialog.innerHTML = `
            <div style="text-align: center; margin-bottom: 20px;">
                <div style="font-size: 40px; margin-bottom: 10px;"></div>
                <div style="color: #ffffff; font-size: 18px; font-weight: 600;">Δημιουργία PDF</div>
                <div style="color: #90a4ae; font-size: 14px; margin-top: 5px;">${quoteNumber || 'Προσφορά'}</div>
            </div>
            
            <div style="margin-bottom: 20px;">
                <button id="pdfWithPrices" style="
                    width: 100%;
                    padding: 15px;
                    background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                    border: none;
                    color: #ffffff;
                    border-radius: 10px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                    margin-bottom: 10px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 10px;
                ">
                    <span style="font-size: 20px;"></span>
                    Με Τιμές
                </button>
                
                <button id="pdfWithoutPrices" style="
                    width: 100%;
                    padding: 15px;
                    background: rgba(255, 255, 255, 0.1);
                    border: 1px solid rgba(255, 255, 255, 0.2);
                    color: #ffffff;
                    border-radius: 10px;
                    font-size: 16px;
                    font-weight: 500;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 10px;
                ">
                    <span style="font-size: 20px;">[CLIP]</span>
                    Χωρίς Τιμές
                </button>
            </div>
            
            <button id="pdfCancel" style="
                width: 100%;
                padding: 12px;
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.2);
                color: #90a4ae;
                border-radius: 10px;
                font-size: 14px;
                cursor: pointer;
            ">Ακύρωση</button>
        `;

        overlay.appendChild(dialog);
        document.body.appendChild(overlay);

        // Close on overlay click
        overlay.onclick = (e) => {
            if (e.target === overlay) {
                overlay.remove();
            }
        };

        // Cancel button
        dialog.querySelector('#pdfCancel').onclick = () => {
            overlay.remove();
        };

        // With prices button
        dialog.querySelector('#pdfWithPrices').onclick = async () => {
            overlay.remove();
            await this.downloadPDF(quotationId, false);
        };

        // Without prices button
        dialog.querySelector('#pdfWithoutPrices').onclick = async () => {
            overlay.remove();
            await this.downloadPDF(quotationId, true);
        };
    },

    // Download PDF from server
    async downloadPDF(quotationId, hidePrices) {
        Utils.showLoading();

        try {
            // Get PDF URL from server
            const result = await API.generateQuotationPDF(quotationId, hidePrices);
            
            if (result.success && result.pdf_url) {
                // Create download URL
                const downloadUrl = `${Config.API_BASE}${result.pdf_url}`;
                
                // Open in new tab / trigger download
                const link = document.createElement('a');
                link.href = downloadUrl;
                link.target = '_blank';
                link.download = result.filename || 'quotation.pdf';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);

                Utils.showToast('PDF δημιουργήθηκε!', 'success');

                // Also try to open directly for mobile viewing
                setTimeout(() => {
                    window.open(downloadUrl, '_blank');
                }, 500);

            } else {
                throw new Error(result.detail || 'PDF generation failed');
            }

        } catch (error) {
            console.error('PDF Generation error:', error);
            Utils.showToast(`Σφάλμα: ${error.message}`, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Delete quotation
    async deleteQuotation(quotationId) {
        console.log('Quotations: Deleting quotation:', quotationId);

        const quotation = this.quotations.find(q => q.id === quotationId);
        if (!quotation) return;

        // Native confirm
        const confirmed = confirm(`Διαγραφή προσφοράς ${quotation.quote_number};\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί.`);
        if (!confirmed) return;

        Utils.showLoading();

        try {
            // Delete from API
            if (Utils.isOnline()) {
                await API.deleteQuotation(quotationId);
            }

            // Delete from database
            await Database.deleteQuotation(quotationId);

            // Remove from local array
            this.quotations = this.quotations.filter(q => q.id !== quotationId);

            // Refresh display
            this.filterQuotations();

            Utils.showToast('Προσφορά διαγράφηκε', 'success');

        } catch (error) {
            console.error('Quotations: Delete error:', error);
            Utils.showToast('Σφάλμα διαγραφής', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Refresh quotations from server
    async refresh() {
        if (!Utils.isOnline()) {
            Utils.showToast('Χωρίς σύνδεση', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            const quotations = await API.getQuotations();
            await Database.saveQuotations(quotations);

            await this.loadQuotations();

            Utils.showToast('Προσφορές ενημερώθηκαν', 'success');

        } catch (error) {
            console.error('Quotations: Refresh error:', error);
            Utils.showToast('Σφάλμα ενημέρωσης', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Show quotations screen
    async show() {
        console.log('Quotations: Showing...');

        // Load quotations
        await this.loadQuotations();

        // Reset filters
        this.setStatusFilter('all');
        const searchInput = document.getElementById('quotationSearch');
        if (searchInput) {
            searchInput.value = '';
        }
        const dateFrom = document.getElementById('dateFrom');
        const dateTo = document.getElementById('dateTo');
        if (dateFrom) dateFrom.value = '';
        if (dateTo) dateTo.value = '';
        this.currentFilter = { status: 'all', dateFrom: null, dateTo: null };
    },

    // Hide quotations screen
    hide() {
        console.log('Quotations: Hiding...');
        this.cancelLongPress();
    }
};

// CSS for slide-up animation
const style = document.createElement('style');
style.textContent = `
    @keyframes slideUp {
        from {
            transform: translateY(100%);
        }
        to {
            transform: translateY(0);
        }
    }
`;
document.head.appendChild(style);

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Quotations;
}