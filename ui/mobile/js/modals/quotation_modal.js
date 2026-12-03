// Quotation Modal
// Complete quotation create/edit functionality
// Full port of quotation_modal.py from desktop app

const QuotationModal = {
    modalElement: null,
    currentQuotation: null,
    selectedCustomer: null,
    products: [],
    selectedProducts: [], // {product, colors: {Λευκό: 4, Μαύρο: 6, Universal: 0}, quantity, unit_price, line_total}
    hidePrices: false,
    klsVisible: false,  // KLS visibility flag
    isEditMode: false,

    // Show quotation modal (create or edit)
    async show(quotationId = null, customer = null) {
        console.log('Quotation Modal:', quotationId ? 'Edit' : 'Create', 'mode...');

        // Prevent duplicate modals
        if (this.modalElement) {
            console.log('Quotation Modal: Modal already open, closing first');
            this.hide();
        }

        Utils.showLoading();

        try {
            // Load products list
            await this.loadProducts();

            if (quotationId) {
                // Edit mode - load existing quotation
                this.isEditMode = true;
                await this.loadQuotation(quotationId);
            } else {
                // Create mode - initialize empty
                this.isEditMode = false;
                this.selectedCustomer = customer;
                this.currentQuotation = {
                    quote_number: 'ΝΕΑ',
                    customer_id: customer.id,
                    customer_name: customer.name,
                    attention_to: customer.name,
                    subject: '',
                    coverage: '',
                    requirements: '',
                    notes: '',
                    date: new Date().toISOString().split('T')[0],
                    status: 'active',
                    kls_visible: 0,
                    total_amount: 0
                };
                this.selectedProducts = [];
                this.klsVisible = false;
            }

            Utils.hideLoading();

            // Show modal
            this.showModal();

        } catch (error) {
            console.error('Quotation Modal: Error:', error);
            Utils.hideLoading();
            Utils.showToast('Σφάλμα φόρτωσης προσφοράς', 'error');
        }
    },

    // Load products from database/API
    async loadProducts() {
        try {
            // Get from database (cached)
            this.products = await Database.getProducts();

            // If online, try to refresh
            if (Utils.isOnline()) {
                try {
                    const freshData = await API.getProducts();
                    await Database.saveProducts(freshData);
                    this.products = freshData;
                } catch (error) {
                    console.warn('Quotation Modal: Using cached products');
                }
            }

            // Sort alphabetically
            this.products.sort((a, b) => {
                const nameA = (a.name || '').toLowerCase();
                const nameB = (b.name || '').toLowerCase();
                return nameA.localeCompare(nameB);
            });

            console.log('Quotation Modal: Loaded', this.products.length, 'products');

        } catch (error) {
            console.error('Quotation Modal: Load products error:', error);
            throw error;
        }
    },

    // Load existing quotation
    async loadQuotation(quotationId) {
        try {
            // Fetch from API
            const response = await fetch(`${Config.API_BASE}/api/quotations/${quotationId}`);
            const data = await response.json();

            if (!data.quotation) {
                throw new Error('Quotation not found');
            }

            this.currentQuotation = data.quotation;
            this.selectedCustomer = {
                id: this.currentQuotation.customer_id,
                name: this.currentQuotation.customer_name
            };
            
            // Set KLS visibility
            this.klsVisible = this.currentQuotation.kls_visible === 1;

            // Parse items
            const items = this.currentQuotation.items || [];
            this.selectedProducts = items.map(item => ({
                product: this.products.find(p => p.id === item.product_id) || {
                    id: item.product_id,
                    code: item.product_code,
                    name: item.product_name,
                    description: item.description,
                    unit_price: item.unit_price
                },
                colors: typeof item.colors === 'string' ? JSON.parse(item.colors) : (item.colors || {}),
                quantity: item.quantity || 0,
                unit_price: item.unit_price || 0,
                line_total: item.line_total || 0
            }));

            console.log('Quotation Modal: Loaded quotation', quotationId, 'with', this.selectedProducts.length, 'items');

        } catch (error) {
            console.error('Quotation Modal: Load quotation error:', error);
            throw error;
        }
    },

    // Show modal
    showModal() {
        console.log('Quotation Modal: Building modal...');

        const quotation = this.currentQuotation;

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
            align-items: flex-start;
            justify-content: center;
            padding: 20px;
            overflow-y: auto;
        `;

        // Create modal content
        const content = document.createElement('div');
        content.id = 'quotationModalContent';
        content.style.cssText = `
            background: linear-gradient(135deg, #132f4c 0%, #1a3a52 100%);
            border-radius: 16px;
            width: 100%;
            max-width: 900px;
            margin: 20px auto;
            overflow: hidden;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
        `;

        // Header
        const header = this.createHeader();
        content.appendChild(header);

        // Customer Section
        const customerSection = this.createCustomerSection();
        content.appendChild(customerSection);

        // Details Section
        const detailsSection = this.createDetailsSection();
        content.appendChild(detailsSection);

        // Products Section
        const productsSection = this.createProductsSection();
        content.appendChild(productsSection);

        // Footer
        const footer = this.createFooter();
        content.appendChild(footer);

        this.modalElement.appendChild(content);

        // Close on overlay click (but not on content click)
        this.modalElement.onclick = (e) => {
            if (e.target === this.modalElement) {
                this.confirmClose();
            }
        };

        document.body.appendChild(this.modalElement);

        console.log('[OK] Quotation Modal: Modal displayed');
    },

    // Create header
    createHeader() {
        const quotation = this.currentQuotation;

        const header = document.createElement('div');
        header.style.cssText = `
            padding: 25px;
            background: linear-gradient(135deg, #0288d1 0%, #0277bd 100%);
            border-bottom: 2px solid rgba(255, 255, 255, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
        `;

        const titleDiv = document.createElement('div');
        titleDiv.style.cssText = 'flex: 1;';

        const titleText = document.createElement('h2');
        titleText.textContent = `[CLIP] ${quotation.quote_number || 'Νέα Προσφορά'}`;
        titleText.style.cssText = `
            color: #ffffff;
            margin: 0 0 10px 0;
            font-size: 22px;
            font-weight: 600;
        `;
        titleDiv.appendChild(titleText);

        // Status selector
        const statusContainer = document.createElement('div');
        statusContainer.style.cssText = 'display: flex; align-items: center; gap: 10px;';

        const statusLabel = document.createElement('span');
        statusLabel.textContent = 'Status:';
        statusLabel.style.cssText = 'color: rgba(255, 255, 255, 0.9); font-size: 14px;';

        const statusSelect = document.createElement('select');
        statusSelect.id = 'quotationStatus';
        statusSelect.style.cssText = `
            padding: 8px 12px;
            background: rgba(255, 255, 255, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.3);
            border-radius: 6px;
            color: #ffffff;
            font-size: 14px;
            cursor: pointer;
        `;
        statusSelect.innerHTML = `
            <option value="active" ${quotation.status === 'active' ? 'selected' : ''}>[GREEN] Ενεργή</option>
            <option value="completed" ${quotation.status === 'completed' ? 'selected' : ''}>[OK] Ολοκληρωμένη</option>
        `;

        statusContainer.appendChild(statusLabel);
        statusContainer.appendChild(statusSelect);
        titleDiv.appendChild(statusContainer);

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
        closeBtn.onclick = () => this.confirmClose();

        header.appendChild(titleDiv);
        header.appendChild(closeBtn);

        return header;
    },

    // Create customer section
    createCustomerSection() {
        const section = document.createElement('div');
        section.style.cssText = `
            padding: 20px 25px;
            background: rgba(2, 136, 209, 0.1);
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        `;

        const customerDiv = document.createElement('div');
        customerDiv.style.cssText = 'display: flex; align-items: center; gap: 10px; margin-bottom: 15px;';

        const customerLabel = document.createElement('strong');
        customerLabel.textContent = 'Πελάτης:';
        customerLabel.style.cssText = 'color: #b0bec5; min-width: 80px;';

        const customerName = document.createElement('span');
        customerName.textContent = this.selectedCustomer.name;
        customerName.style.cssText = 'color: #ffffff; font-size: 16px; flex: 1;';

        const changeCustomerBtn = document.createElement('button');
        changeCustomerBtn.innerHTML = '️';
        changeCustomerBtn.style.cssText = `
            padding: 8px 12px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.2);
            border-radius: 6px;
            color: #ffffff;
            cursor: pointer;
            font-size: 16px;
        `;
        changeCustomerBtn.onclick = () => this.changeCustomer();

        customerDiv.appendChild(customerLabel);
        customerDiv.appendChild(customerName);
        customerDiv.appendChild(changeCustomerBtn);

        const attentionDiv = document.createElement('div');
        attentionDiv.style.cssText = 'display: flex; align-items: center; gap: 10px;';

        const attentionLabel = document.createElement('strong');
        attentionLabel.textContent = 'Προς:';
        attentionLabel.style.cssText = 'color: #b0bec5; min-width: 80px;';

        const attentionInput = document.createElement('input');
        attentionInput.type = 'text';
        attentionInput.id = 'attentionTo';
        attentionInput.value = this.currentQuotation.attention_to || '';
        attentionInput.placeholder = 'Όνομα παραλήπτη...';
        attentionInput.style.cssText = `
            flex: 1;
            padding: 10px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.2);
            border-radius: 6px;
            color: #ffffff;
            font-size: 14px;
        `;

        attentionDiv.appendChild(attentionLabel);
        attentionDiv.appendChild(attentionInput);

        section.appendChild(customerDiv);
        section.appendChild(attentionDiv);

        return section;
    },

    // Create details section
    createDetailsSection() {
        const section = document.createElement('div');
        section.style.cssText = `
            padding: 20px 25px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        `;

        const fields = [
            { id: 'subject', label: 'Θέμα:', value: this.currentQuotation.subject, rows: 2 },
            { id: 'coverage', label: 'Κάλυψη:', value: this.currentQuotation.coverage, rows: 3 },
            { id: 'requirements', label: 'Απαιτήσεις:', value: this.currentQuotation.requirements, rows: 3 },
            { id: 'notes', label: 'Σημειώσεις:', value: this.currentQuotation.notes, rows: 2 }
        ];

        fields.forEach(field => {
            const fieldDiv = document.createElement('div');
            fieldDiv.style.cssText = 'margin-bottom: 15px;';

            const label = document.createElement('label');
            label.textContent = field.label;
            label.style.cssText = 'display: block; color: #b0bec5; margin-bottom: 5px; font-weight: 500;';

            const textarea = document.createElement('textarea');
            textarea.id = field.id;
            textarea.value = field.value || '';
            textarea.rows = field.rows;
            textarea.style.cssText = `
                width: 100%;
                padding: 10px;
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                color: #ffffff;
                font-size: 14px;
                font-family: inherit;
                resize: vertical;
            `;

            fieldDiv.appendChild(label);
            fieldDiv.appendChild(textarea);
            section.appendChild(fieldDiv);
        });

        return section;
    },

    // Create products section
    createProductsSection() {
        const section = document.createElement('div');
        section.style.cssText = 'padding: 25px;';

        const title = document.createElement('h3');
        title.textContent = '[PKG] Προϊόντα';
        title.style.cssText = `
            color: #0288d1;
            margin: 0 0 15px 0;
            font-size: 18px;
            font-weight: 600;
        `;
        section.appendChild(title);

        // Product search
        const searchContainer = document.createElement('div');
        searchContainer.style.cssText = 'margin-bottom: 20px;';

        const searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.id = 'productSearch';
        searchInput.placeholder = '[SEARCH] Αναζήτηση προϊόντος...';
        searchInput.style.cssText = `
            width: 100%;
            padding: 12px 15px;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 8px;
            color: #ffffff;
            font-size: 16px;
        `;
        searchInput.oninput = (e) => this.filterProducts(e.target.value);

        searchContainer.appendChild(searchInput);
        section.appendChild(searchContainer);

        // Available products list (collapsed by default)
        const availableProductsDiv = document.createElement('div');
        availableProductsDiv.id = 'availableProducts';
        availableProductsDiv.style.cssText = 'display: none; max-height: 300px; overflow-y: auto; margin-bottom: 20px;';
        section.appendChild(availableProductsDiv);

        // Hide Prices checkbox
        const hidePricesDiv = document.createElement('div');
        hidePricesDiv.style.cssText = `
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            gap: 10px;
        `;

        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.id = 'hidePricesCheckbox';
        checkbox.checked = this.hidePrices;
        checkbox.style.cssText = 'width: 18px; height: 18px; cursor: pointer;';
        checkbox.onchange = () => {
            this.hidePrices = checkbox.checked;
            this.updatePricesDisplay();
        };

        const label = document.createElement('label');
        label.htmlFor = 'hidePricesCheckbox';
        label.textContent = '[LOCK] Απόκρυψη Τιμών';
        label.style.cssText = 'color: #ffffff; cursor: pointer; user-select: none; font-weight: 500;';

        hidePricesDiv.appendChild(checkbox);
        hidePricesDiv.appendChild(label);
        section.appendChild(hidePricesDiv);

        // KLS Visibility checkbox (only for admin/manager/apothikarios)
        if (typeof Auth !== 'undefined' && Auth.hasPermission('quotations.create')) {
            const klsDiv = document.createElement('div');
            klsDiv.style.cssText = `
                margin-bottom: 20px;
                display: flex;
                align-items: center;
                gap: 10px;
                padding: 12px;
                background: rgba(255, 152, 0, 0.1);
                border: 1px solid rgba(255, 152, 0, 0.3);
                border-radius: 8px;
            `;

            const klsCheckbox = document.createElement('input');
            klsCheckbox.type = 'checkbox';
            klsCheckbox.id = 'klsVisibleCheckbox';
            klsCheckbox.checked = this.klsVisible;
            klsCheckbox.style.cssText = 'width: 20px; height: 20px; cursor: pointer; accent-color: #ff9800;';
            klsCheckbox.onchange = () => {
                this.klsVisible = klsCheckbox.checked;
            };

            const klsLabel = document.createElement('label');
            klsLabel.htmlFor = 'klsVisibleCheckbox';
            klsLabel.innerHTML = `
                <span style="color: #ff9800; font-weight: 600;"> ΚΛΣ</span>
                <span style="color: #b0bec5; font-size: 13px; margin-left: 8px;">(Ορατή στο Κέντρο Λήψης Σημάτων)</span>
            `;
            klsLabel.style.cssText = 'cursor: pointer; user-select: none; flex: 1;';

            klsDiv.appendChild(klsCheckbox);
            klsDiv.appendChild(klsLabel);
            section.appendChild(klsDiv);
        }

        // Selected products
        const selectedTitle = document.createElement('h4');
        selectedTitle.textContent = 'Επιλεγμένα Προϊόντα:';
        selectedTitle.style.cssText = `
            color: #0288d1;
            margin: 0 0 15px 0;
            font-size: 16px;
            font-weight: 600;
        `;
        section.appendChild(selectedTitle);

        const selectedProductsDiv = document.createElement('div');
        selectedProductsDiv.id = 'selectedProductsList';
        section.appendChild(selectedProductsDiv);

        // Display selected products
        this.displaySelectedProducts();

        // Total
        const totalDiv = document.createElement('div');
        totalDiv.id = 'quotationTotalSection';
        totalDiv.style.cssText = `
            margin-top: 25px;
            padding-top: 20px;
            border-top: 2px solid rgba(2, 136, 209, 0.3);
        `;
        section.appendChild(totalDiv);

        this.updateTotal();

        return section;
    },

    // Filter products for search
    filterProducts(query) {
        const availableDiv = document.getElementById('availableProducts');
        if (!availableDiv) return;

        if (!query || query.trim() === '') {
            availableDiv.style.display = 'none';
            availableDiv.innerHTML = '';
            return;
        }

        const lowerQuery = query.toLowerCase();
        const filtered = this.products.filter(p => {
            const name = (p.name || '').toLowerCase();
            const code = (p.code || '').toLowerCase();
            const description = (p.description || '').toLowerCase();
            return name.includes(lowerQuery) || code.includes(lowerQuery) || description.includes(lowerQuery);
        });

        if (filtered.length === 0) {
            availableDiv.style.display = 'block';
            availableDiv.innerHTML = `
                <div style="text-align: center; padding: 20px; color: #b0bec5;">
                    Δεν βρέθηκαν προϊόντα
                </div>
            `;
            return;
        }

        availableDiv.style.display = 'block';
        availableDiv.innerHTML = '';

        filtered.forEach(product => {
            // Check if already selected
            const alreadySelected = this.selectedProducts.some(sp => sp.product.id === product.id);

            const productCard = document.createElement('div');
            productCard.style.cssText = `
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                padding: 12px;
                margin-bottom: 8px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                ${alreadySelected ? 'opacity: 0.5;' : 'cursor: pointer;'}
            `;

            if (!alreadySelected) {
                productCard.onmouseover = () => productCard.style.background = 'rgba(2, 136, 209, 0.1)';
                productCard.onmouseout = () => productCard.style.background = 'rgba(255, 255, 255, 0.05)';
            }

            const infoDiv = document.createElement('div');
            infoDiv.innerHTML = `
                <div style="color: #ffffff; font-weight: 600;">${Utils.escapeHtml(product.name)}</div>
                <div style="color: #b0bec5; font-size: 13px;">${Utils.escapeHtml(product.code || '')} ${Utils.escapeHtml(product.description || '')}</div>
            `;

            const addBtn = document.createElement('button');
            addBtn.innerHTML = alreadySelected ? '' : '+';
            addBtn.disabled = alreadySelected;
            addBtn.style.cssText = `
                padding: 8px 16px;
                background: ${alreadySelected ? 'rgba(76, 175, 80, 0.3)' : '#1976d2'};
                border: none;
                border-radius: 6px;
                color: #ffffff;
                font-size: 18px;
                font-weight: bold;
                cursor: ${alreadySelected ? 'not-allowed' : 'pointer'};
            `;

            if (!alreadySelected) {
                addBtn.onclick = (e) => {
                    e.stopPropagation();
                    this.addProduct(product);
                };
            }

            productCard.appendChild(infoDiv);
            productCard.appendChild(addBtn);
            availableDiv.appendChild(productCard);
        });
    },

    // Add product to selection
    addProduct(product) {
        console.log('[CLIP] Quotation Modal: Adding product:', product.id);

        Utils.vibrate(30);

        // Add to selected products
        this.selectedProducts.push({
            product: product,
            colors: { 'Λευκό': 0, 'Μαύρο': 0, 'Universal': 0 },
            quantity: 0,
            unit_price: product.unit_price || 0,
            line_total: 0
        });

        // Clear search
        const searchInput = document.getElementById('productSearch');
        if (searchInput) {
            searchInput.value = '';
            this.filterProducts('');
        }

        // Refresh display
        this.displaySelectedProducts();
        this.updateTotal();
    },

    // Display selected products
    displaySelectedProducts() {
        const container = document.getElementById('selectedProductsList');
        if (!container) return;

        if (this.selectedProducts.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; padding: 40px 20px; color: #b0bec5;">
                    <div style="font-size: 48px; margin-bottom: 15px;"></div>
                    <div>Δεν έχουν επιλεγεί προϊόντα</div>
                    <div style="font-size: 14px; margin-top: 10px;">Αναζητήστε και προσθέστε προϊόντα</div>
                </div>
            `;
            return;
        }

        container.innerHTML = '';

        this.selectedProducts.forEach((item, index) => {
            const card = this.createSelectedProductCard(item, index);
            container.appendChild(card);
        });
    },

    // Create selected product card
    createSelectedProductCard(item, index) {
        const card = document.createElement('div');
        card.style.cssText = `
            background: rgba(26, 47, 69, 0.5);
            border: 1px solid rgba(2, 136, 209, 0.3);
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
        `;

        // Header: Product name + Remove button
        const header = document.createElement('div');
        header.style.cssText = 'display: flex; justify-content: space-between; align-items: start; margin-bottom: 12px;';

        const nameDiv = document.createElement('div');
        nameDiv.innerHTML = `
            <div style="color: #ffffff; font-size: 16px; font-weight: 600; margin-bottom: 5px;">
                ${Utils.escapeHtml(item.product.name)}
            </div>
            <div style="color: #b0bec5; font-size: 14px;">
                ${Utils.escapeHtml(item.product.description || item.product.code || '')}
            </div>
        `;

        const removeBtn = document.createElement('button');
        removeBtn.innerHTML = '[X]';
        removeBtn.style.cssText = `
            background: rgba(244, 67, 54, 0.2);
            border: 1px solid #f44336;
            color: #f44336;
            padding: 8px 12px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 16px;
        `;
        removeBtn.onclick = () => this.removeProduct(index);

        header.appendChild(nameDiv);
        header.appendChild(removeBtn);
        card.appendChild(header);

        // Colors section
        const colorsDiv = document.createElement('div');
        colorsDiv.style.cssText = `
            background: rgba(0, 0, 0, 0.2);
            border-radius: 6px;
            padding: 12px;
        `;

        const colorOptions = ['Λευκό', 'Μαύρο', 'Universal'];
        const colorEmojis = { 'Λευκό': '', 'Μαύρο': '', 'Universal': '' };

        colorOptions.forEach(color => {
            const colorRow = document.createElement('div');
            colorRow.style.cssText = 'display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;';

            const colorLabel = document.createElement('span');
            colorLabel.textContent = `${colorEmojis[color]} ${color}:`;
            colorLabel.style.cssText = 'color: #ffffff; flex: 1;';

            const controlsDiv = document.createElement('div');
            controlsDiv.style.cssText = 'display: flex; align-items: center; gap: 10px;';

            const minusBtn = document.createElement('button');
            minusBtn.textContent = '-';
            minusBtn.style.cssText = `
                width: 32px;
                height: 32px;
                background: rgba(255, 255, 255, 0.1);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 4px;
                color: #ffffff;
                cursor: pointer;
                font-size: 18px;
                font-weight: bold;
            `;
            minusBtn.onclick = () => this.updateColorQuantity(index, color, -1);

            const qtySpan = document.createElement('span');
            qtySpan.textContent = item.colors[color] || 0;
            qtySpan.style.cssText = 'color: #0288d1; font-weight: 600; min-width: 30px; text-align: center;';

            const plusBtn = document.createElement('button');
            plusBtn.textContent = '+';
            plusBtn.style.cssText = `
                width: 32px;
                height: 32px;
                background: #1976d2;
                border: none;
                border-radius: 4px;
                color: #ffffff;
                cursor: pointer;
                font-size: 18px;
                font-weight: bold;
            `;
            plusBtn.onclick = () => this.updateColorQuantity(index, color, 1);

            controlsDiv.appendChild(minusBtn);
            controlsDiv.appendChild(qtySpan);
            controlsDiv.appendChild(plusBtn);

            colorRow.appendChild(colorLabel);
            colorRow.appendChild(controlsDiv);
            colorsDiv.appendChild(colorRow);
        });

        card.appendChild(colorsDiv);

        // Total quantity
        const totalQty = Object.values(item.colors).reduce((sum, qty) => sum + qty, 0);

        const qtyDiv = document.createElement('div');
        qtyDiv.style.cssText = 'margin-top: 10px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.1);';
        qtyDiv.innerHTML = `
            <div style="color: #b0bec5; font-size: 13px; margin-bottom: 5px;">
                [PKG] Σύνολο: ${totalQty} τεμ.
            </div>
            <div class="price-display" style="color: #b0bec5; font-size: 13px;">
                Τιμή μονάδας: ${Utils.formatCurrency(item.unit_price)} × ${totalQty} = <span style="color: #4caf50; font-weight: 600; font-size: 16px;">${Utils.formatCurrency(item.line_total)}</span>
            </div>
        `;

        card.appendChild(qtyDiv);

        return card;
    },

    // Update color quantity
    updateColorQuantity(productIndex, color, delta) {
        const item = this.selectedProducts[productIndex];
        if (!item) return;

        const currentQty = item.colors[color] || 0;
        const newQty = Math.max(0, currentQty + delta);

        item.colors[color] = newQty;

        // Recalculate
        item.quantity = Object.values(item.colors).reduce((sum, qty) => sum + qty, 0);
        item.line_total = item.quantity * item.unit_price;

        // Refresh display
        this.displaySelectedProducts();
        this.updateTotal();
    },

    // Remove product
    removeProduct(index) {
        console.log('[CLIP] Quotation Modal: Removing product at index:', index);

        Utils.vibrate(30);

        const confirmed = confirm('Αφαίρεση προϊόντος από την προσφορά;');
        if (!confirmed) return;

        this.selectedProducts.splice(index, 1);

        this.displaySelectedProducts();
        this.updateTotal();
    },

    // Update total amount
    updateTotal() {
        const totalDiv = document.getElementById('quotationTotalSection');
        if (!totalDiv) return;

        const totalAmount = this.selectedProducts.reduce((sum, item) => sum + item.line_total, 0);

        totalDiv.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <strong style="color: #0288d1; font-size: 20px;">ΣΥΝΟΛΟ:</strong>
                <strong class="price-display" style="color: #4caf50; font-size: 24px;">${Utils.formatCurrency(totalAmount)}</strong>
            </div>
        `;

        // Update prices visibility
        this.updatePricesDisplay();
    },

    // Update prices display (hide/show)
    updatePricesDisplay() {
        const priceElements = document.querySelectorAll('.price-display');
        priceElements.forEach(el => {
            el.style.visibility = this.hidePrices ? 'hidden' : 'visible';
        });
    },

    // Change customer
    changeCustomer() {
        CustomerPickerModal.show((customer) => {
            this.selectedCustomer = customer;
            this.currentQuotation.customer_id = customer.id;
            this.currentQuotation.customer_name = customer.name;
            this.currentQuotation.attention_to = customer.name;

            // Refresh modal
            this.hide();
            this.showModal();
        });
    },

    // Create footer
    createFooter() {
        const footer = document.createElement('div');
        footer.style.cssText = `
            padding: 20px 25px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            gap: 12px;
        `;

        // Save button
        const saveBtn = document.createElement('button');
        saveBtn.innerHTML = 'Αποθηκευση';
        saveBtn.style.cssText = `
            flex: 1;
            padding: 14px;
            background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
            border: none;
            color: #ffffff;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            box-shadow: 0 4px 12px rgba(76, 175, 80, 0.3);
        `;
        saveBtn.onclick = () => this.saveQuotation();

        // PDF button
        const pdfBtn = document.createElement('button');
        pdfBtn.innerHTML = 'PDF';
        pdfBtn.style.cssText = `
            flex: 1;
            padding: 14px;
            background: linear-gradient(135deg, #ff9800 0%, #f57c00 100%);
            border: none;
            color: #ffffff;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            box-shadow: 0 4px 12px rgba(255, 152, 0, 0.3);
        `;
        pdfBtn.onclick = () => this.generatePDF();

        // Cancel button
        const cancelBtn = document.createElement('button');
        cancelBtn.innerHTML = 'Ακυρωση';
        cancelBtn.style.cssText = `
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
        `;
        cancelBtn.onclick = () => this.confirmClose();

        footer.appendChild(saveBtn);
        footer.appendChild(pdfBtn);
        footer.appendChild(cancelBtn);

        return footer;
    },

    // Save quotation
    async saveQuotation() {
        console.log('Quotation Modal: Saving quotation...');

        // Validation
        if (!this.selectedCustomer) {
            Utils.showToast('Επιλέξτε πελάτη', 'error');
            return;
        }

        if (this.selectedProducts.length === 0) {
            Utils.showToast('Προσθέστε τουλάχιστον ένα προϊόν', 'error');
            return;
        }

        Utils.showLoading();

        try {
            // Gather data
            const formData = {
                quote_number: this.currentQuotation.quote_number || 'ΝΕΑ',
                customer_id: this.selectedCustomer.id,
                customer_name: this.selectedCustomer.name,
                attention_to: document.getElementById('attentionTo')?.value || '',
                subject: document.getElementById('subject')?.value || '',
                coverage: document.getElementById('coverage')?.value || '',
                requirements: document.getElementById('requirements')?.value || '',
                notes: document.getElementById('notes')?.value || '',
                date: this.currentQuotation.date || new Date().toISOString().split('T')[0],
                status: document.getElementById('quotationStatus')?.value || 'active',
                kls_visible: this.klsVisible ? 1 : 0,
                total_amount: this.selectedProducts.reduce((sum, item) => sum + item.line_total, 0),
                items: this.selectedProducts.map(item => ({
                    product_id: item.product.id,
                    product_code: item.product.code,
                    product_name: item.product.name,
                    description: item.product.description,
                    colors: JSON.stringify(item.colors),
                    quantity: item.quantity,
                    unit_price: item.unit_price,
                    line_total: item.line_total
                }))
            };

            let result;
            if (this.isEditMode) {
                // Update existing
                result = await API.updateQuotation(this.currentQuotation.id, formData);
            } else {
                // Create new
                result = await API.createQuotation(formData);
            }

            // Save to database
            await Database.saveQuotation(result);

            // AUTO-BACKUP: Trigger backup after successful save
            if (typeof API !== 'undefined' && API.createBackup) {
                API.createBackup()
                    .then(res => console.log('Auto-backup after quotation save:', res.message || 'success'))
                    .catch(err => console.log('Auto-backup skipped:', err.message));
            }

            Utils.hideLoading();
            Utils.showToast(this.isEditMode ? 'Προσφορά ενημερώθηκε' : 'Προσφορά δημιουργήθηκε', 'success');

            // Refresh quotations list
            if (typeof Quotations !== 'undefined') {
                await Quotations.loadQuotations();
            }

            // Close modal
            this.hide();

        } catch (error) {
            console.error('Quotation Modal: Save error:', error);
            Utils.hideLoading();
            Utils.showToast('Σφάλμα αποθήκευσης', 'error');
        }
    },

    // Generate PDF
    async generatePDF() {
        console.log('Quotation Modal: Generating PDF...');

        // Must save first if new or has changes
        if (!this.currentQuotation.id) {
            Utils.showToast('Αποθηκευστε πρωτα την προσφορα', 'warning');
            return;
        }

        Utils.showLoading();

        try {
            // Call API to generate PDF
            const response = await API.generateQuotationPDF(this.currentQuotation.id, this.hidePrices);

            if (response.success && response.pdf_url) {
                // Open PDF in new tab/download
                const fullUrl = Config.API_BASE + response.pdf_url;
                window.open(fullUrl, '_blank');
                
                Utils.showToast('PDF δημιουργηθηκε', 'success');
            } else {
                throw new Error(response.detail || 'PDF generation failed');
            }

        } catch (error) {
            console.error('Quotation Modal: PDF error:', error);
            Utils.showToast('Σφαλμα δημιουργιας PDF', 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    // Confirm close (check for unsaved changes)
    confirmClose() {
        // For now, just close
        // TODO: Check for unsaved changes
        const confirmed = confirm('Κλείσιμο χωρίς αποθήκευση;');
        if (confirmed) {
            this.hide();
        }
    },

    // Hide modal
    hide() {
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
            this.currentQuotation = null;
            this.selectedCustomer = null;
            this.selectedProducts = [];
            this.hidePrices = false;
            this.klsVisible = false;
            this.isEditMode = false;
            console.log('Quotation Modal: Modal closed');
        }
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = QuotationModal;
}