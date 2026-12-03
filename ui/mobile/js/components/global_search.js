// Warehouse Manager - Global Search Component
// Search across all entities

class GlobalSearch {
    constructor(api) {
        this.api = api;
        this.isOpen = false;
        this.searchTimeout = null;
        this.results = [];
    }

    // Initialize search
    init() {
        this.createSearchModal();
        this.addKeyboardShortcut();
    }

    // Create search modal HTML
    createSearchModal() {
        const modal = document.createElement('div');
        modal.id = 'globalSearchModal';
        modal.className = 'global-search-modal';
        modal.innerHTML = `
            <div class="search-backdrop" onclick="globalSearch.close()"></div>
            <div class="search-container">
                <div class="search-header">
                    <span class="search-icon">[SEARCH]</span>
                    <input 
                        type="text" 
                        id="globalSearchInput" 
                        placeholder="Αναζήτηση παντού... (πελάτες, προϊόντα, serials)"
                        autocomplete="off"
                    >
                    <button class="search-close" onclick="globalSearch.close()"></button>
                </div>
                <div class="search-results" id="globalSearchResults">
                    <div class="search-hint">
                        <p> Πληκτρολογήστε για αναζήτηση</p>
                        <p class="search-shortcuts">
                            <span><kbd>↑↓</kbd> Πλοήγηση</span>
                            <span><kbd>Enter</kbd> Επιλογή</span>
                            <span><kbd>Esc</kbd> Κλείσιμο</span>
                        </p>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        // Add event listeners
        const input = document.getElementById('globalSearchInput');
        input.addEventListener('input', (e) => this.onInput(e.target.value));
        input.addEventListener('keydown', (e) => this.onKeyDown(e));

        // Add styles
        this.addStyles();
    }

    // Keyboard shortcut (Ctrl+K or Cmd+K)
    addKeyboardShortcut() {
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                this.toggle();
            }
            if (e.key === 'Escape' && this.isOpen) {
                this.close();
            }
        });
    }

    // Open search modal
    open() {
        const modal = document.getElementById('globalSearchModal');
        modal.classList.add('active');
        this.isOpen = true;
        setTimeout(() => {
            document.getElementById('globalSearchInput').focus();
        }, 100);
    }

    // Close search modal
    close() {
        const modal = document.getElementById('globalSearchModal');
        modal.classList.remove('active');
        this.isOpen = false;
        document.getElementById('globalSearchInput').value = '';
        this.showHint();
    }

    // Toggle search modal
    toggle() {
        if (this.isOpen) {
            this.close();
        } else {
            this.open();
        }
    }

    // Handle input
    onInput(query) {
        clearTimeout(this.searchTimeout);
        
        if (query.length < 2) {
            this.showHint();
            return;
        }

        this.showLoading();

        // Debounce search
        this.searchTimeout = setTimeout(() => {
            this.search(query);
        }, 300);
    }

    // Perform search
    async search(query) {
        try {
            const response = await this.api.get(`/api/search?q=${encodeURIComponent(query)}&limit=20`);
            this.results = response.results || [];
            this.selectedIndex = -1;
            this.renderResults();
        } catch (error) {
            this.showError('Σφάλμα αναζήτησης');
        }
    }

    // Render results
    renderResults() {
        const container = document.getElementById('globalSearchResults');

        if (this.results.length === 0) {
            container.innerHTML = `
                <div class="search-empty">
                    <p>[SEARCH] Δεν βρέθηκαν αποτελέσματα</p>
                </div>
            `;
            return;
        }

        // Group by type
        const grouped = {};
        this.results.forEach(r => {
            if (!grouped[r.type]) grouped[r.type] = [];
            grouped[r.type].push(r);
        });

        const typeLabels = {
            customer: 'Πελάτες',
            product: 'Προϊόντα',
            serial: 'Serials',
            quotation: 'Προσφορές'
        };

        let html = '';
        let index = 0;

        for (const [type, items] of Object.entries(grouped)) {
            html += `<div class="result-group"><h4>${typeLabels[type] || type}</h4>`;
            items.forEach(item => {
                html += `
                    <div class="result-item" data-index="${index}" data-type="${item.type}" data-id="${item.id}" onclick="globalSearch.selectResult(${index})">
                        <span class="result-icon">${item.icon}</span>
                        <div class="result-info">
                            <span class="result-title">${this.escapeHtml(item.title)}</span>
                            <span class="result-subtitle">${this.escapeHtml(item.subtitle)}</span>
                        </div>
                        <span class="result-arrow">→</span>
                    </div>
                `;
                index++;
            });
            html += '</div>';
        }

        container.innerHTML = html;
    }

    // Keyboard navigation
    onKeyDown(e) {
        if (!this.results.length) return;

        if (e.key === 'ArrowDown') {
            e.preventDefault();
            this.selectedIndex = Math.min(this.selectedIndex + 1, this.results.length - 1);
            this.highlightSelected();
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            this.selectedIndex = Math.max(this.selectedIndex - 1, 0);
            this.highlightSelected();
        } else if (e.key === 'Enter' && this.selectedIndex >= 0) {
            e.preventDefault();
            this.selectResult(this.selectedIndex);
        }
    }

    // Highlight selected item
    highlightSelected() {
        document.querySelectorAll('.result-item').forEach((el, i) => {
            el.classList.toggle('selected', i === this.selectedIndex);
        });
        
        // Scroll into view
        const selected = document.querySelector('.result-item.selected');
        if (selected) {
            selected.scrollIntoView({ block: 'nearest' });
        }
    }

    // Select result and navigate
    selectResult(index) {
        const result = this.results[index];
        if (!result) return;

        this.close();

        // Navigate to the entity
        switch (result.type) {
            case 'customer':
                if (window.Customers) Customers.showCustomerDetail(result.id);
                break;
            case 'product':
                if (window.Products) Products.showProductDetail(result.id);
                break;
            case 'serial':
                // Navigate to warehouse and highlight serial
                navigateTo('warehouse');
                break;
            case 'quotation':
                if (window.Quotations) Quotations.showQuotationDetail(result.id);
                break;
        }
    }

    // Show loading state
    showLoading() {
        document.getElementById('globalSearchResults').innerHTML = `
            <div class="search-loading">
                <div class="spinner-small"></div>
                <p>Αναζήτηση...</p>
            </div>
        `;
    }

    // Show hint
    showHint() {
        document.getElementById('globalSearchResults').innerHTML = `
            <div class="search-hint">
                <p> Πληκτρολογήστε για αναζήτηση</p>
                <p class="search-shortcuts">
                    <span><kbd>↑↓</kbd> Πλοήγηση</span>
                    <span><kbd>Enter</kbd> Επιλογή</span>
                    <span><kbd>Esc</kbd> Κλείσιμο</span>
                </p>
            </div>
        `;
    }

    // Show error
    showError(message) {
        document.getElementById('globalSearchResults').innerHTML = `
            <div class="search-error">
                <p>[X] ${message}</p>
            </div>
        `;
    }

    // Escape HTML
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text || '';
        return div.innerHTML;
    }

    // Add styles
    addStyles() {
        if (document.getElementById('global-search-styles')) return;
        
        const style = document.createElement('style');
        style.id = 'global-search-styles';
        style.textContent = `
            .global-search-modal { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 9999; display: none; align-items: flex-start; justify-content: center; padding-top: 10vh; }
            .global-search-modal.active { display: flex; }
            .search-backdrop { position: absolute; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.7); backdrop-filter: blur(4px); }
            .search-container { position: relative; width: 90%; max-width: 600px; background: var(--card-bg, #132f4c); border-radius: 16px; overflow: hidden; box-shadow: 0 20px 60px rgba(0,0,0,0.5); }
            .search-header { display: flex; align-items: center; padding: 16px; border-bottom: 1px solid rgba(255,255,255,0.1); gap: 12px; }
            .search-icon { font-size: 20px; }
            .search-header input { flex: 1; background: none; border: none; color: #fff; font-size: 16px; outline: none; }
            .search-header input::placeholder { color: #888; }
            .search-close { background: none; border: none; color: #888; font-size: 20px; cursor: pointer; padding: 5px; }
            .search-results { max-height: 400px; overflow-y: auto; }
            .search-hint, .search-empty, .search-loading, .search-error { padding: 40px; text-align: center; color: #888; }
            .search-shortcuts { margin-top: 15px; display: flex; gap: 20px; justify-content: center; font-size: 12px; }
            .search-shortcuts kbd { background: rgba(255,255,255,0.1); padding: 2px 8px; border-radius: 4px; }
            .result-group h4 { padding: 10px 16px; margin: 0; color: #888; font-size: 12px; text-transform: uppercase; background: rgba(0,0,0,0.2); }
            .result-item { display: flex; align-items: center; padding: 12px 16px; cursor: pointer; transition: background 0.2s; gap: 12px; }
            .result-item:hover, .result-item.selected { background: rgba(255,215,0,0.1); }
            .result-icon { font-size: 24px; }
            .result-info { flex: 1; overflow: hidden; }
            .result-title { display: block; color: #fff; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
            .result-subtitle { display: block; color: #888; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
            .result-arrow { color: #888; }
            .spinner-small { width: 24px; height: 24px; border: 2px solid rgba(255,255,255,0.2); border-top-color: #ffd700; border-radius: 50%; animation: spin 0.8s linear infinite; margin: 0 auto 10px; }
            @keyframes spin { to { transform: rotate(360deg); } }
        `;
        document.head.appendChild(style);
    }
}

// Export
window.GlobalSearch = GlobalSearch;
