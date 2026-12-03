// Warehouse Manager - Export Manager
// Export data to Excel/CSV and PDF

class ExportManager {
    constructor(api) {
        this.api = api;
    }

    // Show export modal
    showModal(entityType) {
        const typeLabels = {
            customers: 'Πελάτες',
            products: 'Προϊόντα',
            serials: 'Serials',
            quotations: 'Προσφορές'
        };

        const modal = document.createElement('div');
        modal.className = 'export-modal';
        modal.innerHTML = `
            <div class="export-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="export-content">
                <h3>[UP] Εξαγωγή ${typeLabels[entityType] || entityType}</h3>
                <p>Επιλέξτε μορφή αρχείου:</p>
                <div class="export-options">
                    <button class="export-btn" onclick="exportManager.exportExcel('${entityType}')">
                        <span class="export-icon">[CHART]</span>
                        <span>Excel / CSV</span>
                        <small>Για επεξεργασία σε spreadsheet</small>
                    </button>
                    <button class="export-btn" onclick="exportManager.exportPDF('${entityType}')">
                        <span class="export-icon"></span>
                        <span>PDF Report</span>
                        <small>Για εκτύπωση</small>
                    </button>
                </div>
                <button class="export-cancel" onclick="this.closest('.export-modal').remove()">Ακύρωση</button>
            </div>
        `;
        document.body.appendChild(modal);
        this.addStyles();
    }

    // Export to Excel/CSV
    async exportExcel(entityType) {
        try {
            showLoading();
            
            // Get the file
            const response = await fetch(`${this.api.baseUrl}/api/export/${entityType}`, {
                credentials: 'include'
            });
            
            if (!response.ok) throw new Error('Export failed');
            
            const blob = await response.blob();
            const filename = response.headers.get('Content-Disposition')?.split('filename=')[1] || `${entityType}.csv`;
            
            // Download file
            this.downloadBlob(blob, filename);
            
            showToast('Το αρχείο κατέβηκε!', 'success');
            document.querySelector('.export-modal')?.remove();
        } catch (error) {
            showToast('Σφάλμα εξαγωγής: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Export to PDF
    async exportPDF(entityType) {
        try {
            showLoading();
            
            // Open PDF in new tab (HTML that can be printed to PDF)
            window.open(`${this.api.baseUrl}/api/export/${entityType}/pdf`, '_blank');
            
            showToast('Άνοιξε σε νέα καρτέλα - Πατήστε Ctrl+P για εκτύπωση/PDF', 'success');
            document.querySelector('.export-modal')?.remove();
        } catch (error) {
            showToast('Σφάλμα εξαγωγής: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Download blob as file
    downloadBlob(blob, filename) {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        a.remove();
    }

    // Quick export button for lists
    addExportButton(container, entityType) {
        const btn = document.createElement('button');
        btn.className = 'btn-export-quick';
        btn.innerHTML = '[UP]';
        btn.title = 'Εξαγωγή';
        btn.onclick = () => this.showModal(entityType);
        container.appendChild(btn);
    }

    // Add styles
    addStyles() {
        if (document.getElementById('export-styles')) return;

        const style = document.createElement('style');
        style.id = 'export-styles';
        style.textContent = `
            .export-modal { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 10000; display: flex; align-items: center; justify-content: center; }
            .export-backdrop { position: absolute; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.7); }
            .export-content { position: relative; background: var(--card-bg, #132f4c); padding: 24px; border-radius: 16px; width: 90%; max-width: 400px; text-align: center; }
            .export-content h3 { margin: 0 0 10px; color: var(--text-primary, #fff); }
            .export-content p { color: var(--text-secondary, #888); margin-bottom: 20px; }
            .export-options { display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px; }
            .export-btn { display: flex; flex-direction: column; align-items: center; gap: 5px; padding: 20px; background: rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2); border-radius: 12px; cursor: pointer; transition: all 0.2s; color: var(--text-primary, #fff); }
            .export-btn:hover { background: rgba(255,215,0,0.2); border-color: #ffd700; }
            .export-icon { font-size: 32px; }
            .export-btn span { font-weight: 600; }
            .export-btn small { color: var(--text-muted, #888); font-size: 12px; }
            .export-cancel { background: none; border: 1px solid rgba(255,255,255,0.2); color: var(--text-secondary, #888); padding: 12px 24px; border-radius: 8px; cursor: pointer; width: 100%; }
            .btn-export-quick { background: rgba(255,215,0,0.2); border: none; color: #ffd700; width: 40px; height: 40px; border-radius: 50%; font-size: 18px; cursor: pointer; }
        `;
        document.head.appendChild(style);
    }
}

window.ExportManager = ExportManager;
