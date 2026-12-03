// QuickScan Module - With OCR Text Recognition (FIXED)

const QuickScan = {
    html5QrCode: null,
    isScanning: false,
    modalElement: null,
    libraryLoaded: false,
    tesseractLoaded: false,
    
    // Current session data
    session: {
        product: null,
        serials: [],
        destination: 'warehouse',
        customerId: null,
        customerName: null
    },

    // Brand patterns for recognition
    patterns: {
        // Brand detection from text
        brands: [
            { regex: /hikvision/i, brand: 'Hikvision' },
            { regex: /dahua/i, brand: 'Dahua' },
            { regex: /ajax/i, brand: 'Ajax' },
            { regex: /ezviz/i, brand: 'EZVIZ' },
            { regex: /uniview/i, brand: 'Uniview' },
            { regex: /tiandy/i, brand: 'Tiandy' },
        ],
        // Model patterns - ΑΥΤΑ είναι PRODUCTS
        models: [
            { regex: /\b(DS-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Hikvision' },
            { regex: /\b(DH-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(IPC-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(NVR[0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(XVR[0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(HAC-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(DHI-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(SSJ\d{3,}[A-Z]*)/i, brand: 'Ajax' },
        ],
        // Serial patterns - ΜΟΝΟ serials, ΟΧΙ ημερομηνίες
        serials: [
            // Hikvision: Γράμμα + 8+ αριθμοί (K49350869)
            { regex: /(?:S(?:erial)?\.?\s*(?:No)?\.?:?\s*)([A-Z]\d{8,})/i, brand: 'Hikvision', priority: 1 },
            { regex: /\b([A-Z]\d{8,})\b/i, brand: 'Hikvision', priority: 2 },
            
            // Ajax: 2 νούμερα + hex (311481f21b1) - τουλάχιστον 10 χαρακτήρες
            { regex: /\b(\d{2}[a-f0-9]{8,})\b/i, brand: 'Ajax', priority: 1 },
            
            // Generic S/N με label
            { regex: /(?:S\/N|SN)\s*:?\s*([A-Z0-9]{10,})/i, brand: 'Generic', priority: 1 },
        ]
    },

    // Initialize
    init() {
        console.log('QuickScan: Initialized');
    },

    // Load Tesseract OCR library
    async loadTesseract() {
        if (this.tesseractLoaded) return true;

        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = 'https://cdn.jsdelivr.net/npm/tesseract.js@4/dist/tesseract.min.js';
            script.onload = () => {
                console.log('QuickScan: Tesseract loaded');
                this.tesseractLoaded = true;
                resolve(true);
            };
            script.onerror = () => reject(new Error('Failed to load Tesseract'));
            document.head.appendChild(script);
        });
    },

    // Load scanner library
    async loadLibrary() {
        if (this.libraryLoaded || typeof Html5Qrcode !== 'undefined') {
            this.libraryLoaded = true;
            return true;
        }

        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = 'https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js';
            script.onload = () => {
                this.libraryLoaded = true;
                resolve(true);
            };
            script.onerror = () => reject(new Error('Failed to load scanner library'));
            document.head.appendChild(script);
        });
    },

    // Check if looks like a date (to EXCLUDE from serials)
    looksLikeDate(str) {
        if (/^\d{2}[\/\.\-]\d{2,4}$/.test(str)) return true;
        if (/^\d{4}[\/\.\-]\d{2}$/.test(str)) return true;
        if (/^\d{2}[\/\.\-]\d{2}[\/\.\-]\d{2,4}$/.test(str)) return true;
        if (/^\d{6,8}$/.test(str) && str.length <= 8) {
            const num = parseInt(str);
            if (num > 1012000 && num < 31122099) return true;
        }
        return false;
    },

    // Parse text from OCR - SMART per brand
    parseOCRText(text) {
        console.log('QuickScan: Parsing OCR text:', text);
        
        const result = {
            brand: null,
            model: null,
            serial: null,
            raw: text
        };

        // 1. Detect brand FIRST
        const textLower = text.toLowerCase();
        if (textLower.includes('hikvision')) {
            result.brand = 'Hikvision';
        } else if (textLower.includes('dahua')) {
            result.brand = 'Dahua';
        } else if (textLower.includes('ajax')) {
            result.brand = 'Ajax';
        }

        // 2. Parse based on brand
        if (result.brand === 'Hikvision' || result.brand === 'Dahua') {
            // HIKVISION/DAHUA: Look for "Model:" and "Serial Number:" labels
            const parsed = this.parseHikvisionDahua(text);
            result.model = parsed.model;
            result.serial = parsed.serial;
            
        } else if (result.brand === 'Ajax') {
            // AJAX: Pattern-based (no labels)
            const parsed = this.parseAjax(text);
            result.model = parsed.model;
            result.serial = parsed.serial;
            
        } else {
            // UNKNOWN: Try generic patterns
            const parsed = this.parseGeneric(text);
            result.brand = parsed.brand || 'Unknown';
            result.model = parsed.model;
            result.serial = parsed.serial;
        }

        console.log('QuickScan: Parsed result:', result);
        return result;
    },

    // Parse HIKVISION / DAHUA - Label based
    parseHikvisionDahua(text) {
        const result = { model: null, serial: null };
        
        // Model: Look for "Model" or "Model:" followed by DS-xxx or DH-xxx etc
        const modelPatterns = [
            /Model\s*:?\s*([A-Z]{2,3}-[A-Z0-9\-\/]+)/i,
            /\b(DS-[A-Z0-9][A-Z0-9\-\/]+)/i,
            /\b(DH-[A-Z0-9][A-Z0-9\-\/]+)/i,
            /\b(IPC-[A-Z0-9][A-Z0-9\-\/]+)/i,
            /\b(NVR[0-9][A-Z0-9\-\/]+)/i,
            /\b(XVR[0-9][A-Z0-9\-\/]+)/i,
            /\b(HAC-[A-Z0-9][A-Z0-9\-\/]+)/i,
        ];
        
        for (const pattern of modelPatterns) {
            const match = text.match(pattern);
            if (match) {
                result.model = match[1].trim();
                break;
            }
        }
        
        // Serial: Look for "Serial Number", "Serial No", "S/N", "SN"
        const serialPatterns = [
            /Serial\s*(?:Number|No\.?)?\s*:?\s*([A-Z][A-Z0-9]{7,})/i,
            /S\/N\s*:?\s*([A-Z][A-Z0-9]{7,})/i,
            /SN\s*:?\s*([A-Z][A-Z0-9]{7,})/i,
            /\b([A-Z]\d{8,})\b/i,  // Fallback: Letter + 8+ digits (K49350869)
        ];
        
        for (const pattern of serialPatterns) {
            const match = text.match(pattern);
            if (match) {
                const possibleSerial = match[1].trim();
                if (!this.looksLikeDate(possibleSerial) && possibleSerial.length >= 8) {
                    result.serial = possibleSerial;
                    break;
                }
            }
        }
        
        return result;
    },

    // Parse AJAX - Pattern based (no labels)
    // Model: Has J, ends with EU, has 2-3 zeros (e.g., HSJ000EU, SSJ1000EU)
    // Serial: Starts with 3 or 0, hex-like
    parseAjax(text) {
        const result = { model: null, serial: null };
        
        // Clean text - split into words/tokens
        const tokens = text.split(/[\s,;:]+/).filter(t => t.length >= 5);
        
        for (const token of tokens) {
            const clean = token.toUpperCase().trim();
            
            // Model pattern: 
            // - Contains J
            // - Ends with EU
            // - Has at least 2 zeros
            // - 3rd char or later is 0
            // Examples: HSJ000EU, SSJ1000EU, HUB2EU
            if (!result.model) {
                if (/^[A-Z]{2,4}J[0-9]*EU$/i.test(clean) || 
                    /^[A-Z]{2,4}[0-9]*EU$/i.test(clean)) {
                    // Check for zeros and J
                    if ((clean.includes('J') || clean.includes('0')) && clean.endsWith('EU')) {
                        result.model = clean;
                        continue;
                    }
                }
                // Also match Hub patterns
                if (/^HUB[0-9]*[A-Z]*$/i.test(clean)) {
                    result.model = clean;
                    continue;
                }
            }
            
            // Serial pattern:
            // - Starts with 3 or 0
            // - At least 10 characters
            // - Hex-like (numbers and a-f)
            if (!result.serial) {
                if (/^[30][0-9a-f]{9,}$/i.test(clean)) {
                    if (!this.looksLikeDate(clean)) {
                        result.serial = clean;
                    }
                }
            }
        }
        
        return result;
    },

    // Parse GENERIC - Fallback
    parseGeneric(text) {
        const result = { brand: null, model: null, serial: null };
        
        // Try to detect brand from model prefix
        if (/DS-/i.test(text)) result.brand = 'Hikvision';
        else if (/DH-|IPC-|NVR|XVR|HAC-/i.test(text)) result.brand = 'Dahua';
        
        // Model patterns
        const modelPatterns = [
            { regex: /\b(DS-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Hikvision' },
            { regex: /\b(DH-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
            { regex: /\b(IPC-[A-Z0-9][A-Z0-9\-\/]+)/i, brand: 'Dahua' },
        ];
        
        for (const p of modelPatterns) {
            const match = text.match(p.regex);
            if (match) {
                result.model = match[1].trim();
                if (!result.brand) result.brand = p.brand;
                break;
            }
        }
        
        // Serial: Letter + 8+ digits
        const serialMatch = text.match(/\b([A-Z]\d{8,})\b/i);
        if (serialMatch) {
            const s = serialMatch[1];
            if (!this.looksLikeDate(s)) {
                result.serial = s;
            }
        }
        
        return result;
    },

    // Recognize from barcode scan
    recognizeBarcode(code) {
        const trimmed = code.trim().toUpperCase();
        
        // Skip if looks like date
        if (this.looksLikeDate(trimmed)) {
            return { type: 'skip', value: trimmed };
        }
        
        // === HIKVISION MODEL ===
        if (/^DS-[A-Z0-9]/i.test(trimmed)) {
            return { type: 'model', brand: 'Hikvision', value: trimmed };
        }
        
        // === DAHUA MODEL ===
        if (/^(DH-|IPC-|NVR|XVR|HAC-|DHI-)/i.test(trimmed)) {
            return { type: 'model', brand: 'Dahua', value: trimmed };
        }
        
        // === AJAX MODEL ===
        // Pattern: 2-4 letters + J + numbers + EU (e.g., HSJ000EU, SSJ1000EU)
        // Or: HUB patterns
        if (/^[A-Z]{2,4}J[0-9]*EU$/i.test(trimmed) ||
            /^[A-Z]{2,4}[0-9]{2,}EU$/i.test(trimmed) ||
            /^HUB[0-9]*[A-Z]*$/i.test(trimmed)) {
            return { type: 'model', brand: 'Ajax', value: trimmed };
        }
        
        // === HIKVISION SERIAL ===
        // Letter + 8+ digits (K49350869)
        if (/^[A-Z]\d{8,}$/i.test(trimmed)) {
            return { type: 'serial', brand: 'Hikvision', value: trimmed };
        }
        
        // === AJAX SERIAL ===
        // Starts with 3 or 0, hex-like, at least 10 chars
        if (/^[30][0-9a-f]{9,}$/i.test(trimmed)) {
            return { type: 'serial', brand: 'Ajax', value: trimmed };
        }
        
        // === GENERIC SERIAL ===
        // Long alphanumeric (at least 10 chars)
        if (/^[A-Z0-9]{10,}$/i.test(trimmed)) {
            return { type: 'serial', brand: 'Unknown', value: trimmed };
        }
        
        // Unknown - skip if too short
        if (trimmed.length < 8) {
            return { type: 'skip', value: trimmed };
        }
        
        return { type: 'serial', brand: 'Unknown', value: trimmed };
    },

    // Reset session
    resetSession() {
        this.session = {
            product: null,
            serials: [],
            destination: 'warehouse',
            customerId: null,
            customerName: null
        };
    },

    // Show main modal
    async showModal() {
        console.log('QuickScan: Opening...');
        this.resetSession();
        this.hideModal();

        try {
            await this.loadLibrary();
            await this.loadTesseract();
        } catch (error) {
            console.error('Library load error:', error);
        }

        this.modalElement = document.createElement('div');
        this.modalElement.id = 'quickScanModal';
        this.modalElement.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: #0a1929;
            z-index: 9999;
            display: flex;
            flex-direction: column;
            overflow: hidden;
        `;

        this.modalElement.innerHTML = `
            <!-- Header -->
            <div style="
                padding: 15px 20px;
                background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                display: flex;
                justify-content: space-between;
                align-items: center;
            ">
                <div>
                    <h2 style="color: #fff; margin: 0; font-size: 18px;">Quick Scan</h2>
                    <div style="color: rgba(255,255,255,0.8); font-size: 12px;">Barcode + OCR</div>
                </div>
                <button id="qsCloseBtn" style="
                    background: rgba(255,255,255,0.2);
                    border: none;
                    color: #fff;
                    font-size: 20px;
                    padding: 8px 14px;
                    border-radius: 8px;
                    cursor: pointer;
                "></button>
            </div>

            <!-- Mode Toggle -->
            <div style="display: flex; background: #132f4c; border-bottom: 1px solid #1e3a52;">
                <button id="qsModeBarcode" class="qs-mode-btn active" style="
                    flex: 1;
                    padding: 12px;
                    background: #1976d2;
                    border: none;
                    color: #fff;
                    font-size: 14px;
                    cursor: pointer;
                ">[CHART] Barcode</button>
                <button id="qsModePhoto" class="qs-mode-btn" style="
                    flex: 1;
                    padding: 12px;
                    background: transparent;
                    border: none;
                    color: #b0bec5;
                    font-size: 14px;
                    cursor: pointer;
                "> Φωτο OCR</button>
            </div>

            <!-- Scanner/Camera Area -->
            <div style="position: relative; background: #000;">
                <div id="qsReader" style="
                    width: 100%;
                    height: 220px;
                    overflow: hidden;
                "></div>
                <video id="qsVideo" style="
                    display: none;
                    width: 100%;
                    height: 220px;
                    object-fit: cover;
                "></video>
                <canvas id="qsCanvas" style="display: none;"></canvas>
                
                <!-- Capture Button -->
                <button id="qsCaptureBtn" style="
                    display: none;
                    position: absolute;
                    bottom: 15px;
                    left: 50%;
                    transform: translateX(-50%);
                    width: 70px;
                    height: 70px;
                    border-radius: 50%;
                    background: #fff;
                    border: 4px solid #4caf50;
                    cursor: pointer;
                    box-shadow: 0 4px 15px rgba(0,0,0,0.3);
                ">
                    <div style="
                        width: 50px;
                        height: 50px;
                        border-radius: 50%;
                        background: #4caf50;
                        margin: auto;
                    "></div>
                </button>
            </div>

            <!-- Status -->
            <div id="qsStatus" style="
                padding: 10px 20px;
                background: #132f4c;
                color: #b0bec5;
                text-align: center;
                font-size: 14px;
            ">Εκκινηση καμερας...</div>

            <!-- Content Area -->
            <div style="flex: 1; overflow-y: auto; padding: 15px;">
                <!-- Product Section - ALWAYS NEW -->
                <div id="qsProductSection" style="
                    background: #132f4c;
                    border-radius: 12px;
                    padding: 15px;
                    margin-bottom: 15px;
                ">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <div style="color: #b0bec5; font-size: 12px;">ΠΡΟΪΟΝ (Model)</div>
                        <span id="qsProductBadge" style="
                            display: none;
                            background: #ff9800;
                            padding: 2px 8px;
                            border-radius: 4px;
                            font-size: 11px;
                            color: #fff;
                        ">ΝΕΟ</span>
                    </div>
                    <div id="qsProductInfo" style="color: #fff; font-size: 16px; margin-top: 8px;">
                        <span style="color: #ff9800;">Σκαναρε ετικετα...</span>
                    </div>
                    <div style="display: flex; gap: 10px; margin-top: 10px;">
                        <button id="qsEditProduct" style="
                            flex: 1;
                            padding: 10px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            color: #fff;
                            border-radius: 8px;
                            font-size: 13px;
                            cursor: pointer;
                            display: none;
                        ">️ Επεξεργασια</button>
                        <button id="qsSelectProduct" style="
                            flex: 1;
                            padding: 10px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            color: #fff;
                            border-radius: 8px;
                            font-size: 13px;
                            cursor: pointer;
                        ">Χειροκινητη Εισαγωγη</button>
                    </div>
                </div>

                <!-- Serials Section -->
                <div style="
                    background: #132f4c;
                    border-radius: 12px;
                    padding: 15px;
                    margin-bottom: 15px;
                ">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                        <div style="color: #b0bec5; font-size: 12px;">ΣΕΙΡΙΑΚΟΣ (<span id="qsSerialCount">0</span>)</div>
                        <button id="qsClearSerials" style="
                            padding: 5px 10px;
                            background: #f44336;
                            border: none;
                            color: #fff;
                            border-radius: 6px;
                            font-size: 11px;
                            cursor: pointer;
                            display: none;
                        ">Καθαρισμος</button>
                    </div>
                    <div id="qsSerialsList" style="
                        max-height: 100px;
                        overflow-y: auto;
                    ">
                        <div style="color: #64748b; font-style: italic; font-size: 14px;">
                            Κανενας σειριακος...
                        </div>
                    </div>
                    <!-- Manual Serial Input -->
                    <div style="display: flex; gap: 10px; margin-top: 10px;">
                        <input type="text" id="qsManualSerial" placeholder="Εισαγωγη serial..." style="
                            flex: 1;
                            padding: 10px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #fff;
                            font-size: 14px;
                        ">
                        <button id="qsAddSerial" style="
                            padding: 10px 15px;
                            background: #1976d2;
                            border: none;
                            color: #fff;
                            border-radius: 8px;
                            font-size: 14px;
                            cursor: pointer;
                        ">+</button>
                    </div>
                </div>

                <!-- Destination Section -->
                <div style="
                    background: #132f4c;
                    border-radius: 12px;
                    padding: 15px;
                    margin-bottom: 15px;
                ">
                    <div style="color: #b0bec5; font-size: 12px; margin-bottom: 10px;">ΠΡΟΟΡΙΣΜΟΣ</div>
                    <div style="display: flex; gap: 10px;">
                        <button id="qsDestWarehouse" style="
                            flex: 1;
                            padding: 12px;
                            background: #4caf50;
                            border: none;
                            color: #fff;
                            border-radius: 8px;
                            font-size: 14px;
                            cursor: pointer;
                        "> Αποθηκη</button>
                        <button id="qsDestCustomer" style="
                            flex: 1;
                            padding: 12px;
                            background: rgba(255,255,255,0.1);
                            border: 1px solid rgba(255,255,255,0.2);
                            color: #fff;
                            border-radius: 8px;
                            font-size: 14px;
                            cursor: pointer;
                        ">[USER] Πελατης</button>
                    </div>
                    <div id="qsCustomerSelect" style="display: none; margin-top: 10px;">
                        <select id="qsCustomerDropdown" style="
                            width: 100%;
                            padding: 12px;
                            background: #0a1929;
                            border: 1px solid #1e3a52;
                            border-radius: 8px;
                            color: #fff;
                            font-size: 14px;
                        ">
                            <option value="">-- Επιλεξτε Πελατη --</option>
                        </select>
                    </div>
                </div>

                <!-- OCR Result -->
                <div id="qsOCRResult" style="
                    display: none;
                    background: #132f4c;
                    border-radius: 12px;
                    padding: 15px;
                    margin-bottom: 15px;
                    border: 1px solid #1e3a52;
                ">
                    <div style="color: #64748b; font-size: 12px; margin-bottom: 8px;"> RAW TEXT</div>
                    <div id="qsOCRText" style="
                        color: #b0bec5;
                        font-size: 11px;
                        max-height: 60px;
                        overflow-y: auto;
                        white-space: pre-wrap;
                        font-family: monospace;
                        background: #0a1929;
                        padding: 8px;
                        border-radius: 6px;
                    "></div>
                </div>
            </div>

            <!-- Bottom Action -->
            <div style="
                padding: 15px 20px;
                background: #132f4c;
                border-top: 1px solid #1e3a52;
            ">
                <button id="qsSaveBtn" style="
                    width: 100%;
                    padding: 16px;
                    background: linear-gradient(135deg, #4caf50 0%, #388e3c 100%);
                    border: none;
                    color: #fff;
                    border-radius: 12px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                    opacity: 0.5;
                " disabled>ΑΠΟΘΗΚΕΥΣΗ</button>
            </div>
        `;

        document.body.appendChild(this.modalElement);
        this.bindEvents();
        this.loadCustomers();
        setTimeout(() => this.startScanner(), 100);
    },

    // Bind events
    bindEvents() {
        document.getElementById('qsCloseBtn').onclick = () => this.hideModal();
        document.getElementById('qsSelectProduct').onclick = () => this.showManualProductInput();
        document.getElementById('qsEditProduct').onclick = () => this.editProduct();
        document.getElementById('qsClearSerials').onclick = () => this.clearSerials();
        document.getElementById('qsAddSerial').onclick = () => this.addManualSerial();
        document.getElementById('qsManualSerial').onkeypress = (e) => {
            if (e.key === 'Enter') this.addManualSerial();
        };
        document.getElementById('qsSaveBtn').onclick = () => this.save();
        
        // Mode buttons
        document.getElementById('qsModeBarcode').onclick = () => this.setMode('barcode');
        document.getElementById('qsModePhoto').onclick = () => this.setMode('photo');
        
        // Capture button
        document.getElementById('qsCaptureBtn').onclick = () => this.capturePhoto();
        
        // Destination buttons
        document.getElementById('qsDestWarehouse').onclick = () => this.setDestination('warehouse');
        document.getElementById('qsDestCustomer').onclick = () => this.setDestination('customer');
        
        // Customer dropdown
        document.getElementById('qsCustomerDropdown').onchange = (e) => {
            const selected = e.target.options[e.target.selectedIndex];
            this.session.customerId = e.target.value ? parseInt(e.target.value) : null;
            this.session.customerName = selected.text !== '-- Επιλεξτε Πελατη --' ? selected.text : null;
            this.updateSaveButton();
        };
    },

    // Set mode
    async setMode(mode) {
        const barcodeBtn = document.getElementById('qsModeBarcode');
        const photoBtn = document.getElementById('qsModePhoto');
        const readerEl = document.getElementById('qsReader');
        const videoEl = document.getElementById('qsVideo');
        const captureBtn = document.getElementById('qsCaptureBtn');

        if (mode === 'barcode') {
            barcodeBtn.style.background = '#1976d2';
            barcodeBtn.style.color = '#fff';
            photoBtn.style.background = 'transparent';
            photoBtn.style.color = '#b0bec5';
            
            readerEl.style.display = 'block';
            videoEl.style.display = 'none';
            captureBtn.style.display = 'none';
            
            this.stopPhotoMode();
            this.startScanner();
        } else {
            photoBtn.style.background = '#ff9800';
            photoBtn.style.color = '#fff';
            barcodeBtn.style.background = 'transparent';
            barcodeBtn.style.color = '#b0bec5';
            
            readerEl.style.display = 'none';
            videoEl.style.display = 'block';
            captureBtn.style.display = 'block';
            
            this.stopScanner();
            await this.startPhotoMode();
        }
    },

    // Start photo mode
    async startPhotoMode() {
        const videoEl = document.getElementById('qsVideo');
        const statusEl = document.getElementById('qsStatus');

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } }
            });
            
            videoEl.srcObject = stream;
            await videoEl.play();
            
            statusEl.innerHTML = '<span style="color: #ff9800;">● </span>Φωτογραφισε την ετικετα';
            
        } catch (error) {
            console.error('Photo mode error:', error);
            statusEl.innerHTML = '<span style="color: #f44336;">Σφαλμα καμερας</span>';
        }
    },

    // Stop photo mode
    stopPhotoMode() {
        const videoEl = document.getElementById('qsVideo');
        if (videoEl && videoEl.srcObject) {
            videoEl.srcObject.getTracks().forEach(track => track.stop());
            videoEl.srcObject = null;
        }
    },

    // Capture photo and OCR
    async capturePhoto() {
        const videoEl = document.getElementById('qsVideo');
        const canvasEl = document.getElementById('qsCanvas');
        const statusEl = document.getElementById('qsStatus');

        if (!videoEl || !videoEl.srcObject) {
            Utils.showToast('Καμερα δεν ειναι ενεργη', 'error');
            return;
        }

        if (Utils.vibrate) Utils.vibrate(100);

        // Capture
        canvasEl.width = videoEl.videoWidth;
        canvasEl.height = videoEl.videoHeight;
        const ctx = canvasEl.getContext('2d');
        ctx.drawImage(videoEl, 0, 0);
        const imageData = canvasEl.toDataURL('image/png');

        statusEl.innerHTML = '<span style="color: #ff9800;">⏳ </span>OCR...';
        Utils.showLoading();

        try {
            if (typeof Tesseract === 'undefined') {
                throw new Error('Tesseract not loaded');
            }

            const result = await Tesseract.recognize(imageData, 'eng', {
                logger: m => {
                    if (m.status === 'recognizing text') {
                        statusEl.innerHTML = `<span style="color: #ff9800;">⏳ </span>${Math.round(m.progress * 100)}%`;
                    }
                }
            });

            Utils.hideLoading();

            const text = result.data.text;
            console.log('OCR:', text);

            // Show raw text
            document.getElementById('qsOCRResult').style.display = 'block';
            document.getElementById('qsOCRText').textContent = text;

            // Parse
            const parsed = this.parseOCRText(text);

            // Set product - SEARCH first, then create if not found
            if (parsed.model) {
                await this.setProductByModel(parsed.brand || 'Unknown', parsed.model);
            }

            // Set serial - ONLY ONE
            if (parsed.serial) {
                this.addSerial(parsed.serial);
            }

            statusEl.innerHTML = '<span style="color: #4caf50;"> </span>OCR τελειωσε';
            Utils.showToast('OCR επιτυχες!', 'success');

        } catch (error) {
            Utils.hideLoading();
            console.error('OCR error:', error);
            statusEl.innerHTML = '<span style="color: #f44336;">OCR απετυχε</span>';
            Utils.showToast('OCR error', 'error');
        }
    },

    // Set product - SEARCH by model first!
    async setProductByModel(brand, model) {
        try {
            // Search for existing product by MODEL
            const response = await fetch(`${Config.API_BASE}/api/products?search=${encodeURIComponent(model)}`);
            const data = await response.json();
            
            // Check if we found exact model match
            let existingProduct = null;
            if (data.products && data.products.length > 0) {
                // Find exact match by model
                existingProduct = data.products.find(p => 
                    p.model && p.model.toLowerCase() === model.toLowerCase()
                );
            }
            
            if (existingProduct) {
                // USE EXISTING PRODUCT
                this.session.product = {
                    id: existingProduct.id,
                    brand: existingProduct.brand,
                    model: existingProduct.model,
                    name: existingProduct.name,
                    exists: true
                };
                Utils.showToast(`Υπαρχει: ${existingProduct.brand} - ${existingProduct.model}`, 'success');
            } else {
                // CREATE NEW PRODUCT
                this.session.product = {
                    id: null,
                    brand: brand,
                    model: model,
                    name: '.', // Placeholder
                    exists: false
                };
                Utils.showToast(`Νεο: ${brand} - ${model}`, 'info');
            }
            
            this.updateProductDisplay();
            this.updateSaveButton();
            
        } catch (error) {
            console.error('Product search error:', error);
            // On error, assume new product
            this.session.product = {
                id: null,
                brand: brand,
                model: model,
                name: '.',
                exists: false
            };
            this.updateProductDisplay();
            this.updateSaveButton();
        }
    },

    // Update product display
    updateProductDisplay() {
        const infoEl = document.getElementById('qsProductInfo');
        const badgeEl = document.getElementById('qsProductBadge');
        const editBtn = document.getElementById('qsEditProduct');
        const p = this.session.product;
        
        if (p) {
            // Different badge for existing vs new
            if (p.exists) {
                badgeEl.textContent = 'ΥΠΑΡΧΕΙ';
                badgeEl.style.background = '#4caf50';
            } else {
                badgeEl.textContent = 'ΝΕΟ';
                badgeEl.style.background = '#ff9800';
            }
            
            infoEl.innerHTML = `
                <div style="font-weight: 600; font-size: 18px;">${p.brand}</div>
                <div style="color: ${p.exists ? '#4caf50' : '#ff9800'}; font-size: 15px; margin-top: 4px;">${p.model}</div>
                ${p.exists && p.name && p.name !== '.' ? `<div style="color: #b0bec5; font-size: 13px; margin-top: 2px;">${p.name}</div>` : ''}
            `;
            badgeEl.style.display = 'inline-block';
            editBtn.style.display = p.exists ? 'none' : 'block'; // Only edit if NEW
        } else {
            infoEl.innerHTML = '<span style="color: #ff9800;">Σκαναρε ετικετα...</span>';
            badgeEl.style.display = 'none';
            editBtn.style.display = 'none';
        }
    },

    // Show manual product input
    showManualProductInput() {
        const modal = document.createElement('div');
        modal.id = 'manualProductModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
            z-index: 10001;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            box-sizing: border-box;
        `;
        
        modal.innerHTML = `
            <div style="
                background: #132f4c;
                border-radius: 12px;
                width: 100%;
                max-width: 400px;
                padding: 20px;
            ">
                <h3 style="color: #fff; margin: 0 0 20px 0;">Εισαγωγη Προιοντος</h3>
                
                <div style="margin-bottom: 15px;">
                    <label style="color: #b0bec5; font-size: 12px; display: block; margin-bottom: 5px;">Brand</label>
                    <select id="manualBrand" style="
                        width: 100%;
                        padding: 12px;
                        background: #0a1929;
                        border: 1px solid #1e3a52;
                        border-radius: 8px;
                        color: #fff;
                        font-size: 14px;
                    ">
                        <option value="Hikvision">Hikvision</option>
                        <option value="Dahua">Dahua</option>
                        <option value="Ajax">Ajax</option>
                        <option value="EZVIZ">EZVIZ</option>
                        <option value="Uniview">Uniview</option>
                        <option value="Other">Αλλο</option>
                    </select>
                </div>
                
                <div style="margin-bottom: 20px;">
                    <label style="color: #b0bec5; font-size: 12px; display: block; margin-bottom: 5px;">Model *</label>
                    <input type="text" id="manualModel" placeholder="π.χ. DS-2CD2143G2-I" style="
                        width: 100%;
                        padding: 12px;
                        background: #0a1929;
                        border: 1px solid #1e3a52;
                        border-radius: 8px;
                        color: #fff;
                        font-size: 14px;
                        box-sizing: border-box;
                    ">
                </div>
                
                <div style="display: flex; gap: 10px;">
                    <button onclick="document.getElementById('manualProductModal').remove()" style="
                        flex: 1;
                        padding: 12px;
                        background: rgba(255,255,255,0.1);
                        border: 1px solid rgba(255,255,255,0.2);
                        color: #fff;
                        border-radius: 8px;
                        cursor: pointer;
                    ">Ακυρο</button>
                    <button onclick="QuickScan.saveManualProduct()" style="
                        flex: 1;
                        padding: 12px;
                        background: #4caf50;
                        border: none;
                        color: #fff;
                        border-radius: 8px;
                        cursor: pointer;
                    ">OK</button>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        document.getElementById('manualModel').focus();
    },

    // Save manual product
    saveManualProduct() {
        const brand = document.getElementById('manualBrand').value;
        const model = document.getElementById('manualModel').value.trim();
        
        if (!model) {
            Utils.showToast('Εισαγετε model', 'warning');
            return;
        }
        
        this.setProductByModel(brand, model);
        document.getElementById('manualProductModal').remove();
    },

    // Edit product
    editProduct() {
        if (!this.session.product) return;
        
        const modal = document.createElement('div');
        modal.id = 'editProductModal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
            z-index: 10001;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            box-sizing: border-box;
        `;
        
        modal.innerHTML = `
            <div style="
                background: #132f4c;
                border-radius: 12px;
                width: 100%;
                max-width: 400px;
                padding: 20px;
            ">
                <h3 style="color: #fff; margin: 0 0 20px 0;">Επεξεργασια Προιοντος</h3>
                
                <div style="margin-bottom: 15px;">
                    <label style="color: #b0bec5; font-size: 12px; display: block; margin-bottom: 5px;">Brand</label>
                    <select id="editBrand" style="
                        width: 100%;
                        padding: 12px;
                        background: #0a1929;
                        border: 1px solid #1e3a52;
                        border-radius: 8px;
                        color: #fff;
                        font-size: 14px;
                    ">
                        <option value="Hikvision" ${this.session.product.brand === 'Hikvision' ? 'selected' : ''}>Hikvision</option>
                        <option value="Dahua" ${this.session.product.brand === 'Dahua' ? 'selected' : ''}>Dahua</option>
                        <option value="Ajax" ${this.session.product.brand === 'Ajax' ? 'selected' : ''}>Ajax</option>
                        <option value="EZVIZ" ${this.session.product.brand === 'EZVIZ' ? 'selected' : ''}>EZVIZ</option>
                        <option value="Uniview" ${this.session.product.brand === 'Uniview' ? 'selected' : ''}>Uniview</option>
                        <option value="Other" ${!['Hikvision','Dahua','Ajax','EZVIZ','Uniview'].includes(this.session.product.brand) ? 'selected' : ''}>Αλλο</option>
                    </select>
                </div>
                
                <div style="margin-bottom: 20px;">
                    <label style="color: #b0bec5; font-size: 12px; display: block; margin-bottom: 5px;">Model</label>
                    <input type="text" id="editModel" value="${this.session.product.model}" style="
                        width: 100%;
                        padding: 12px;
                        background: #0a1929;
                        border: 1px solid #1e3a52;
                        border-radius: 8px;
                        color: #fff;
                        font-size: 14px;
                        box-sizing: border-box;
                    ">
                </div>
                
                <div style="display: flex; gap: 10px;">
                    <button onclick="document.getElementById('editProductModal').remove()" style="
                        flex: 1;
                        padding: 12px;
                        background: rgba(255,255,255,0.1);
                        border: 1px solid rgba(255,255,255,0.2);
                        color: #fff;
                        border-radius: 8px;
                        cursor: pointer;
                    ">Ακυρο</button>
                    <button onclick="QuickScan.saveEditedProduct()" style="
                        flex: 1;
                        padding: 12px;
                        background: #4caf50;
                        border: none;
                        color: #fff;
                        border-radius: 8px;
                        cursor: pointer;
                    ">Αποθηκευση</button>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
    },

    // Save edited product
    saveEditedProduct() {
        const brand = document.getElementById('editBrand').value;
        const model = document.getElementById('editModel').value.trim();
        
        if (!model) {
            Utils.showToast('Εισαγετε model', 'warning');
            return;
        }
        
        this.session.product.brand = brand;
        this.session.product.model = model;
        
        this.updateProductDisplay();
        document.getElementById('editProductModal').remove();
        Utils.showToast('Ενημερωθηκε', 'success');
    },

    // Set destination
    setDestination(dest) {
        this.session.destination = dest;
        
        const warehouseBtn = document.getElementById('qsDestWarehouse');
        const customerBtn = document.getElementById('qsDestCustomer');
        const customerSelect = document.getElementById('qsCustomerSelect');
        
        if (dest === 'warehouse') {
            warehouseBtn.style.background = '#4caf50';
            warehouseBtn.style.border = 'none';
            customerBtn.style.background = 'rgba(255,255,255,0.1)';
            customerBtn.style.border = '1px solid rgba(255,255,255,0.2)';
            customerSelect.style.display = 'none';
            this.session.customerId = null;
            this.session.customerName = null;
        } else {
            customerBtn.style.background = '#1976d2';
            customerBtn.style.border = 'none';
            warehouseBtn.style.background = 'rgba(255,255,255,0.1)';
            warehouseBtn.style.border = '1px solid rgba(255,255,255,0.2)';
            customerSelect.style.display = 'block';
        }
        
        this.updateSaveButton();
    },

    // Load customers
    async loadCustomers() {
        try {
            const response = await fetch(`${Config.API_BASE}/api/customers`);
            const data = await response.json();
            
            const dropdown = document.getElementById('qsCustomerDropdown');
            if (data.customers) {
                data.customers.forEach(c => {
                    const option = document.createElement('option');
                    option.value = c.id;
                    option.text = `${c.name}${c.code ? ' (' + c.code + ')' : ''}`;
                    dropdown.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load customers:', error);
        }
    },

    // Start scanner
    async startScanner() {
        const statusEl = document.getElementById('qsStatus');
        const readerEl = document.getElementById('qsReader');

        if (!readerEl || readerEl.style.display === 'none') return;

        try {
            if (typeof Html5Qrcode === 'undefined') {
                statusEl.textContent = 'Scanner not loaded';
                return;
            }

            this.html5QrCode = new Html5Qrcode("qsReader");
            const cameras = await Html5Qrcode.getCameras();

            if (!cameras || cameras.length === 0) {
                statusEl.textContent = 'Δεν βρεθηκε καμερα';
                return;
            }

            let cameraId = cameras[0].id;
            const backCamera = cameras.find(c => 
                c.label.toLowerCase().includes('back') || 
                c.label.toLowerCase().includes('rear') ||
                c.label.toLowerCase().includes('environment')
            );
            if (backCamera) cameraId = backCamera.id;

            await this.html5QrCode.start(
                cameraId,
                { fps: 10, qrbox: { width: 250, height: 150 } },
                (decodedText) => this.onBarcodeScan(decodedText),
                () => {}
            );

            this.isScanning = true;
            statusEl.innerHTML = '<span style="color: #4caf50;">● </span>Barcode scanner ενεργος';

        } catch (error) {
            console.error('Scanner error:', error);
            statusEl.innerHTML = '<span style="color: #f44336;">Σφαλμα scanner</span>';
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

    // On barcode scan
    onBarcodeScan(code) {
        console.log('Barcode:', code);
        
        if (Utils.vibrate) Utils.vibrate(50);
        
        const recognized = this.recognizeBarcode(code);
        
        if (recognized.type === 'skip') {
            Utils.showToast('Αγνοηθηκε: ' + code, 'info');
            return;
        }

        if (recognized.type === 'model') {
            this.setProductByModel(recognized.brand, recognized.value);
        } else if (recognized.type === 'serial') {
            this.addSerial(recognized.value);
        }
    },

    // Add serial
    addSerial(serial) {
        const clean = serial.trim();
        
        if (clean.length < 6) {
            Utils.showToast('Serial πολυ μικρο', 'warning');
            return;
        }
        
        if (this.looksLikeDate(clean)) {
            Utils.showToast('Μοιαζει με ημερομηνια', 'warning');
            return;
        }
        
        if (this.session.serials.find(s => s === clean)) {
            Utils.showToast('Ηδη υπαρχει', 'warning');
            return;
        }
        
        this.session.serials.push(clean);
        this.updateSerialsDisplay();
        this.updateSaveButton();
        Utils.showToast('Serial: ' + clean, 'success');
    },

    // Add manual serial
    addManualSerial() {
        const input = document.getElementById('qsManualSerial');
        const serial = input.value.trim();
        
        if (serial) {
            this.addSerial(serial);
            input.value = '';
        }
    },

    // Clear serials
    clearSerials() {
        this.session.serials = [];
        this.updateSerialsDisplay();
        this.updateSaveButton();
    },

    // Update serials display
    updateSerialsDisplay() {
        const listEl = document.getElementById('qsSerialsList');
        const countEl = document.getElementById('qsSerialCount');
        const clearBtn = document.getElementById('qsClearSerials');
        
        countEl.textContent = this.session.serials.length;
        clearBtn.style.display = this.session.serials.length > 0 ? 'block' : 'none';
        
        if (this.session.serials.length === 0) {
            listEl.innerHTML = '<div style="color: #64748b; font-style: italic; font-size: 14px;">Κανενας σειριακος...</div>';
            return;
        }
        
        listEl.innerHTML = this.session.serials.map((s, i) => `
            <div style="
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 8px 12px;
                background: rgba(76, 175, 80, 0.2);
                border-radius: 6px;
                margin-bottom: 6px;
            ">
                <span style="color: #fff;"> ${s}</span>
                <button onclick="QuickScan.removeSerial(${i})" style="
                    background: none;
                    border: none;
                    color: #f44336;
                    font-size: 18px;
                    cursor: pointer;
                ">×</button>
            </div>
        `).join('');
    },

    // Remove serial
    removeSerial(index) {
        this.session.serials.splice(index, 1);
        this.updateSerialsDisplay();
        this.updateSaveButton();
    },

    // Update save button
    updateSaveButton() {
        const btn = document.getElementById('qsSaveBtn');
        const canSave = this.session.product && 
                        this.session.serials.length > 0 &&
                        (this.session.destination === 'warehouse' || this.session.customerId);
        
        btn.disabled = !canSave;
        btn.style.opacity = canSave ? '1' : '0.5';
        
        const count = this.session.serials.length;
        btn.textContent = count > 0 ? `ΑΠΟΘΗΚΕΥΣΗ (${count})` : 'ΑΠΟΘΗΚΕΥΣΗ';
    },

    // SAVE - Creates product and serials
    async save() {
        const { product, serials, destination, customerId } = this.session;
        
        if (!product || serials.length === 0) {
            Utils.showToast('Συμπληρωστε προιον και serial', 'warning');
            return;
        }
        
        if (destination === 'customer' && !customerId) {
            Utils.showToast('Επιλεξτε πελατη', 'warning');
            return;
        }
        
        Utils.showLoading();
        
        try {
            // 1. Get or create product
            let productId = product.id;
            
            if (product.exists && product.id) {
                // Use existing product
                console.log('Using existing product:', productId);
            } else {
                // Create new product
                const productRes = await fetch(`${Config.API_BASE}/api/products`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        name: product.name || '.',
                        brand: product.brand,
                        model: product.model,
                        category: 'Security Equipment',
                        purchase_price: 0,
                        sale_price: 0
                    })
                });
                
                const productData = await productRes.json();
                productId = productData.id;
                console.log('Created new product:', productId);
            }
            
            // 2. Create serials
            let created = 0;
            
            for (const serial of serials) {
                try {
                    const res = await fetch(`${Config.API_BASE}/api/serials`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            serial_number: serial,
                            product_id: productId,
                            customer_id: destination === 'customer' ? customerId : null,
                            status: destination === 'customer' ? 'Assigned' : 'Available',
                            notes: `QuickScan ${new Date().toLocaleDateString('el-GR')}`
                        })
                    });
                    
                    if (res.ok) created++;
                } catch (e) {
                    console.error('Serial create error:', e);
                }
            }
            
            Utils.hideLoading();
            
            const dest = destination === 'customer' ? this.session.customerName : 'Αποθηκη';
            Utils.showToast(` ${product.model} + ${created} serial -> ${dest}`, 'success');
            
            this.resetSession();
            this.hideModal();
            
        } catch (error) {
            Utils.hideLoading();
            console.error('Save error:', error);
            Utils.showToast('Σφαλμα', 'error');
        }
    },

    // Hide modal
    hideModal() {
        this.stopScanner();
        this.stopPhotoMode();
        
        if (this.modalElement) {
            this.modalElement.remove();
            this.modalElement = null;
        }
        
        const modal = document.getElementById('quickScanModal');
        if (modal) modal.remove();
    }
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = QuickScan;
}
