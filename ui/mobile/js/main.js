// Main App Entry Point
// Initializes the mobile application with authentication

// ============================================================================
// GLOBAL APP STATE
// ============================================================================

const App = {
    initialized: false,
    currentScreen: 'dashboard',
    isOnline: navigator.onLine,
    lastSync: null,
};

// ============================================================================
// NAVIGATION MODULE
// ============================================================================

const Navigation = {
    currentScreen: 'dashboard',

    // Show a specific screen
    showScreen(screenName) {
        // Check if logged in
        if (!Auth.isLoggedIn()) {
            Login.show();
            return;
        }

        // Check permission for screen
        if (!this.canAccessScreen(screenName)) {
            Utils.showToast('Δεν έχετε πρόσβαση σε αυτή την οθόνη', 'error');
            return;
        }

        console.log(`Navigation: Switching to ${screenName}`);

        // Stop camera when leaving scanner screen
        if (this.currentScreen === 'scanner' && typeof Scanner !== 'undefined' && Scanner.hide) {
            Scanner.hide();
        }

        // Hide all screens
        const screens = document.querySelectorAll('.screen');
        screens.forEach(screen => {
            screen.classList.remove('active');
            // Reset display for non-login screens
            if (screen.id !== 'loginScreen') {
                screen.style.display = '';
            }
        });

        // Show target screen
        const targetScreen = document.getElementById(`${screenName}Screen`);
        if (targetScreen) {
            targetScreen.classList.add('active');
            console.log(`Screen shown: ${screenName}`);
        } else {
            console.error(`Screen not found: ${screenName}Screen`);
        }

        // Update nav buttons
        const navButtons = document.querySelectorAll('.nav-item');
        navButtons.forEach(btn => {
            const btnScreen = btn.getAttribute('data-screen');
            if (btnScreen === screenName) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });

        // Update current screen
        this.currentScreen = screenName;
        App.currentScreen = screenName;

        // Load screen data
        this.loadScreenData(screenName);
    },

    // Check if user can access a screen
    canAccessScreen(screenName) {
        const role = Auth.getRole();
        if (!role) return false;

        // Screen access rules based on permissions
        switch (screenName) {
            case 'dashboard':
                return true; // All can access

            case 'customers':
                return Auth.hasPermission('customers.view');

            case 'products':
                return Auth.hasPermission('products.view');

            case 'quotations':
                return Auth.hasPermission('quotations.view') || Auth.hasPermission('quotations.view_kls');

            case 'messages':
                return true;

            case 'scanner':
                return true;

            case 'settings':
                return true;

            default:
                return true;
        }
    },

    // Load data for specific screen
    async loadScreenData(screenName) {
        try {
            switch (screenName) {
                case 'dashboard':
                    if (typeof Dashboard !== 'undefined' && Dashboard.loadStats) {
                        await Dashboard.loadStats();
                    }
                    break;

                case 'customers':
                    if (typeof Customers !== 'undefined' && Customers.loadCustomers) {
                        await Customers.loadCustomers();
                    }
                    break;

                case 'products':
                    if (typeof Products !== 'undefined' && Products.loadProducts) {
                        await Products.loadProducts();
                    }
                    break;

                case 'quotations':
                    if (typeof Quotations !== 'undefined' && Quotations.loadQuotations) {
                        await Quotations.loadQuotations();
                    }
                    break;

                case 'messages':
                    if (typeof Messages !== 'undefined' && Messages.show) {
                        await Messages.show();
                    }
                    break;

                case 'settings':
                    if (typeof Settings !== 'undefined' && Settings.loadSettings) {
                        await Settings.loadSettings();
                    }
                    break;

                case 'scanner':
                    if (typeof Scanner !== 'undefined' && Scanner.show) {
                        await Scanner.show();
                    }
                    break;
            }
        } catch (error) {
            console.error(`Navigation: Error loading ${screenName}:`, error);
        }
    },

    // Update navigation based on user role
    updateNavVisibility() {
        const role = Auth.getRole();
        if (!role) return;

        // Products tab - hide for KLS
        const productsNav = document.querySelector('.nav-item[data-screen="products"]');
        if (productsNav) {
            productsNav.style.display = Auth.hasPermission('products.view') ? '' : 'none';
        }

        // Quotations tab - visible for all except technician
        const quotationsNav = document.querySelector('.nav-item[data-screen="quotations"]');
        if (quotationsNav) {
            const canView = Auth.hasPermission('quotations.view') || Auth.hasPermission('quotations.view_kls');
            quotationsNav.style.display = canView ? '' : 'none';
        }
    }
};

// ============================================================================
// NETWORK STATUS MONITORING
// ============================================================================

function setupNetworkMonitoring() {
    window.addEventListener('online', async () => {
        console.log('Network: Online');
        App.isOnline = true;
        Utils.showToast('Συνδέθηκε στο διαδίκτυο', 'success');

        if (typeof API !== 'undefined' && API.syncPending) {
            try {
                const synced = await API.syncPending();
                if (synced > 0) {
                    Utils.showToast(`Συγχρονίστηκαν ${synced} αλλαγές`, 'success');
                }
            } catch (error) {
                console.error('Sync failed:', error);
            }
        }

        if (Navigation.currentScreen) {
            Navigation.loadScreenData(Navigation.currentScreen);
        }
    });

    window.addEventListener('offline', () => {
        console.log('Network: Offline');
        App.isOnline = false;
        Utils.showToast('Λειτουργία εκτός σύνδεσης', 'warning');
    });
}

// ============================================================================
// APP INITIALIZATION
// ============================================================================

async function initializeApp() {
    console.log('App: Starting initialization...');

    try {
        // 1. Validate Config
        if (typeof Config === 'undefined') {
            throw new Error('Config module not loaded');
        }

        if (!Config.validate()) {
            throw new Error('Config validation failed');
        }
        console.log('Config validated');

        // 2. Initialize Database
        if (typeof Database === 'undefined') {
            throw new Error('Database module not loaded');
        }
        await Database.init();
        console.log('Database initialized');

        // 3. Initialize SyncManager
        if (typeof SyncManager !== 'undefined') {
            await SyncManager.init();
            console.log('SyncManager initialized');
        }

        // 4. Setup Network Monitoring
        setupNetworkMonitoring();
        console.log('Network monitoring active');

        // 4. Initialize Screen Modules
        const modules = [
            { name: 'Dashboard', ref: typeof Dashboard !== 'undefined' ? Dashboard : null },
            { name: 'Customers', ref: typeof Customers !== 'undefined' ? Customers : null },
            { name: 'Products', ref: typeof Products !== 'undefined' ? Products : null },
            { name: 'Quotations', ref: typeof Quotations !== 'undefined' ? Quotations : null },
            { name: 'Messages', ref: typeof Messages !== 'undefined' ? Messages : null },
            { name: 'Settings', ref: typeof Settings !== 'undefined' ? Settings : null },
            { name: 'Scanner', ref: typeof Scanner !== 'undefined' ? Scanner : null },
            { name: 'QuickScan', ref: typeof QuickScan !== 'undefined' ? QuickScan : null }
        ];

        for (const module of modules) {
            if (module.ref && typeof module.ref.init === 'function') {
                try {
                    await module.ref.init();
                    console.log(`${module.name} initialized`);
                } catch (error) {
                    console.warn(`${module.name} init failed:`, error.message);
                }
            }
        }

        // 5. CHECK AUTHENTICATION
        console.log('Checking authentication...');
        const isAuthenticated = await Auth.init();

        if (isAuthenticated) {
            console.log('User authenticated:', Auth.getUser().username);
            
            // Update UI for user
            Login.updateUserInfo();
            
            // Update nav visibility based on role
            Navigation.updateNavVisibility();
            
            // Show dashboard
            Navigation.showScreen('dashboard');
        } else {
            console.log('User not authenticated, showing login');
            Login.show();
        }

        // 6. Setup Auto-sync
        if (Config.FEATURES && Config.FEATURES.AUTO_SYNC) {
            setInterval(async () => {
                if (App.isOnline && Auth.isLoggedIn() && typeof API !== 'undefined' && API.syncPending) {
                    try {
                        await API.syncPending();
                    } catch (error) {
                        console.error('Auto-sync failed:', error);
                    }
                }
            }, Config.SYNC_INTERVAL || 30000);
            console.log('Auto-sync enabled');
        }

        // Mark as initialized
        App.initialized = true;

        console.log('App: Initialization complete!');

    } catch (error) {
        console.error('App: Initialization failed!', error);

        const app = document.getElementById('app');
        if (app) {
            app.innerHTML = `
                <div style="
                    position: fixed;
                    top: 50%;
                    left: 50%;
                    transform: translate(-50%, -50%);
                    background: #132f4c;
                    padding: 40px;
                    border-radius: 12px;
                    text-align: center;
                    color: #ffffff;
                    max-width: 400px;
                ">
                    <h2 style="color: #f44336; margin-bottom: 20px;">Αποτυχία Εκκίνησης</h2>
                    <p style="margin-bottom: 20px;">${error.message}</p>
                    <p style="color: #b0bec5; font-size: 14px;">
                        Ελέγξτε το Console (F12) για λεπτομέρειες.
                    </p>
                    <button
                        onclick="location.reload()"
                        style="
                            background: #1976d2;
                            color: white;
                            border: none;
                            padding: 12px 24px;
                            border-radius: 6px;
                            margin-top: 20px;
                            cursor: pointer;
                        "
                    >
                        Επαναφόρτωση
                    </button>
                </div>
            `;
        }

        throw error;
    }
}

// ============================================================================
// START APP WHEN DOM IS READY
// ============================================================================

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeApp);
} else {
    initializeApp();
}

// ============================================================================
// GLOBAL ERROR HANDLER
// ============================================================================

window.addEventListener('error', (event) => {
    console.error('Global error:', event.error);
    if (!App.initialized) {
        Utils.showToast('Παρουσιάστηκε σφάλμα. Δοκιμάστε ανανέωση.', 'error');
    }
});

window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled promise rejection:', event.reason);
});

// ============================================================================
// EXPORTS
// ============================================================================

window.Navigation = Navigation;
window.App = App;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { App, Navigation };
}
