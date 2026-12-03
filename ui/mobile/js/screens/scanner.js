// Scanner Screen Module - Full-Screen Redesign
// Three modes: Αναζήτηση | Αποθήκη | Ανάθεση

const Scanner = {
    // ── State ────────────────────────────────────
    html5QrCode:        null,   // kept for compat, unused
    isScanning:         false,
    libraryLoaded:      false,
    mode:               'search',   // 'search' | 'add' | 'assign'
    session:            [],         // [{serial, status, customer, timestamp, serialId}]
    customers:          [],
    selectedCustomerId: null,
    selectedCustomerName: null,
    currentFacingMode:  'environment',
    _lastDecoded:       null,       // debounce duplicate scans
    _videoStream:       null,       // native scanner stream
    _barcodeDetector:   null,       // BarcodeDetector instance
    _scanFrameId:       null,       // rAF handle
    _useNative:         false,      // true = BarcodeDetector path

    // ── Lifecycle ────────────────────────────────
    init() { /* called by main.js — no-op; show() is the real entry */ },

    async show() {
        this._injectStyles();
        this._render();
        this._bindEvents();
        this._applyMode();
        this._refreshLog();
        await this._loadCustomers();
        try {
            await this._startScanner();
        } catch (e) {
            this._setStatus('Αποτυχία εκκίνησης scanner', 'error');
            console.error('Scanner start error:', e);
        }
    },

    hide() {
        this._stopScanner();
    },

    // Backwards-compat: old code that calls Scanner.showModal() now navigates to the screen
    showModal(mode) {
        if (mode) this.mode = mode;
        if (typeof Navigation !== 'undefined') {
            Navigation.showScreen('scanner');
        }
    },

    // ── Styles ───────────────────────────────────
    _injectStyles() {
        if (document.getElementById('scanner-styles')) return;
        const style = document.createElement('style');
        style.id = 'scanner-styles';
        style.textContent = `
            /* Override .screen.active { display: block } for the scanner screen */
            #scannerScreen.active {
                display: flex !important;
                flex-direction: column !important;
                overflow: hidden !important;
                padding: 0 !important;
                background: #070d18 !important;
            }
            #scanReader video { object-fit: cover !important; width: 100% !important; height: 100% !important; position: absolute; top: 0; left: 0; }
            #scanReader canvas { position: absolute; top: 0; left: 0; width: 100% !important; height: 100% !important; }
            #scanReader canvas.drawingBuffer { display: none; }
            #scanReader img { display: none !important; }
            #scanReader { background: #000; }
            .scan-overlay {
                position: absolute; inset: 0; pointer-events: none; z-index: 5;
            }
            .scan-corner {
                position: absolute; width: 22px; height: 22px;
                border-color: #3b82f6; border-style: solid; border-width: 0;
                filter: drop-shadow(0 0 5px rgba(59,130,246,0.7));
            }
            .scan-corner.tl { top: 16%; left: 13%; border-top-width: 2.5px; border-left-width: 2.5px; border-radius: 4px 0 0 0; }
            .scan-corner.tr { top: 16%; right: 13%; border-top-width: 2.5px; border-right-width: 2.5px; border-radius: 0 4px 0 0; }
            .scan-corner.bl { bottom: 16%; left: 13%; border-bottom-width: 2.5px; border-left-width: 2.5px; border-radius: 0 0 0 4px; }
            .scan-corner.br { bottom: 16%; right: 13%; border-bottom-width: 2.5px; border-right-width: 2.5px; border-radius: 0 0 4px 0; }
            @keyframes scan-sweep {
                0%   { top: 16%; opacity: 1; }
                80%  { top: 82%; opacity: 1; }
                100% { top: 82%; opacity: 0; }
            }
            .scan-line {
                position: absolute; left: 13%; width: 74%; height: 2px;
                background: linear-gradient(to right, transparent, #3b82f6 25%, #60a5fa 50%, #3b82f6 75%, transparent);
                box-shadow: 0 0 12px rgba(59,130,246,0.9), 0 0 4px rgba(255,255,255,0.3);
                animation: scan-sweep 2s ease-in-out infinite;
                top: 16%;
            }
            @keyframes scan-flash { 0%{opacity:0} 15%{opacity:1} 100%{opacity:0} }
            .scan-flash {
                position: absolute; inset: 0;
                background: rgba(59,130,246,0.2);
                animation: scan-flash 0.4s ease-out forwards;
                pointer-events: none; z-index: 6; border-radius: inherit;
            }
            .mode-pill {
                flex: 1; padding: 8px 4px; border: none;
                background: transparent; color: rgba(255,255,255,0.4);
                font-size: 12px; font-weight: 500; font-family: 'Inter', sans-serif;
                cursor: pointer; border-radius: 9px; transition: all 0.2s ease;
                white-space: nowrap;
            }
            .mode-pill.active          { background: rgba(59,130,246,0.2);  color: #60a5fa;  font-weight: 600; }
            .mode-pill.active.add      { background: rgba(16,185,129,0.2); color: #34d399; }
            .mode-pill.active.assign   { background: rgba(139,92,246,0.2); color: #a78bfa; }
            .scan-log-item {
                display: flex; align-items: center; gap: 10px;
                padding: 10px 12px; border-radius: 10px; margin-bottom: 5px;
                background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.05);
                transition: background 0.15s;
            }
            .scan-log-item:hover { background: rgba(255,255,255,0.05); }
            .scan-log-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
            @keyframes slideUpSheet {
                from { transform: translateY(100%); opacity: 0; }
                to   { transform: translateY(0);    opacity: 1; }
            }
            .scan-assign-sheet {
                background: #0c1526; border-radius: 20px 20px 0 0; width: 100%;
                border-top: 1px solid rgba(255,255,255,0.08);
                animation: slideUpSheet 0.32s cubic-bezier(0.34,1.56,0.64,1);
                padding-bottom: env(safe-area-inset-bottom, 0px);
            }
            .scan-sheet-handle {
                width: 36px; height: 4px; background: rgba(255,255,255,0.12);
                border-radius: 2px; margin: 12px auto 0;
            }
        `;
        document.head.appendChild(style);
    },

    // ── Render ───────────────────────────────────
    _render() {
        const screen = document.getElementById('scannerScreen');
        if (!screen) return;

        screen.innerHTML = `
            <!-- Header — glass morphism -->
            <div style="
                background: rgba(7,13,24,0.94);
                backdrop-filter: blur(24px) saturate(180%);
                -webkit-backdrop-filter: blur(24px) saturate(180%);
                padding: 48px 16px 12px;
                border-bottom: 1px solid rgba(255,255,255,0.06);
                flex-shrink: 0;
            ">
                <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:14px;">
                    <div style="display:flex; align-items:center; gap:12px;">
                        <div style="
                            width:38px; height:38px; border-radius:11px; flex-shrink:0;
                            background: rgba(59,130,246,0.15);
                            border: 1px solid rgba(59,130,246,0.3);
                            display:flex; align-items:center; justify-content:center; font-size:18px;
                        ">📷</div>
                        <div>
                            <div style="
                                color:rgba(255,255,255,0.92); font-weight:700; font-size:16px;
                                font-family:'Inter',sans-serif; letter-spacing:-0.3px;
                            ">Σαρωτής</div>
                            <div id="scanSessionCount" style="
                                color:rgba(255,255,255,0.3); font-size:11px;
                                font-family:'Inter',sans-serif;
                            ">0 σαρώσεις</div>
                        </div>
                    </div>
                    <div style="display:flex; gap:8px;">
                        <button id="scanFlipBtn" title="Αλλαγή κάμερας" style="
                            background: rgba(255,255,255,0.06);
                            border: 1px solid rgba(255,255,255,0.1);
                            color: rgba(255,255,255,0.65);
                            width:36px; height:36px; border-radius:10px;
                            cursor:pointer; font-size:15px;
                            display:flex; align-items:center; justify-content:center;
                        ">🔄</button>
                        <button id="scanClearBtn" title="Καθαρισμός session" style="
                            background: rgba(239,68,68,0.08);
                            border: 1px solid rgba(239,68,68,0.18);
                            color: #ef4444;
                            width:36px; height:36px; border-radius:10px;
                            cursor:pointer; font-size:14px;
                            display:flex; align-items:center; justify-content:center;
                        ">🗑</button>
                    </div>
                </div>
                <!-- Mode pills — segmented control -->
                <div style="
                    display:flex; gap:2px;
                    background: rgba(255,255,255,0.04);
                    border: 1px solid rgba(255,255,255,0.07);
                    border-radius: 12px; padding: 3px;
                ">
                    <button class="mode-pill active" id="pill-search" onclick="Scanner.setMode('search')">🔍 Αναζήτηση</button>
                    <button class="mode-pill add"    id="pill-add"    onclick="Scanner.setMode('add')">📦 Αποθήκη</button>
                    <button class="mode-pill assign" id="pill-assign" onclick="Scanner.setMode('assign')">👤 Ανάθεση</button>
                </div>
            </div>

            <!-- Camera + overlay -->
            <div id="scanCameraWrap" style="position:relative; background:#000; overflow:hidden; flex-shrink:0;">
                <div id="scanReader" style="width:100%; min-height:200px;"></div>
                <div class="scan-overlay">
                    <div class="scan-corner tl"></div>
                    <div class="scan-corner tr"></div>
                    <div class="scan-corner bl"></div>
                    <div class="scan-corner br"></div>
                    <div class="scan-line"></div>
                </div>
            </div>

            <!-- Status bar -->
            <div id="scanStatus" style="
                padding: 6px 16px;
                background: rgba(7,13,24,0.88);
                backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
                color: rgba(255,255,255,0.3);
                font-size: 11px; font-family: 'Inter',sans-serif;
                text-align: center; flex-shrink: 0; letter-spacing: 0.2px;
                border-bottom: 1px solid rgba(255,255,255,0.04);
            ">Εκκίνηση κάμερας...</div>

            <!-- Scrollable body -->
            <div style="flex:1; overflow-y:auto; padding:14px; background:#070d18;">

                <!-- Result card -->
                <div id="scanResultCard" style="display:none; margin-bottom:14px;"></div>

                <!-- Customer selector (assign mode) -->
                <div id="scanCustomerPanel" style="
                    display:none; margin-bottom:14px;
                    background: rgba(139,92,246,0.07);
                    border: 1px solid rgba(139,92,246,0.2);
                    border-radius: 12px; padding: 14px;
                ">
                    <div style="
                        color: #a78bfa; font-size: 10px; font-weight: 600;
                        text-transform: uppercase; letter-spacing: 1.5px;
                        font-family: 'Inter',sans-serif; margin-bottom: 10px;
                    ">👤 Ανάθεση σε πελάτη</div>
                    <select id="scanCustomerSelect" style="
                        width:100%; padding:11px 14px;
                        background: rgba(255,255,255,0.05);
                        border: 1px solid rgba(139,92,246,0.25);
                        border-radius: 10px; color: rgba(255,255,255,0.9);
                        font-size: 14px; font-family: 'Inter',sans-serif;
                        -webkit-appearance: none; appearance: none;
                    ">
                        <option value="">— Επιλέξτε πελάτη —</option>
                    </select>
                </div>

                <!-- Session log -->
                <div>
                    <div style="
                        display:flex; justify-content:space-between; align-items:center;
                        margin-bottom: 10px;
                    ">
                        <span style="
                            color: rgba(255,255,255,0.28); font-size: 10px; font-weight: 600;
                            text-transform: uppercase; letter-spacing: 1.5px;
                            font-family: 'Inter',sans-serif;
                        ">Ιστορικό session</span>
                        <span id="scanLogCount" style="
                            background: rgba(255,255,255,0.06);
                            border: 1px solid rgba(255,255,255,0.08);
                            border-radius: 20px; padding: 2px 9px;
                            color: rgba(255,255,255,0.4);
                            font-size: 11px; font-family: 'Inter',sans-serif;
                        ">0</span>
                    </div>
                    <div id="scanLogList">
                        <div style="
                            color: rgba(255,255,255,0.2); font-size: 13px;
                            text-align: center; padding: 28px 0;
                            font-style: italic; font-family: 'Inter',sans-serif;
                        ">Σαρώστε για να ξεκινήσετε...</div>
                    </div>
                </div>
            </div>

            <!-- Footer — manual entry -->
            <div style="
                padding: 12px 16px calc(14px + env(safe-area-inset-bottom, 0px));
                background: rgba(7,13,24,0.96);
                backdrop-filter: blur(20px) saturate(180%);
                -webkit-backdrop-filter: blur(20px) saturate(180%);
                border-top: 1px solid rgba(255,255,255,0.06); flex-shrink: 0;
            ">
                <div style="display:flex; gap:8px;">
                    <input type="text" id="scanManualInput"
                        placeholder="Εισάγετε S/N χειροκίνητα..."
                        style="
                            flex:1; padding: 11px 14px;
                            background: rgba(255,255,255,0.05);
                            border: 1px solid rgba(255,255,255,0.1); border-radius: 12px;
                            color: rgba(255,255,255,0.9);
                            font-size: 14px; font-family: 'Inter',sans-serif; outline: none;
                        "
                    >
                    <button id="scanManualBtn" style="
                        padding: 11px 18px;
                        background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
                        border: none; color: #fff; border-radius: 12px;
                        font-size: 14px; font-weight: 600; cursor: pointer;
                        font-family: 'Inter',sans-serif;
                        box-shadow: 0 4px 14px rgba(59,130,246,0.35);
                        white-space: nowrap;
                    ">Σάρωση</button>
                </div>
            </div>
        `;
    },

    _bindEvents() {
        const el = (id) => document.getElementById(id);
        if (el('scanFlipBtn'))    el('scanFlipBtn').onclick    = () => this.flipCamera();
        if (el('scanClearBtn'))   el('scanClearBtn').onclick   = () => this.clearSession();
        if (el('scanManualBtn'))  el('scanManualBtn').onclick  = () => this.manualScan();
        if (el('scanManualInput')) {
            el('scanManualInput').onkeypress = (e) => { if (e.key === 'Enter') this.manualScan(); };
        }
        if (el('scanCustomerSelect')) {
            el('scanCustomerSelect').onchange = (e) => {
                const opt = e.target.selectedOptions[0];
                this.selectedCustomerId   = e.target.value ? parseInt(e.target.value) : null;
                this.selectedCustomerName = this.selectedCustomerId ? opt.text : null;
            };
        }
    },

    // ── Mode ─────────────────────────────────────
    setMode(mode) {
        this.mode = mode;
        this._applyMode();
    },

    _applyMode() {
        ['search', 'add', 'assign'].forEach(m => {
            const p = document.getElementById(`pill-${m}`);
            if (p) p.classList.remove('active');
        });
        const active = document.getElementById(`pill-${this.mode}`);
        if (active) active.classList.add('active');

        const panel = document.getElementById('scanCustomerPanel');
        if (panel) panel.style.display = this.mode === 'assign' ? 'block' : 'none';

        const hints = {
            search: 'Σαρώστε για αναζήτηση serial',
            add:    'Σαρώστε για καταχώρηση στην αποθήκη',
            assign: 'Σαρώστε για ανάθεση σε πελάτη',
        };
        this._setStatus(hints[this.mode] || '', 'loading');
    },

    // ── Camera ───────────────────────────────────

    // Entry point: prefer native BarcodeDetector (Chrome Android), fall back to html5-qrcode
    async _startScanner() {
        if (typeof BarcodeDetector !== 'undefined') {
            this._useNative = true;
            await this._startNativeScanner();
        } else {
            this._useNative = false;
            await this._loadLibrary();
            this._startQuaggaScanner();
        }
    },

    // ── Path A: native BarcodeDetector (Chrome Android / Chrome desktop) ──────
    async _startNativeScanner() {
        const readerEl = document.getElementById('scanReader');
        if (!readerEl) return;
        this._setStatus('Εκκίνηση κάμερας...', 'loading');
        try {
            // 1D barcode formats only — user works exclusively with barcodes
            const formats = ['code_128', 'code_39', 'code_93', 'ean_13', 'ean_8',
                             'upc_a', 'upc_e', 'codabar', 'itf'];
            // Filter to only formats the device actually supports
            const supported = await BarcodeDetector.getSupportedFormats().catch(() => formats);
            const usable = formats.filter(f => supported.includes(f));
            this._barcodeDetector = new BarcodeDetector({ formats: usable.length ? usable : formats });

            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: this.currentFacingMode,
                    width:  { ideal: 1280 },
                    height: { ideal: 720 },
                }
            });
            this._videoStream = stream;

            const video = document.createElement('video');
            video.id = 'scanVideo';
            video.style.cssText = 'width:100%; height:100%; object-fit:cover; display:block;';
            video.srcObject = stream;
            video.setAttribute('playsinline', '');
            video.muted = true;
            readerEl.style.minHeight = '220px';
            readerEl.innerHTML = '';
            readerEl.appendChild(video);
            await video.play();

            this.isScanning = true;
            this._setStatus('● Σαρωτής ενεργός (native) — στοχεύστε το barcode', 'ok');
            this._nativeScanLoop(video);
        } catch (err) {
            this._handleCameraError(err);
        }
    },

    _nativeScanLoop(video) {
        if (!this.isScanning) return;
        // Wait until video has enough data (readyState 2 = HAVE_CURRENT_DATA)
        if (video.readyState < 2) {
            this._scanFrameId = requestAnimationFrame(() => this._nativeScanLoop(video));
            return;
        }
        this._barcodeDetector.detect(video)
            .then(barcodes => {
                if (barcodes.length > 0) this._onDecode(barcodes[0].rawValue);
            })
            .catch(() => {})
            .finally(() => {
                if (this.isScanning) {
                    this._scanFrameId = requestAnimationFrame(() => this._nativeScanLoop(video));
                }
            });
    },

    // ── Path B: Quagga2 (iOS + browsers without BarcodeDetector) ─────────────
    // Quagga2 is a dedicated 1D barcode scanning library — far more reliable than
    // html5-qrcode on iOS WebKit where ZXing-based detection is essentially broken.
    async _loadLibrary() {
        if (this.libraryLoaded || typeof Quagga !== 'undefined') {
            this.libraryLoaded = true;
            return;
        }
        return new Promise((resolve, reject) => {
            const s = document.createElement('script');
            s.src = 'https://cdn.jsdelivr.net/npm/@ericblade/quagga2/dist/quagga.min.js';
            s.onload = () => { this.libraryLoaded = true; resolve(); };
            s.onerror = () => reject(new Error('Failed to load Quagga2'));
            document.head.appendChild(s);
        });
    },

    _startQuaggaScanner() {
        const readerEl = document.getElementById('scanReader');
        if (!readerEl || typeof Quagga === 'undefined') return;
        this._setStatus('Εκκίνηση κάμερας...', 'loading');

        // Give the container a defined height so Quagga can size the video correctly
        readerEl.style.height = '240px';
        readerEl.style.overflow = 'hidden';
        readerEl.style.position = 'relative';

        Quagga.init({
            inputStream: {
                name: 'Live',
                type: 'LiveStream',
                target: readerEl,
                constraints: {
                    facingMode: this.currentFacingMode,
                    width:  { min: 640, ideal: 1280 },
                    height: { min: 480, ideal: 720 },
                },
            },
            locator: {
                patchSize: 'medium',
                halfSample: true,
            },
            // numOfWorkers: 0 is required on iOS — WebWorkers are restricted
            numOfWorkers: typeof navigator.hardwareConcurrency !== 'undefined' && !(/iPhone|iPad/i.test(navigator.userAgent))
                ? Math.min(navigator.hardwareConcurrency - 1, 2)
                : 0,
            frequency: 10,
            decoder: {
                readers: [
                    'code_128_reader',
                    'code_39_reader',
                    'code_93_reader',
                    'ean_reader',
                    'ean_8_reader',
                    'upc_reader',
                    'upc_e_reader',
                    'codabar_reader',
                    'i2of5_reader',
                ],
            },
            locate: true,
        }, (err) => {
            if (err) {
                this._handleCameraError(err);
                return;
            }
            Quagga.start();
            this.isScanning = true;
            this._setStatus('● Σαρωτής ενεργός — στοχεύστε το barcode', 'ok');

            // Only fire when detection confidence is high enough to avoid false positives
            Quagga.onDetected((result) => {
                if (!this.isScanning) return;
                const errors = result.codeResult.decodedCodes
                    .filter(x => x.error !== undefined)
                    .map(x => x.error);
                const avgErr = errors.length > 0
                    ? errors.reduce((a, b) => a + b, 0) / errors.length
                    : 0;
                if (avgErr < 0.25) {
                    this._onDecode(result.codeResult.code);
                }
            });
        });
    },

    // ── Shared helpers ────────────────────────────────────────────────────────
    _handleCameraError(err) {
        let msg = 'Σφάλμα κάμερας';
        const s = String(err);
        if (/NotAllowed|Permission/i.test(s)) msg = 'Δεν δόθηκε άδεια κάμερας';
        else if (/NotFound/i.test(s))          msg = 'Κάμερα δεν βρέθηκε';
        else if (/NotReadable/i.test(s))       msg = 'Κάμερα χρησιμοποιείται αλλού';
        this._setStatus(msg, 'error');
        console.warn('Scanner camera error:', err);
    },

    _stopScanner() {
        this.isScanning = false;
        // Native BarcodeDetector path
        if (this._scanFrameId) { cancelAnimationFrame(this._scanFrameId); this._scanFrameId = null; }
        if (this._videoStream) { this._videoStream.getTracks().forEach(t => t.stop()); this._videoStream = null; }
        this._barcodeDetector = null;
        // Quagga2 path
        if (typeof Quagga !== 'undefined' && !this._useNative) {
            try { Quagga.stop(); } catch (e) {}
        }
    },

    async flipCamera() {
        this._stopScanner();
        this.currentFacingMode = this.currentFacingMode === 'environment' ? 'user' : 'environment';
        const label = this.currentFacingMode === 'environment' ? 'Πίσω κάμερα' : 'Μπροστά κάμερα';
        this._setStatus(`Εναλλαγή → ${label}`, 'loading');
        setTimeout(() => this._startScanner(), 250);
    },

    // ── Scan processing ──────────────────────────
    _onDecode(text) {
        const clean = text.trim();
        if (clean === this._lastDecoded) return;
        this._lastDecoded = clean;
        setTimeout(() => { this._lastDecoded = null; }, 3000);
        if (typeof Utils !== 'undefined' && Utils.vibrate) Utils.vibrate(80);
        this._flash();
        this._processScan(clean);
    },

    async _processScan(serial) {
        this._setStatus(`Αναζήτηση: ${Utils.escapeHtml(serial)}`, 'loading');
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials?search=${encodeURIComponent(serial)}`);
            const data = await resp.json();

            let record = null;
            if (data.serials && data.serials.length > 0) {
                record = data.serials.find(s =>
                    s.serial_number.toUpperCase() === serial.toUpperCase()
                ) || data.serials[0];
            }

            if (record) {
                this._showResult(record, 'found');
                this._addToSession(record.serial_number, record.status, record.customer_name, record.id);

                if (this.mode === 'assign' && this.selectedCustomerId && record.status === 'Available') {
                    await this._autoAssign(record.id, record.serial_number);
                } else if (this.mode === 'add') {
                    if (record.status === 'Available') {
                        this._setStatus('✓ Ήδη στην αποθήκη — ' + this._statusLabel(record.status), 'ok');
                    } else {
                        // Offer to restore to stock via the result card buttons
                        this._setStatus('⚠ Βρέθηκε αλλά δεν είναι διαθέσιμο — ' + this._statusLabel(record.status), 'warning');
                    }
                } else {
                    this._setStatus('✓ Βρέθηκε — ' + this._statusLabel(record.status), 'ok');
                }
            } else {
                if (this.mode === 'add') {
                    // Add mode: unknown barcode → go straight to create form
                    this._setStatus('⚠ Άγνωστο barcode — άνοιγμα φόρμας...', 'warning');
                    this._addToSession(serial, 'unknown', null, null);
                    setTimeout(() => this._createFromScan(serial), 400);
                } else {
                    this._showResult({ serial_number: serial }, 'notfound');
                    this._addToSession(serial, 'unknown', null, null);
                    this._setStatus('⚠ Δεν βρέθηκε στη βάση', 'warning');
                }
            }
        } catch (err) {
            console.error('Scanner _processScan:', err);
            this._setStatus('Σφάλμα σύνδεσης', 'error');
        }
    },

    _showResult(record, type) {
        const card = document.getElementById('scanResultCard');
        if (!card) return;

        const serial  = Utils.escapeHtml(record.serial_number || '');
        const product = Utils.escapeHtml(record.product_name  || '');
        const brand   = Utils.escapeHtml(record.manufacturer  || record.brand || '');
        const customer = Utils.escapeHtml(record.customer_name || '');
        const location = Utils.escapeHtml(record.location || '');
        const status  = record.status || 'unknown';
        const sc      = this._statusColor(status);
        const sl      = this._statusLabel(status);
        const rgb     = this._hexToRgb(sc);

        if (type === 'notfound') {
            card.innerHTML = `
                <div style="
                    background: rgba(245,158,11,0.06);
                    border: 1px solid rgba(245,158,11,0.22);
                    border-radius: 14px; padding: 16px;
                ">
                    <div style="display:flex; align-items:center; gap:12px; margin-bottom:14px;">
                        <div style="
                            width:42px; height:42px; border-radius:12px; flex-shrink:0;
                            background: rgba(245,158,11,0.12);
                            border: 1px solid rgba(245,158,11,0.25);
                            display:flex; align-items:center; justify-content:center; font-size:20px;
                        ">⚠️</div>
                        <div>
                            <div style="
                                color: #fbbf24; font-size: 10px; font-weight: 600;
                                text-transform: uppercase; letter-spacing: 1.5px;
                                font-family: 'Inter',sans-serif; margin-bottom: 3px;
                            ">Δεν βρέθηκε</div>
                            <div style="
                                color: rgba(255,255,255,0.9); font-size: 15px; font-weight: 700;
                                font-family: monospace; letter-spacing: 0.5px;
                            ">${serial}</div>
                        </div>
                    </div>
                    <button onclick="Scanner._createFromScan('${serial}')" style="
                        width:100%; padding: 11px;
                        background: rgba(245,158,11,0.12);
                        border: 1px solid rgba(245,158,11,0.3);
                        color: #fbbf24; border-radius: 10px;
                        font-size: 14px; font-weight: 600;
                        cursor: pointer; font-family: 'Inter',sans-serif;
                    ">+ Δημιουργία νέου serial</button>
                </div>`;
        } else {
            const actionBtns = this._buildActionButtons(record);
            card.innerHTML = `
                <div style="
                    background: rgba(${rgb},0.06);
                    border: 1px solid rgba(${rgb},0.22);
                    border-radius: 14px; padding: 16px;
                ">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:12px;">
                        <div style="flex:1; min-width:0;">
                            <div style="
                                color: rgba(255,255,255,0.9); font-size: 16px; font-weight: 700;
                                font-family: monospace;
                                white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
                                letter-spacing: 0.5px;
                            ">${serial}</div>
                            ${product  ? `<div style="color:rgba(255,255,255,0.55); font-size:13px; font-family:'Inter',sans-serif; margin-top:3px;">${product}</div>` : ''}
                            ${brand    ? `<div style="color:rgba(255,255,255,0.3); font-size:12px; font-family:'Inter',sans-serif;">${brand}</div>` : ''}
                        </div>
                        <div style="
                            background: rgba(${rgb},0.15); border: 1px solid rgba(${rgb},0.35); color: ${sc};
                            font-size: 11px; font-weight: 600; padding: 4px 11px; border-radius: 20px;
                            white-space: nowrap; margin-left: 12px; flex-shrink: 0;
                            font-family: 'Inter',sans-serif; letter-spacing: 0.3px;
                        ">${sl}</div>
                    </div>
                    ${customer ? `<div style="
                        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.06);
                        border-radius: 8px; padding: 8px 11px;
                        color: rgba(255,255,255,0.45); font-size: 12px;
                        font-family: 'Inter',sans-serif; margin-bottom: 10px;
                        display: flex; align-items: center; gap: 6px;
                    ">👤 <span>${customer}</span></div>` : ''}
                    ${location ? `<div style="
                        color: rgba(255,255,255,0.28); font-size: 11px;
                        font-family: 'Inter',sans-serif; margin-bottom: 10px;
                        display: flex; align-items: center; gap: 5px;
                    ">📍 <span>${location}</span></div>` : ''}
                    <div style="display:flex; gap:7px; flex-wrap:wrap;">${actionBtns}</div>
                </div>`;
        }
        card.style.display = 'block';
    },

    _buildActionButtons(record) {
        const id     = record.id;
        const status = record.status;
        const sn     = Utils.escapeHtml(record.serial_number || '');
        const btns   = [];

        btns.push(`<button onclick="Scanner._editSerial(${id})" style="
            flex:1; min-width:80px; padding: 9px 8px;
            background: rgba(251,191,36,0.1); border: 1px solid rgba(251,191,36,0.22);
            color: #fbbf24; border-radius: 10px; font-size: 12px; font-weight: 500;
            cursor: pointer; font-family: 'Inter',sans-serif;
        ">✏ Επεξεργασία</button>`);

        if (status === 'Available') {
            if (this.selectedCustomerId) {
                btns.push(`<button onclick="Scanner._assignSerial(${id})" style="
                    flex:1; min-width:80px; padding: 9px 8px;
                    background: rgba(139,92,246,0.12); border: 1px solid rgba(139,92,246,0.28);
                    color: #a78bfa; border-radius: 10px; font-size: 12px; font-weight: 500;
                    cursor: pointer; font-family: 'Inter',sans-serif;
                ">👤 Ανάθεση</button>`);
            } else {
                btns.push(`<button onclick="Scanner._assignDialog(${id},'${sn}')" style="
                    flex:1; min-width:80px; padding: 9px 8px;
                    background: rgba(139,92,246,0.12); border: 1px solid rgba(139,92,246,0.28);
                    color: #a78bfa; border-radius: 10px; font-size: 12px; font-weight: 500;
                    cursor: pointer; font-family: 'Inter',sans-serif;
                ">👤 Ανάθεση</button>`);
            }
        }

        if (status === 'Assigned') {
            btns.push(`<button onclick="Scanner._releaseSerial(${id})" style="
                flex:1; min-width:80px; padding: 9px 8px;
                background: rgba(16,185,129,0.1); border: 1px solid rgba(16,185,129,0.25);
                color: #34d399; border-radius: 10px; font-size: 12px; font-weight: 500;
                cursor: pointer; font-family: 'Inter',sans-serif;
            ">↩ Αποθήκη</button>`);
        }

        if (status === 'Faulty') {
            btns.push(`<button onclick="Scanner._releaseSerial(${id})" style="
                flex:1; min-width:80px; padding: 9px 8px;
                background: rgba(16,185,129,0.1); border: 1px solid rgba(16,185,129,0.25);
                color: #34d399; border-radius: 10px; font-size: 12px; font-weight: 500;
                cursor: pointer; font-family: 'Inter',sans-serif;
            ">↩ Επιδιορθώθηκε</button>`);
        }

        if (status !== 'Faulty') {
            btns.push(`<button onclick="Scanner._markFaulty(${id})" style="
                flex:1; min-width:80px; padding: 9px 8px;
                background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.22);
                color: #f87171; border-radius: 10px; font-size: 12px; font-weight: 500;
                cursor: pointer; font-family: 'Inter',sans-serif;
            ">⚠ Ελαττ.</button>`);
        }

        return btns.join('');
    },

    // ── Session log ──────────────────────────────
    _addToSession(serial, status, customer, serialId) {
        this.session.unshift({
            serial, status, customer, serialId,
            timestamp: new Date().toLocaleTimeString('el-GR', { hour: '2-digit', minute: '2-digit' })
        });
        this._refreshLog();
    },

    _refreshLog() {
        const list  = document.getElementById('scanLogList');
        const count = document.getElementById('scanLogCount');
        const cnt   = document.getElementById('scanSessionCount');
        if (!list) return;

        const n = this.session.length;
        if (count) count.textContent = n;
        if (cnt)   cnt.textContent   = `${n} σαρώσ${n === 1 ? 'η' : 'εις'}`;

        if (n === 0) {
            list.innerHTML = `<div style="
                color: rgba(255,255,255,0.2); font-size: 13px;
                text-align: center; padding: 28px 0;
                font-style: italic; font-family: 'Inter',sans-serif;
            ">Σαρώστε για να ξεκινήσετε...</div>`;
            return;
        }

        const available = this.session.filter(i => i.status === 'Available' && i.serialId);
        const bulkBtn = available.length >= 2
            ? `<button onclick="Scanner._bulkAssignDialog()" style="
                width: 100%; padding: 10px;
                background: rgba(139,92,246,0.1); border: 1px solid rgba(139,92,246,0.25);
                color: #a78bfa; border-radius: 10px; font-size: 13px; font-weight: 600;
                cursor: pointer; font-family: 'Inter',sans-serif; margin-bottom: 10px;
              ">👥 Μαζική Ανάθεση (${available.length} διαθέσιμα)</button>`
            : '';

        list.innerHTML = bulkBtn + this.session.map(item => `
            <div class="scan-log-item">
                <div class="scan-log-dot" style="background:${this._statusColor(item.status)};
                    box-shadow: 0 0 6px ${this._statusColor(item.status)}66;"></div>
                <div style="flex:1; min-width:0;">
                    <div style="
                        color: rgba(255,255,255,0.85); font-size: 13px; font-weight: 500;
                        font-family: monospace;
                        white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
                        letter-spacing: 0.3px;
                    ">${Utils.escapeHtml(item.serial)}</div>
                    ${item.customer
                        ? `<div style="color:rgba(255,255,255,0.3); font-size:11px; font-family:'Inter',sans-serif; margin-top:1px;">
                               👤 ${Utils.escapeHtml(item.customer)}
                           </div>`
                        : ''}
                </div>
                <div style="text-align:right; flex-shrink:0;">
                    <div style="
                        color: ${this._statusColor(item.status)};
                        font-size: 11px; font-weight: 600; font-family: 'Inter',sans-serif;
                    ">${this._statusShort(item.status)}</div>
                    <div style="color:rgba(255,255,255,0.2); font-size:10px; font-family:'Inter',sans-serif;">
                        ${Utils.escapeHtml(item.timestamp)}
                    </div>
                </div>
            </div>
        `).join('');
    },

    clearSession() {
        if (this.session.length === 0) return;
        this.session        = [];
        this._lastDecoded   = null;
        this._refreshLog();
        const card = document.getElementById('scanResultCard');
        if (card) card.style.display = 'none';
        Utils.showToast('Session εκκαθαρίστηκε', 'info');
    },

    // ── Actions ──────────────────────────────────
    async manualScan() {
        const input = document.getElementById('scanManualInput');
        if (!input || !input.value.trim()) {
            Utils.showToast('Εισάγετε σειριακό αριθμό', 'warning');
            return;
        }
        const serial = input.value.trim();
        input.value = '';
        await this._processScan(serial);
    },

    async _assignSerial(serialId) {
        if (!this.selectedCustomerId) {
            Utils.showToast('Επιλέξτε πελάτη πρώτα', 'warning');
            return;
        }
        Utils.showLoading();
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ customer_id: this.selectedCustomerId, status: 'Assigned' })
            });
            Utils.hideLoading();
            if (resp.ok) {
                Utils.showToast(`Ανατέθηκε → ${this.selectedCustomerName}`, 'success');
                this._flash();
                if (this.session[0]) {
                    this.session[0].status   = 'Assigned';
                    this.session[0].customer = this.selectedCustomerName;
                    this._refreshLog();
                }
            } else {
                Utils.showToast('Σφάλμα ανάθεσης', 'error');
            }
        } catch (e) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα σύνδεσης', 'error');
        }
    },

    async _autoAssign(serialId, serial) {
        Utils.showLoading();
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ customer_id: this.selectedCustomerId, status: 'Assigned' })
            });
            Utils.hideLoading();
            if (resp.ok) {
                this._setStatus(`✓ Αυτόματη ανάθεση → ${this.selectedCustomerName}`, 'ok');
                Utils.showToast(`${serial} → ${this.selectedCustomerName}`, 'success');
                if (this.session[0]) {
                    this.session[0].status   = 'Assigned';
                    this.session[0].customer = this.selectedCustomerName;
                    this._refreshLog();
                }
            }
        } catch (e) {
            Utils.hideLoading();
        }
    },

    async _releaseSerial(serialId) {
        Utils.showLoading();
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ customer_id: null, status: 'Available' })
            });
            Utils.hideLoading();
            if (resp.ok) {
                Utils.showToast('Επεστράφη στην αποθήκη', 'success');
                this._flash();
                if (this.session[0]) {
                    this.session[0].status   = 'Available';
                    this.session[0].customer = null;
                    this._refreshLog();
                }
            } else {
                Utils.showToast('Σφάλμα επιστροφής', 'error');
            }
        } catch (e) {
            Utils.hideLoading();
        }
    },

    async _markFaulty(serialId) {
        Utils.showLoading();
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status: 'Faulty', customer_id: null })
            });
            Utils.hideLoading();
            if (resp.ok) {
                Utils.showToast('Ορίστηκε ως Ελαττωματικό', 'warning');
                this._flash();
                if (this.session[0]) {
                    this.session[0].status   = 'Faulty';
                    this.session[0].customer = null;
                    this._refreshLog();
                }
            } else {
                Utils.showToast('Σφάλμα', 'error');
            }
        } catch (e) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα σύνδεσης', 'error');
        }
    },

    _bulkAssignDialog() {
        const available = this.session.filter(i => i.status === 'Available' && i.serialId);
        if (available.length === 0) return;

        const opts = this.customers.map(c =>
            `<option value="${c.id}">${Utils.escapeHtml(c.name)}${c.code ? ` (${Utils.escapeHtml(c.code)})` : ''}</option>`
        ).join('');

        const modal = document.createElement('div');
        modal.id = 'scanBulkDialog';
        modal.style.cssText = `
            position:fixed; inset:0;
            background: rgba(0,0,0,0.72);
            backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px);
            z-index:9999; display:flex; align-items:flex-end; justify-content:center;
        `;
        modal.innerHTML = `
            <div class="scan-assign-sheet" style="max-width:600px; width:100%;">
                <div class="scan-sheet-handle"></div>
                <div style="
                    padding: 18px 20px 16px;
                    border-bottom: 1px solid rgba(255,255,255,0.06);
                    display:flex; align-items:center; gap:12px;
                ">
                    <div style="
                        width:38px; height:38px; border-radius:11px; flex-shrink:0;
                        background: rgba(139,92,246,0.15); border: 1px solid rgba(139,92,246,0.3);
                        display:flex; align-items:center; justify-content:center; font-size:18px;
                    ">👥</div>
                    <div>
                        <div style="color:rgba(255,255,255,0.9); font-weight:700; font-size:15px; font-family:'Inter',sans-serif;">
                            Μαζική Ανάθεση
                        </div>
                        <div style="color:#a78bfa; font-size:12px; font-family:'Inter',sans-serif; margin-top:2px;">
                            ${available.length} διαθέσιμα serials
                        </div>
                    </div>
                </div>
                <div style="padding: 18px 20px 24px;">
                    <label style="
                        color: rgba(255,255,255,0.35); font-size: 11px; font-weight: 600;
                        text-transform: uppercase; letter-spacing: 1.5px;
                        font-family: 'Inter',sans-serif; display:block; margin-bottom:8px;
                    ">Επιλογή πελάτη</label>
                    <select id="bulkDialogCustomer" style="
                        width:100%; padding: 12px 14px;
                        background: rgba(255,255,255,0.05);
                        border: 1px solid rgba(255,255,255,0.1); border-radius: 12px;
                        color: rgba(255,255,255,0.9);
                        font-size: 14px; font-family: 'Inter',sans-serif;
                        margin-bottom: 16px; -webkit-appearance: none; appearance: none;
                    ">
                        <option value="">— Επιλέξτε πελάτη —</option>
                        ${opts}
                    </select>
                    <div style="display:flex; gap:10px;">
                        <button onclick="document.getElementById('scanBulkDialog').remove()" style="
                            flex:1; padding: 13px;
                            background: rgba(255,255,255,0.05);
                            border: 1px solid rgba(255,255,255,0.1);
                            color: rgba(255,255,255,0.5); border-radius: 12px;
                            cursor:pointer; font-size: 14px; font-family: 'Inter',sans-serif;
                        ">Ακύρωση</button>
                        <button onclick="Scanner._doBulkAssign()" style="
                            flex:1; padding: 13px;
                            background: linear-gradient(135deg, #8b5cf6, #7c3aed);
                            border: none; color: #fff; border-radius: 12px;
                            cursor:pointer; font-size: 14px; font-weight: 600;
                            font-family: 'Inter',sans-serif;
                            box-shadow: 0 4px 14px rgba(139,92,246,0.35);
                        ">Ανάθεση ${available.length} serials</button>
                    </div>
                </div>
            </div>`;
        modal.addEventListener('click', (e) => { if (e.target === modal) modal.remove(); });
        document.body.appendChild(modal);
    },

    async _doBulkAssign() {
        const modal = document.getElementById('scanBulkDialog');
        const sel   = document.getElementById('bulkDialogCustomer');
        if (!sel) return;

        const customerId   = sel.value ? parseInt(sel.value) : null;
        const customerName = customerId ? sel.selectedOptions[0].text : null;
        if (!customerId) { Utils.showToast('Επιλέξτε πελάτη', 'warning'); return; }
        if (modal) modal.remove();

        const targets = this.session.filter(i => i.status === 'Available' && i.serialId);
        Utils.showLoading();
        let ok = 0, fail = 0;
        for (const item of targets) {
            try {
                const resp = await fetch(`${Config.API_BASE}/api/serials/${item.serialId}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ customer_id: customerId, status: 'Assigned' })
                });
                if (resp.ok) {
                    item.status   = 'Assigned';
                    item.customer = customerName;
                    ok++;
                } else {
                    fail++;
                }
            } catch (e) {
                fail++;
            }
        }
        Utils.hideLoading();
        if (ok > 0) {
            Utils.showToast(`${ok} serial${ok > 1 ? 's' : ''} → ${customerName}`, 'success');
            this._flash();
        }
        if (fail > 0) Utils.showToast(`${fail} αποτυχίες`, 'error');
        this._refreshLog();
    },

    _assignDialog(serialId, serial) {
        const opts = this.customers.map(c =>
            `<option value="${c.id}">${Utils.escapeHtml(c.name)}${c.code ? ` (${Utils.escapeHtml(c.code)})` : ''}</option>`
        ).join('');

        const modal = document.createElement('div');
        modal.id = 'scanAssignDialog';
        modal.style.cssText = `
            position:fixed; inset:0;
            background: rgba(0,0,0,0.72);
            backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px);
            z-index:9999; display:flex; align-items:flex-end; justify-content:center;
        `;
        modal.innerHTML = `
            <div class="scan-assign-sheet" style="max-width:600px; width:100%;">
                <div class="scan-sheet-handle"></div>
                <div style="
                    padding: 18px 20px 16px;
                    border-bottom: 1px solid rgba(255,255,255,0.06);
                    display:flex; align-items:center; gap:12px;
                ">
                    <div style="
                        width:38px; height:38px; border-radius:11px; flex-shrink:0;
                        background: rgba(139,92,246,0.15); border: 1px solid rgba(139,92,246,0.3);
                        display:flex; align-items:center; justify-content:center; font-size:18px;
                    ">👤</div>
                    <div>
                        <div style="
                            color: rgba(255,255,255,0.9); font-weight:700; font-size:15px;
                            font-family:'Inter',sans-serif;
                        ">Ανάθεση serial</div>
                        <div style="
                            color: #a78bfa; font-size:12px; font-family: monospace;
                            margin-top:2px; letter-spacing:0.3px;
                        ">${Utils.escapeHtml(serial)}</div>
                    </div>
                </div>
                <div style="padding: 18px 20px 24px;">
                    <label style="
                        color: rgba(255,255,255,0.35); font-size: 11px; font-weight: 600;
                        text-transform: uppercase; letter-spacing: 1.5px;
                        font-family: 'Inter',sans-serif; display:block; margin-bottom:8px;
                    ">Επιλογή πελάτη</label>
                    <select id="assignDialogCustomer" style="
                        width:100%; padding: 12px 14px;
                        background: rgba(255,255,255,0.05);
                        border: 1px solid rgba(255,255,255,0.1); border-radius: 12px;
                        color: rgba(255,255,255,0.9);
                        font-size: 14px; font-family: 'Inter',sans-serif;
                        margin-bottom: 16px;
                        -webkit-appearance: none; appearance: none;
                    ">
                        <option value="">— Επιλέξτε πελάτη —</option>
                        ${opts}
                    </select>
                    <div style="display:flex; gap:10px;">
                        <button onclick="document.getElementById('scanAssignDialog').remove()" style="
                            flex:1; padding: 13px;
                            background: rgba(255,255,255,0.05);
                            border: 1px solid rgba(255,255,255,0.1);
                            color: rgba(255,255,255,0.5); border-radius: 12px;
                            cursor:pointer; font-size: 14px; font-family: 'Inter',sans-serif;
                        ">Ακύρωση</button>
                        <button onclick="Scanner._doAssignFromDialog(${serialId})" style="
                            flex:1; padding: 13px;
                            background: linear-gradient(135deg, #8b5cf6, #7c3aed);
                            border: none; color: #fff; border-radius: 12px;
                            cursor:pointer; font-size: 14px; font-weight: 600;
                            font-family: 'Inter',sans-serif;
                            box-shadow: 0 4px 14px rgba(139,92,246,0.35);
                        ">Ανάθεση</button>
                    </div>
                </div>
            </div>`;
        modal.addEventListener('click', (e) => { if (e.target === modal) modal.remove(); });
        document.body.appendChild(modal);
    },

    async _doAssignFromDialog(serialId) {
        const modal = document.getElementById('scanAssignDialog');
        const sel   = document.getElementById('assignDialogCustomer');
        if (!sel) return;

        const customerId   = sel.value ? parseInt(sel.value) : null;
        const customerName = customerId ? sel.selectedOptions[0].text : null;
        if (!customerId) { Utils.showToast('Επιλέξτε πελάτη', 'warning'); return; }
        if (modal) modal.remove();

        Utils.showLoading();
        try {
            const resp = await fetch(`${Config.API_BASE}/api/serials/${serialId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ customer_id: customerId, status: 'Assigned' })
            });
            Utils.hideLoading();
            if (resp.ok) {
                Utils.showToast(`Ανατέθηκε → ${customerName}`, 'success');
                this._flash();
                if (this.session[0]) {
                    this.session[0].status   = 'Assigned';
                    this.session[0].customer = customerName;
                    this._refreshLog();
                }
            } else {
                Utils.showToast('Σφάλμα ανάθεσης', 'error');
            }
        } catch (e) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα σύνδεσης', 'error');
        }
    },

    async _editSerial(serialId) {
        Utils.showLoading();
        try {
            const resp   = await fetch(`${Config.API_BASE}/api/serials/${serialId}`);
            const serial = await resp.json();
            Utils.hideLoading();
            if (serial && typeof SerialForm !== 'undefined') SerialForm.show(serial);
            else Utils.showToast('Σφάλμα φόρτωσης', 'error');
        } catch (e) {
            Utils.hideLoading();
            Utils.showToast('Σφάλμα σύνδεσης', 'error');
        }
    },

    _createFromScan(serial) {
        if (typeof SerialForm !== 'undefined') {
            SerialForm.show({ serial_number: serial });
        } else {
            Utils.showToast('SerialForm not available', 'error');
        }
    },

    // Also keep the old `addSerial` / `searchSerial` entry-points for backward compat
    addSerial(serialNumber)  { this._processScan(serialNumber); },
    searchSerial(serialNumber) { this._processScan(serialNumber); },

    // ── Customers ────────────────────────────────
    async _loadCustomers() {
        try {
            const resp = await fetch(`${Config.API_BASE}/api/customers`);
            const data = await resp.json();
            this.customers = data.customers || [];

            const sel = document.getElementById('scanCustomerSelect');
            if (!sel) return;
            sel.innerHTML = '<option value="">— Επιλέξτε πελάτη —</option>';
            this.customers.forEach(c => {
                const opt = document.createElement('option');
                opt.value       = c.id;
                opt.textContent = c.name + (c.code ? ` (${c.code})` : '');
                sel.appendChild(opt);
            });
        } catch (e) {
            console.warn('Scanner: failed to load customers', e);
        }
    },

    // ── UI helpers ───────────────────────────────
    _setStatus(msg, type) {
        const el = document.getElementById('scanStatus');
        if (!el) return;
        const colors = { ok: '#10b981', error: '#ef4444', warning: '#f59e0b', loading: 'rgba(255,255,255,0.3)' };
        el.style.color = colors[type] || 'rgba(255,255,255,0.3)';
        el.textContent = msg;
    },

    _flash() {
        const wrap = document.getElementById('scanCameraWrap');
        if (!wrap) return;
        const f = document.createElement('div');
        f.className = 'scan-flash';
        wrap.appendChild(f);
        setTimeout(() => f.remove(), 500);
    },

    _statusColor(status) {
        return { Available: '#10b981', Assigned: '#3b82f6', Faulty: '#ef4444', unknown: '#64748b' }[status] || '#64748b';
    },
    _statusLabel(status) {
        return { Available: 'Διαθέσιμο', Assigned: 'Ανατεθειμένο', Faulty: 'Ελαττωματικό', unknown: 'Άγνωστο' }[status] || status || '-';
    },
    _statusShort(status) {
        return { Available: 'Διαθ.', Assigned: 'Ανατ.', Faulty: 'Ελατ.', unknown: '?' }[status] || status || '?';
    },
    _hexToRgb(hex) {
        const r = parseInt(hex.slice(1,3),16);
        const g = parseInt(hex.slice(3,5),16);
        const b = parseInt(hex.slice(5,7),16);
        return `${r},${g},${b}`;
    },
};

if (typeof module !== 'undefined' && module.exports) { module.exports = Scanner; }
