// Product Form Modal
// Create/Edit product with auto-backup and offline support

const ProductForm = {
    modalElement: null,
    currentProduct: null,
    isEditMode: false,
    onSaveCallback: null,

    // Show form (create or edit)
    show(product = null, onSave = null) {
        console.log('ProductForm:', product ? 'Edit' : 'Create', 'mode');

        this.currentProduct = product;
        this.isEditMode = !!product;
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
            max-width: 550px;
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
            background: linear-gradient(135deg, #ff9800 0%, #f57c00 100%);
            display: flex;
            justify-content: space-between;
            align-items: center;
        `;

        header.innerHTML = `
            <h2 style="color: #ffffff; margin: 0; font-size: 20px; font-weight: 600;">
                ${this.isEditMode ? 'Επεξεργασια Προϊοντος' : 'Νεο Προϊον'}
            </h2>
            <button id="productFormClose" style="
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

        const product = this.currentProduct || {};

        body.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 18px;">
                <!-- Name -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Ονομα Προϊοντος *
                    </label>
                    <input type="text" id="productName" value="${product.name || ''}" 
                        placeholder="Ονομα προϊοντος"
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

                <!-- Brand & Model Row -->
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px;">
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            Brand
                        </label>
                        <input type="text" id="productBrand" value="${product.brand || ''}" 
                            placeholder="π.χ. Hikvision"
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
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            Model
                        </label>
                        <input type="text" id="productModel" value="${product.model || ''}" 
                            placeholder="π.χ. DS-2CD2143"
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
                </div>

                <!-- Category & SKU Row -->
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px;">
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            Κατηγορια
                        </label>
                        <select id="productCategory" style="
                            width: 100%;
                            padding: 14px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #ffffff;
                            font-size: 15px;
                            box-sizing: border-box;
                        ">
                            <option value="">-- Επιλογη --</option>
                            <option value="Καμερες" ${product.category === 'Καμερες' ? 'selected' : ''}>Καμερες</option>
                            <option value="DVR/NVR" ${product.category === 'DVR/NVR' ? 'selected' : ''}>DVR/NVR</option>
                            <option value="Συναγερμοι" ${product.category === 'Συναγερμοι' ? 'selected' : ''}>Συναγερμοι</option>
                            <option value="Access Control" ${product.category === 'Access Control' ? 'selected' : ''}>Access Control</option>
                            <option value="Καλωδια" ${product.category === 'Καλωδια' ? 'selected' : ''}>Καλωδια</option>
                            <option value="Τροφοδοτικα" ${product.category === 'Τροφοδοτικα' ? 'selected' : ''}>Τροφοδοτικα</option>
                            <option value="Αλλο" ${product.category === 'Αλλο' ? 'selected' : ''}>Αλλο</option>
                        </select>
                    </div>
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            SKU
                        </label>
                        <input type="text" id="productSku" value="${product.sku || ''}" 
                            placeholder="Κωδικος SKU"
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
                </div>

                <!-- Prices Row -->
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px;">
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            Τιμη Αγορας (EUR)
                        </label>
                        <input type="number" id="productPurchasePrice" 
                            value="${product.purchase_price || ''}" 
                            placeholder="0.00"
                            step="0.01"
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
                    <div>
                        <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                            Τιμη Πωλησης (EUR)
                        </label>
                        <input type="number" id="productSalePrice" 
                            value="${product.sale_price || ''}" 
                            placeholder="0.00"
                            step="0.01"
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
                </div>

                <!-- Stock -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Αποθεμα
                    </label>
                    <input type="number" id="productStock" 
                        value="${product.stock_quantity || 0}" 
                        placeholder="0"
                        min="0"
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

                <!-- Description -->
                <div>
                    <label style="display: block; color: #b0bec5; font-size: 13px; margin-bottom: 8px;">
                        Περιγραφη
                    </label>
                    <textarea id="productDescription" rows="3" 
                        placeholder="Περιγραφη προϊοντος..."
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
                        ">${product.description || ''}</textarea>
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
            <button id="productFormCancel" style="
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
            <button id="productFormSave" style="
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
        document.getElementById('productFormClose').onclick = () => this.hide();
        document.getElementById('productFormCancel').onclick = () => this.hide();
        document.getElementById('productFormSave').onclick = () => this.save();

        // Focus first input
        document.getElementById('productName').focus();
    },

    // Save product with offline support
    async save() {
        const name = document.getElementById('productName').value.trim();

        // Validation
        if (!name) {
            Utils.showToast('Το ονομα ειναι υποχρεωτικο', 'error');
            return;
        }

        const data = {
            name: name,
            brand: document.getElementById('productBrand').value.trim(),
            model: document.getElementById('productModel').value.trim(),
            category: document.getElementById('productCategory').value,
            sku: document.getElementById('productSku').value.trim(),
            purchase_price: parseFloat(document.getElementById('productPurchasePrice').value) || 0,
            sale_price: parseFloat(document.getElementById('productSalePrice').value) || 0,
            stock_quantity: parseInt(document.getElementById('productStock').value) || 0,
            description: document.getElementById('productDescription').value.trim(),
        };

        // Check if offline - use SyncManager queue
        if (!Utils.isOnline() && typeof SyncManager !== 'undefined') {
            console.log('ProductForm: Offline - queuing operation');
            
            const operationType = this.isEditMode 
                ? SyncManager.OPERATIONS.UPDATE_PRODUCT 
                : SyncManager.OPERATIONS.CREATE_PRODUCT;
            
            await SyncManager.queueOperation(
                operationType,
                data,
                this.isEditMode ? this.currentProduct.id : null
            );

            // Save locally
            const localProduct = {
                ...data,
                id: this.isEditMode ? this.currentProduct.id : Date.now(),
                _pending: true
            };
            
            const products = await Database.getProducts();
            if (this.isEditMode) {
                const idx = products.findIndex(p => p.id === this.currentProduct.id);
                if (idx >= 0) products[idx] = localProduct;
            } else {
                products.push(localProduct);
            }
            await Database.saveProducts(products);

            Utils.showToast(
                this.isEditMode ? 'Προιον αποθηκευτηκε (offline)' : 'Προιον δημιουργηθηκε (offline)',
                'warning'
            );

            if (typeof Products !== 'undefined') {
                await Products.loadProducts();
            }
            this.hide();
            return;
        }

        // Online - save directly
        Utils.showLoading();

        try {
            let result;

            if (this.isEditMode) {
                result = await API.updateProduct(this.currentProduct.id, data);
                Utils.showToast('Προϊον ενημερωθηκε', 'success');
            } else {
                result = await API.createProduct(data);
                Utils.showToast('Προϊον δημιουργηθηκε', 'success');
            }

            // AUTO-BACKUP
            if (typeof API !== 'undefined' && API.createBackup) {
                API.createBackup()
                    .then(res => console.log('Auto-backup after product save:', res.message || 'success'))
                    .catch(err => console.log('Auto-backup skipped:', err.message));
            }

            if (this.onSaveCallback) {
                this.onSaveCallback(result);
            }

            if (typeof Products !== 'undefined') {
                await Products.loadProducts();
            }

            this.hide();

        } catch (error) {
            console.error('ProductForm save error:', error);
            
            // If network error, queue for later
            if (typeof SyncManager !== 'undefined') {
                const operationType = this.isEditMode 
                    ? SyncManager.OPERATIONS.UPDATE_PRODUCT 
                    : SyncManager.OPERATIONS.CREATE_PRODUCT;
                await SyncManager.queueOperation(operationType, data, this.isEditMode ? this.currentProduct.id : null);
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
        this.currentProduct = null;
        this.isEditMode = false;
        this.onSaveCallback = null;
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ProductForm;
}
