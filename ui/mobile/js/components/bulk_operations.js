// Warehouse Manager - Bulk Operations Manager
// Select and perform actions on multiple items

class BulkOperations {
    constructor(api) {
        this.api = api;
        this.selectedIds = new Set();
        this.entityType = null;
        this.isSelectionMode = false;
    }

    // Enter selection mode
    startSelection(entityType, containerSelector) {
        this.entityType = entityType;
        this.selectedIds.clear();
        this.isSelectionMode = true;
        this.containerSelector = containerSelector;
        
        // Add selection checkboxes to items
        document.querySelectorAll(`${containerSelector} [data-id]`).forEach(item => {
            if (!item.querySelector('.bulk-checkbox')) {
                const checkbox = document.createElement('div');
                checkbox.className = 'bulk-checkbox';
                checkbox.innerHTML = '<span class="check-icon"></span>';
                checkbox.onclick = (e) => {
                    e.stopPropagation();
                    this.toggleItem(item.dataset.id);
                };
                item.insertBefore(checkbox, item.firstChild);
            }
        });

        // Show bulk toolbar
        this.showToolbar();
        document.body.classList.add('bulk-mode');
    }

    // Exit selection mode
    endSelection() {
        this.isSelectionMode = false;
        this.selectedIds.clear();
        
        // Remove checkboxes
        document.querySelectorAll('.bulk-checkbox').forEach(el => el.remove());
        
        // Hide toolbar
        this.hideToolbar();
        document.body.classList.remove('bulk-mode');
        
        // Remove selected class
        document.querySelectorAll('.bulk-selected').forEach(el => {
            el.classList.remove('bulk-selected');
        });
    }

    // Toggle item selection
    toggleItem(id) {
        const idNum = parseInt(id);
        if (this.selectedIds.has(idNum)) {
            this.selectedIds.delete(idNum);
        } else {
            this.selectedIds.add(idNum);
        }
        
        // Update UI
        const item = document.querySelector(`[data-id="${id}"]`);
        if (item) {
            item.classList.toggle('bulk-selected', this.selectedIds.has(idNum));
        }
        
        this.updateToolbar();
    }

    // Select all visible items
    selectAll() {
        document.querySelectorAll(`${this.containerSelector} [data-id]`).forEach(item => {
            const id = parseInt(item.dataset.id);
            this.selectedIds.add(id);
            item.classList.add('bulk-selected');
        });
        this.updateToolbar();
    }

    // Deselect all
    deselectAll() {
        this.selectedIds.clear();
        document.querySelectorAll('.bulk-selected').forEach(el => {
            el.classList.remove('bulk-selected');
        });
        this.updateToolbar();
    }

    // Show bulk toolbar
    showToolbar() {
        let toolbar = document.getElementById('bulkToolbar');
        if (!toolbar) {
            toolbar = document.createElement('div');
            toolbar.id = 'bulkToolbar';
            toolbar.className = 'bulk-toolbar';
            toolbar.innerHTML = `
                <div class="bulk-toolbar-left">
                    <button class="btn-bulk" onclick="bulkOps.deselectAll()"></button>
                    <span class="bulk-count">0 επιλεγμένα</span>
                </div>
                <div class="bulk-toolbar-right">
                    <button class="btn-bulk" onclick="bulkOps.selectAll()">Όλα</button>
                    <button class="btn-bulk btn-danger" onclick="bulkOps.deleteSelected()">️ Διαγραφή</button>
                    <button class="btn-bulk" onclick="bulkOps.endSelection()">Ακύρωση</button>
                </div>
            `;
            document.body.appendChild(toolbar);
        }
        toolbar.classList.add('active');
        this.addStyles();
    }

    // Hide toolbar
    hideToolbar() {
        const toolbar = document.getElementById('bulkToolbar');
        if (toolbar) {
            toolbar.classList.remove('active');
        }
    }

    // Update toolbar count
    updateToolbar() {
        const countEl = document.querySelector('.bulk-count');
        if (countEl) {
            countEl.textContent = `${this.selectedIds.size} επιλεγμένα`;
        }
    }

    // Delete selected items
    async deleteSelected() {
        if (this.selectedIds.size === 0) {
            showToast('Δεν έχετε επιλέξει τίποτα', 'warning');
            return;
        }

        const typeLabels = {
            customer: 'πελάτες',
            product: 'προϊόντα',
            serial: 'serials',
            quotation: 'προσφορές'
        };

        const confirmed = confirm(`Διαγραφή ${this.selectedIds.size} ${typeLabels[this.entityType]};\n\nΑυτή η ενέργεια δεν μπορεί να αναιρεθεί!`);
        
        if (!confirmed) return;

        try {
            showLoading();
            
            const response = await this.api.post('/api/bulk/delete', {
                entity_type: this.entityType,
                ids: Array.from(this.selectedIds)
            });

            showToast(`Διαγράφηκαν ${response.count} ${typeLabels[this.entityType]}`, 'success');
            
            // Refresh the list
            this.endSelection();
            
            // Reload data
            switch (this.entityType) {
                case 'customer': if (window.Customers) Customers.loadCustomers(); break;
                case 'product': if (window.Products) Products.loadProducts(); break;
                case 'serial': if (window.Warehouse) Warehouse.loadSerials(); break;
                case 'quotation': if (window.Quotations) Quotations.loadQuotations(); break;
            }
        } catch (error) {
            showToast('Σφάλμα διαγραφής: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Bulk update selected items
    async updateSelected(updates) {
        if (this.selectedIds.size === 0) {
            showToast('Δεν έχετε επιλέξει τίποτα', 'warning');
            return;
        }

        try {
            showLoading();
            
            const response = await this.api.post('/api/bulk/update', {
                entity_type: this.entityType,
                ids: Array.from(this.selectedIds),
                updates: updates
            });

            showToast(`Ενημερώθηκαν ${response.count} εγγραφές`, 'success');
            this.endSelection();
            
            // Reload data
            switch (this.entityType) {
                case 'customer': if (window.Customers) Customers.loadCustomers(); break;
                case 'product': if (window.Products) Products.loadProducts(); break;
                case 'serial': if (window.Warehouse) Warehouse.loadSerials(); break;
                case 'quotation': if (window.Quotations) Quotations.loadQuotations(); break;
            }
        } catch (error) {
            showToast('Σφάλμα ενημέρωσης: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Show bulk update modal
    showUpdateModal() {
        if (this.selectedIds.size === 0) {
            showToast('Δεν έχετε επιλέξει τίποτα', 'warning');
            return;
        }

        // Define fields per entity type
        const fieldsByType = {
            serial: [
                { name: 'status', label: 'Κατάσταση', type: 'select', options: ['stock', 'sold', 'installed', 'service', 'returned'] }
            ],
            quotation: [
                { name: 'status', label: 'Κατάσταση', type: 'select', options: ['draft', 'sent', 'accepted', 'rejected'] }
            ],
            product: [
                { name: 'category', label: 'Κατηγορία', type: 'text' }
            ]
        };

        const fields = fieldsByType[this.entityType] || [];
        
        if (fields.length === 0) {
            showToast('Δεν υπάρχουν διαθέσιμες ενέργειες', 'warning');
            return;
        }

        let fieldsHtml = fields.map(f => {
            if (f.type === 'select') {
                const options = f.options.map(o => `<option value="${o}">${o}</option>`).join('');
                return `<div class="form-field"><label>${f.label}</label><select id="bulk_${f.name}">${options}</select></div>`;
            }
            return `<div class="form-field"><label>${f.label}</label><input type="text" id="bulk_${f.name}"></div>`;
        }).join('');

        // Create modal
        const modal = document.createElement('div');
        modal.className = 'bulk-modal';
        modal.innerHTML = `
            <div class="bulk-modal-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="bulk-modal-content">
                <h3>Μαζική Ενημέρωση (${this.selectedIds.size} εγγραφές)</h3>
                ${fieldsHtml}
                <div class="bulk-modal-actions">
                    <button class="btn-cancel" onclick="this.closest('.bulk-modal').remove()">Ακύρωση</button>
                    <button class="btn-confirm" onclick="bulkOps.applyBulkUpdate()">Εφαρμογή</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    // Apply bulk update from modal
    applyBulkUpdate() {
        const fieldsByType = {
            serial: ['status'],
            quotation: ['status'],
            product: ['category']
        };

        const fields = fieldsByType[this.entityType] || [];
        const updates = {};

        fields.forEach(f => {
            const el = document.getElementById(`bulk_${f}`);
            if (el && el.value) {
                updates[f] = el.value;
            }
        });

        // Remove modal
        document.querySelector('.bulk-modal')?.remove();

        if (Object.keys(updates).length > 0) {
            this.updateSelected(updates);
        }
    }

    // Add styles
    addStyles() {
        if (document.getElementById('bulk-ops-styles')) return;

        const style = document.createElement('style');
        style.id = 'bulk-ops-styles';
        style.textContent = `
            .bulk-toolbar { position: fixed; bottom: 70px; left: 10px; right: 10px; background: linear-gradient(135deg, #1e3a5f, #132f4c); padding: 12px 16px; border-radius: 12px; display: none; justify-content: space-between; align-items: center; z-index: 1000; box-shadow: 0 -4px 20px rgba(0,0,0,0.3); }
            .bulk-toolbar.active { display: flex; }
            .bulk-toolbar-left, .bulk-toolbar-right { display: flex; align-items: center; gap: 10px; }
            .bulk-count { color: #ffd700; font-weight: 600; }
            .btn-bulk { background: rgba(255,255,255,0.1); border: none; color: #fff; padding: 8px 16px; border-radius: 8px; cursor: pointer; font-size: 14px; }
            .btn-bulk.btn-danger { background: rgba(239,68,68,0.8); }
            .btn-bulk:hover { background: rgba(255,255,255,0.2); }
            .btn-bulk.btn-danger:hover { background: rgba(239,68,68,1); }
            
            .bulk-checkbox { width: 24px; height: 24px; border: 2px solid rgba(255,255,255,0.3); border-radius: 6px; display: flex; align-items: center; justify-content: center; cursor: pointer; transition: all 0.2s; margin-right: 10px; flex-shrink: 0; }
            .bulk-checkbox .check-icon { display: none; color: #1a1a2e; font-weight: bold; }
            .bulk-selected .bulk-checkbox { background: #ffd700; border-color: #ffd700; }
            .bulk-selected .bulk-checkbox .check-icon { display: block; }
            
            body.bulk-mode [data-id] { display: flex; align-items: center; }
            
            .bulk-modal { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 10000; display: flex; align-items: center; justify-content: center; }
            .bulk-modal-backdrop { position: absolute; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.7); }
            .bulk-modal-content { position: relative; background: var(--card-bg, #132f4c); padding: 24px; border-radius: 16px; width: 90%; max-width: 400px; }
            .bulk-modal-content h3 { margin: 0 0 20px; color: #fff; }
            .bulk-modal-content .form-field { margin-bottom: 15px; }
            .bulk-modal-content label { display: block; color: #888; margin-bottom: 5px; font-size: 14px; }
            .bulk-modal-content input, .bulk-modal-content select { width: 100%; padding: 12px; background: rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2); border-radius: 8px; color: #fff; font-size: 14px; }
            .bulk-modal-actions { display: flex; gap: 10px; margin-top: 20px; }
            .bulk-modal-actions button { flex: 1; padding: 12px; border: none; border-radius: 8px; cursor: pointer; font-weight: 600; }
            .btn-cancel { background: rgba(255,255,255,0.1); color: #fff; }
            .btn-confirm { background: linear-gradient(135deg, #ffd700, #ffaa00); color: #1a1a2e; }
        `;
        document.head.appendChild(style);
    }
}

// Export
window.BulkOperations = BulkOperations;
