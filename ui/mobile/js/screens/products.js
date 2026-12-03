// Products/Warehouse Screen Module - Updated with Serial Selection

const Products = {

    // State
    products: [],
    filteredProducts: [],
    
    // Serial selection state
    selectedSerials: [],
    selectionMode: false,
    currentProduct: null,

    // Initialize products screen
    async init() {
        console.log('Products: Initializing...');

        const searchInput = document.getElementById('productSearch');
        if (searchInput) {
            searchInput.addEventListener('input', Utils.debounce((e) => {
                this.filterProducts(e.target.value);
            }, 300));
        }
    },

    // Load products data
    async loadProducts() {
        const container = document.getElementById('productsList');
        if (!container) return;

        container.innerHTML = '<div class="products-loading">Φόρτωση προϊόντων...</div>';

        try {
            this.products = await Database.getProducts();

            if (Utils.isOnline()) {
                try {
                    const freshData = await API.getProducts();
                    await Database.saveProducts(freshData);
                    this.products = freshData;
                } catch (error) {
                    console.warn('Products: Using cached data');
                }
            }

            this.products.sort((a, b) => {
                const nameA = a.name || '';
                const nameB = b.name || '';
                return nameA.localeCompare(nameB, 'el');
            });

            this.filteredProducts = [...this.products];
            this.displayProducts();

            console.log(`Products: Loaded ${this.products.length} products`);

        } catch (error) {
            console.error('Products: Load error:', error);
            Utils.showToast('Σφάλμα φόρτωσης', 'error');
            container.innerHTML = '<div class="products-empty">Σφάλμα φόρτωσης</div>';
        }
    },

    // Filter products
    filterProducts(query) {
        if (!query || query.trim() === '') {
            this.filteredProducts = [...this.products];
        } else {
            this.filteredProducts = Utils.filterBySearch(
                this.products,
                query,
                ['name', 'brand', 'model', 'category', 'sku']
            );
        }
        this.displayProducts();
    },

    // Display products
    displayProducts() {
        const container = document.getElementById('productsList');
        if (!container) return;

        if (this.filteredProducts.length === 0) {
            container.innerHTML = `
                <div class="products-empty">
                    ${this.products.length === 0 ? 'Δεν υπάρχουν προϊόντα' : 'Δεν βρέθηκαν'}
                </div>
            `;
            return;
        }

        container.innerHTML = this.filteredProducts.map(product =>
            this.createProductCard(product)
        ).join('');
    },

    // Create product card
    createProductCard(product) {
        const name = Utils.escapeHtml(product.name || 'Άγνωστο');
        const brand = Utils.escapeHtml(product.brand || '');
        const model = Utils.escapeHtml(product.model || '');
        const price = product.sale_price ? Utils.formatCurrency(product.sale_price) : '';
        const imageUrl = Utils.getImageUrl(product.image_url || product.image);
        
        // Stock = Available count (will be updated when viewing serials)
        const stock = product.available_count !== undefined ? product.available_count : (product.stock_quantity || 0);

        return `
            <div class="product-card" onclick="Products.selectProduct(${product.id})">
                <div class="product-image">
                    ${imageUrl ?
                        `<img src="${Utils.escapeHtml(imageUrl)}" alt="${name}" onerror="this.parentElement.innerHTML='${this.getPlaceholderIcon()}'">` :
                        this.getPlaceholderIcon()
                    }
                </div>
                <div class="product-info">
                    <div class="product-content">
                        <h3 class="product-name">${name}</h3>
                        ${brand || model ? `<p class="product-description">${brand}${brand && model ? ' - ' : ''}${model}</p>` : ''}
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        ${price ? `<div class="product-price">${price}</div>` : '<div></div>'}
                        <div style="background: #4caf50; color: #fff; padding: 4px 10px; border-radius: 12px; font-size: 12px; font-weight: 600;">
                            Stock: ${stock}
                        </div>
                    </div>
                </div>
            </div>
        `;
    },

    getPlaceholderIcon() {
        return `<svg width="40" height="40" viewBox="0 0 24 24" fill="currentColor" class="product-image-placeholder">
            <path d="M20 6h-2.18c.11-.31.18-.65.18-1 0-1.66-1.34-3-3-3-1.05 0-1.96.54-2.5 1.35l-.5.67-.5-.68C10.96 2.54 10.05 2 9 2 7.34 2 6 3.34 6 5c0 .35.07.69.18 1H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2zm-5-2c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zM9 4c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm11 15H4v-2h16v2zm0-5H4V8h5.08L7 10.83 8.62 12 11 8.76l1-1.36 1 1.36L15.38 12 17 10.83 14.92 8H20v6z"/>
        </svg>`;
    },

    // Select product
    async selectProduct(productId) {
        Utils.vibrate(50);
        const product = this.products.find(p => p.id === productId);
        if (product) {
            await this.showProductSerialsModal(product);
        }
    },

    // Show product serials modal - ONLY AVAILABLE, with selection
    async showProductSerialsModal(product) {
        console.log('Products: Loading serials for:', product.id);
        
        this.currentProduct = product;
        this.selectedSerials = [];
        this.selectionMode = false;

        Utils.showLoading();

        // Fetch serials - ONLY AVAILABLE
        let serials = [];
        try {
            const response = await fetch(`${Config.API_BASE}/api/serials?product_id=${product.id}`);
            const data = await response.json();
            // Filter ONLY Available
            serials = (data.serials || []).filter(s => 
                s.status === 'Available' || s.status === 'stock' || !s.status
            );
            console.log(`Found ${serials.length} available serials`);
        } catch (error) {
            console.error('Error fetching serials:', error);
        } finally {
            Utils.hideLoading();
        }

        // Store serials for selection
        this.availableSerials = serials;

        // Create modal
        const modal = document.createElement('div');
        modal.id = 'productSerialsModal';
        modal.className = 'modal-overlay';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.9);
            z-index: 9999;
            display: flex;
            flex-direction: column;
        `;

        modal.innerHTML = `
            <!-- Header -->
            <div style="
                padding: 15px 20px;
                background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <h2 style="color: #fff; margin: 0; font-size: 18px;">${Utils.escapeHtml(product.name)}</h2>
                    <div style="color: rgba(255,255,255,0.8); font-size: 13px;">
                        ${product.brand || ''} ${product.model || ''} • <span id="serialsCount">${serials.length}</span> διαθέσιμοι
                    </div>
                </div>
                <button onclick="document.getElementById('productSerialsModal').remove()" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 8px 14px;
                    border-radius: 8px;
                    cursor: pointer;
                "></button>
            </div>

            <!-- Selection Actions Bar (hidden initially) -->
            <div id="selectionBar" style="
                display: none;
                padding: 12px 20px;
                background: #ff9800;
                color: #fff;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <span id="selectedCount">0</span> επιλεγμένοι
                </div>
                <div style="display: flex; gap: 10px;">
                    <button onclick="Products.assignSelected()" style="
                        padding: 8px 16px;
                        background: #4caf50;
                        border: none;
                        color: #fff;
                        border-radius: 6px;
                        font-size: 14px;
                        cursor: pointer;
                    ">Εκχώρηση</button>
                    <button onclick="Products.deleteSelected()" style="
                        padding: 8px 16px;
                        background: #f44336;
                        border: none;
                        color: #fff;
                        border-radius: 6px;
                        font-size: 14px;
                        cursor: pointer;
                    ">Διαγραφή</button>
                    <button onclick="Products.cancelSelection()" style="
                        padding: 8px 16px;
                        background: rgba(0,0,0,0.3);
                        border: none;
                        color: #fff;
                        border-radius: 6px;
                        font-size: 14px;
                        cursor: pointer;
                    ">Ακύρωση</button>
                </div>
            </div>

            <!-- Serials List -->
            <div id="serialsListContainer" style="flex: 1; overflow-y: auto; padding: 15px;">
                ${this.renderSerialsList(serials)}
            </div>

            <!-- Footer -->
            <div style="
                padding: 15px 20px;
                background: #132f4c;
                border-top: 1px solid #1e3a52;
                display: flex;
                gap: 10px;
            ">
                <button onclick="Products.addNewSerial()" style="
                    flex: 1;
                    padding: 14px;
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    border: none;
                    color: #fff;
                    border-radius: 8px;
                    font-size: 15px;
                    font-weight: 600;
                    cursor: pointer;
                ">+ Νέος Σειριακός</button>
            </div>
        `;

        document.body.appendChild(modal);
        
        // Bind long-press events
        this.bindLongPressEvents();
    },

    // Render serials list
    renderSerialsList(serials) {
        if (!serials || serials.length === 0) {
            return `
                <div style="text-align: center; padding: 40px 20px; color: #b0bec5;">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="currentColor" style="margin-bottom: 15px; opacity: 0.5;">
                        <path d="M20 6H12l-1.41-1.41C10.21 4.21 9.7 4 9.17 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm0 12H4V8h16v10z"/>
                    </svg>
                    <div style="font-size: 16px;">Δεν υπάρχουν διαθέσιμοι σειριακοί</div>
                </div>
            `;
        }

        return serials.map((serial, index) => `
            <div class="serial-item" 
                 data-serial-id="${serial.id}"
                 data-serial-number="${serial.serial_number}"
                 style="
                    display: flex;
                    align-items: center;
                    padding: 15px;
                    background: #132f4c;
                    border-radius: 10px;
                    margin-bottom: 10px;
                    cursor: pointer;
                    transition: all 0.2s;
                    border: 2px solid transparent;
                 ">
                <!-- Checkbox (hidden initially) -->
                <div class="serial-checkbox" style="
                    display: none;
                    width: 24px;
                    height: 24px;
                    border: 2px solid #1976d2;
                    border-radius: 4px;
                    margin-right: 12px;
                    align-items: center;
                    justify-content: center;
                ">
                    <svg class="check-icon" width="16" height="16" viewBox="0 0 24 24" fill="#1976d2" style="display: none;">
                        <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/>
                    </svg>
                </div>
                
                <!-- Serial Info -->
                <div style="flex: 1;">
                    <div style="color: #fff; font-size: 16px; font-weight: 500;">${Utils.escapeHtml(serial.serial_number)}</div>
                    <div style="color: #4caf50; font-size: 13px; margin-top: 4px;">
                         Διαθέσιμο
                    </div>
                </div>
                
                <!-- Arrow -->
                <div class="serial-arrow" style="color: #64748b; font-size: 20px;">›</div>
            </div>
        `).join('');
    },

    // Bind long-press events to serial items
    bindLongPressEvents() {
        const items = document.querySelectorAll('.serial-item');
        
        items.forEach(item => {
            let pressTimer;
            let isLongPress = false;

            const startPress = (e) => {
                isLongPress = false;
                pressTimer = setTimeout(() => {
                    isLongPress = true;
                    Utils.vibrate(100);
                    this.startSelectionMode(item);
                }, 500); // 500ms for long press
            };

            const endPress = (e) => {
                clearTimeout(pressTimer);
                if (!isLongPress) {
                    // Short tap
                    if (this.selectionMode) {
                        this.toggleSerialSelection(item);
                    } else {
                        // Open serial form
                        const serialId = item.dataset.serialId;
                        this.openSerialForm(serialId);
                    }
                }
            };

            const cancelPress = () => {
                clearTimeout(pressTimer);
            };

            // Touch events
            item.addEventListener('touchstart', startPress);
            item.addEventListener('touchend', endPress);
            item.addEventListener('touchcancel', cancelPress);
            item.addEventListener('touchmove', cancelPress);

            // Mouse events (for desktop)
            item.addEventListener('mousedown', startPress);
            item.addEventListener('mouseup', endPress);
            item.addEventListener('mouseleave', cancelPress);
        });
    },

    // Start selection mode
    startSelectionMode(item) {
        this.selectionMode = true;
        this.selectedSerials = [];
        
        // Show selection bar
        document.getElementById('selectionBar').style.display = 'flex';
        
        // Show all checkboxes
        document.querySelectorAll('.serial-checkbox').forEach(cb => {
            cb.style.display = 'flex';
        });
        
        // Hide arrows
        document.querySelectorAll('.serial-arrow').forEach(arrow => {
            arrow.style.display = 'none';
        });
        
        // Select the long-pressed item
        this.toggleSerialSelection(item);
    },

    // Toggle serial selection
    toggleSerialSelection(item) {
        const serialId = parseInt(item.dataset.serialId);
        const serialNumber = item.dataset.serialNumber;
        const checkbox = item.querySelector('.serial-checkbox');
        const checkIcon = item.querySelector('.check-icon');
        
        const index = this.selectedSerials.findIndex(s => s.id === serialId);
        
        if (index === -1) {
            // Select
            this.selectedSerials.push({ id: serialId, serial_number: serialNumber });
            item.style.borderColor = '#1976d2';
            item.style.background = 'rgba(25, 118, 210, 0.2)';
            checkbox.style.background = '#1976d2';
            checkIcon.style.display = 'block';
            checkIcon.style.fill = '#fff';
        } else {
            // Deselect
            this.selectedSerials.splice(index, 1);
            item.style.borderColor = 'transparent';
            item.style.background = '#132f4c';
            checkbox.style.background = 'transparent';
            checkIcon.style.display = 'none';
        }
        
        // Update count
        document.getElementById('selectedCount').textContent = this.selectedSerials.length;
        
        // If no selections, exit selection mode
        if (this.selectedSerials.length === 0) {
            this.cancelSelection();
        }
    },

    // Cancel selection mode
    cancelSelection() {
        this.selectionMode = false;
        this.selectedSerials = [];
        
        // Hide selection bar
        document.getElementById('selectionBar').style.display = 'none';
        
        // Hide checkboxes
        document.querySelectorAll('.serial-checkbox').forEach(cb => {
            cb.style.display = 'none';
            cb.style.background = 'transparent';
        });
        
        // Show arrows
        document.querySelectorAll('.serial-arrow').forEach(arrow => {
            arrow.style.display = 'block';
        });
        
        // Reset item styles
        document.querySelectorAll('.serial-item').forEach(item => {
            item.style.borderColor = 'transparent';
            item.style.background = '#132f4c';
            const checkIcon = item.querySelector('.check-icon');
            if (checkIcon) checkIcon.style.display = 'none';
        });
    },

    // Assign selected serials to customer
    async assignSelected() {
        if (this.selectedSerials.length === 0) return;
        
        // Show customer picker
        this.showCustomerPicker();
    },

    // Show customer picker for assignment
    showCustomerPicker() {
        const modal = document.createElement('div');
        modal.id = 'customerPickerModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
            z-index: 10001;
            display: flex;
            flex-direction: column;
        `;
        
        modal.innerHTML = `
            <div style="
                padding: 15px 20px;
                background: #4caf50;
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <h3 style="color: #fff; margin: 0;">Εκχώρηση σε Πελάτη</h3>
                    <div style="color: rgba(255,255,255,0.8); font-size: 13px;">
                        ${this.selectedSerials.length} σειριακοί επιλεγμένοι
                    </div>
                </div>
                <button onclick="document.getElementById('customerPickerModal').remove()" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 8px 14px;
                    border-radius: 8px;
                    cursor: pointer;
                "></button>
            </div>
            
            <div style="padding: 15px;">
                <input type="text" id="customerPickerSearch" placeholder="Αναζήτηση πελάτη..." style="
                    width: 100%;
                    padding: 12px;
                    background: #132f4c;
                    border: 1px solid #1e3a52;
                    border-radius: 8px;
                    color: #fff;
                    font-size: 14px;
                    box-sizing: border-box;
                ">
            </div>
            
            <div id="customerPickerList" style="flex: 1; overflow-y: auto; padding: 0 15px 15px;">
                <div style="color: #64748b; text-align: center; padding: 20px;">Φόρτωση...</div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Load customers
        this.loadCustomersForPicker();
        
        // Search
        document.getElementById('customerPickerSearch').addEventListener('input', Utils.debounce((e) => {
            this.filterCustomersForPicker(e.target.value);
        }, 300));
    },

    // Load customers for picker
    async loadCustomersForPicker() {
        try {
            const response = await fetch(`${Config.API_BASE}/api/customers`);
            const data = await response.json();
            this.pickerCustomers = data.customers || [];
            this.displayCustomersForPicker(this.pickerCustomers);
        } catch (error) {
            console.error('Error loading customers:', error);
        }
    },

    // Filter customers
    filterCustomersForPicker(query) {
        if (!query) {
            this.displayCustomersForPicker(this.pickerCustomers);
            return;
        }
        
        const filtered = this.pickerCustomers.filter(c => 
            (c.name && c.name.toLowerCase().includes(query.toLowerCase())) ||
            (c.code && c.code.includes(query))
        );
        this.displayCustomersForPicker(filtered);
    },

    // Display customers
    displayCustomersForPicker(customers) {
        const container = document.getElementById('customerPickerList');
        
        if (customers.length === 0) {
            container.innerHTML = '<div style="color: #64748b; text-align: center; padding: 20px;">Δεν βρέθηκαν πελάτες</div>';
            return;
        }
        
        container.innerHTML = customers.map(c => `
            <div onclick="Products.assignToCustomer(${c.id}, '${Utils.escapeHtml(c.name)}')" style="
                padding: 15px;
                background: #132f4c;
                border-radius: 8px;
                margin-bottom: 10px;
                cursor: pointer;
            ">
                <div style="color: #fff; font-weight: 500;">${Utils.escapeHtml(c.name)}</div>
                ${c.code ? `<div style="color: #64748b; font-size: 13px;">${c.code}</div>` : ''}
            </div>
        `).join('');
    },

    // Assign to customer
    async assignToCustomer(customerId, customerName) {
        if (this.selectedSerials.length === 0) return;
        
        Utils.showLoading();
        
        try {
            let success = 0;
            
            for (const serial of this.selectedSerials) {
                try {
                    await fetch(`${Config.API_BASE}/api/serials/${serial.id}`, {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            customer_id: customerId,
                            status: 'Assigned'
                        })
                    });
                    success++;
                } catch (e) {
                    console.error('Failed to assign serial:', serial.id);
                }
            }
            
            Utils.hideLoading();
            Utils.showToast(`${success} σειριακοί εκχωρήθηκαν στον ${customerName}`, 'success');
            
            // Close modals and refresh
            document.getElementById('customerPickerModal')?.remove();
            document.getElementById('productSerialsModal')?.remove();
            
            // Refresh product view
            if (this.currentProduct) {
                await this.showProductSerialsModal(this.currentProduct);
            }
            
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα εκχώρησης', 'error');
        }
    },

    // Delete selected serials
    async deleteSelected() {
        if (this.selectedSerials.length === 0) return;
        
        const confirmed = confirm(`Διαγραφή ${this.selectedSerials.length} σειριακών;`);
        if (!confirmed) return;
        
        Utils.showLoading();
        
        try {
            let success = 0;
            
            for (const serial of this.selectedSerials) {
                try {
                    await fetch(`${Config.API_BASE}/api/serials/${serial.id}`, {
                        method: 'DELETE'
                    });
                    success++;
                } catch (e) {
                    console.error('Failed to delete serial:', serial.id);
                }
            }
            
            Utils.hideLoading();
            Utils.showToast(`${success} σειριακοί διαγράφηκαν`, 'success');
            
            // Refresh
            document.getElementById('productSerialsModal')?.remove();
            if (this.currentProduct) {
                await this.showProductSerialsModal(this.currentProduct);
            }
            
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα διαγραφής', 'error');
        }
    },

    // Open serial form
    openSerialForm(serialId) {
        const serial = this.availableSerials.find(s => s.id == serialId);
        if (serial && typeof SerialForm !== 'undefined') {
            document.getElementById('productSerialsModal')?.remove();
            SerialForm.show(serial);
        }
    },

    // Add new serial
    addNewSerial() {
        if (this.currentProduct && typeof SerialForm !== 'undefined') {
            document.getElementById('productSerialsModal')?.remove();
            SerialForm.show({ product_id: this.currentProduct.id });
        }
    },

    // Refresh
    async refresh() {
        if (!Utils.isOnline()) {
            Utils.showToast('Χωρίς σύνδεση', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            const products = await API.getProducts();
            await Database.saveProducts(products);
            await this.loadProducts();
            Utils.showToast('Ενημερώθηκε', 'success');
        } catch (error) {
            Utils.showToast('Σφάλμα', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    async show() {
        await this.loadProducts();
        const searchInput = document.getElementById('productSearch');
        if (searchInput) searchInput.value = '';
    },

    hide() {}
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = Products;
}
