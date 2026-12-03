// Configuration
// Similar to config.py in desktop app

const Config = {
    // API Configuration - Dynamic based on environment
    // ALL communication via HTTPS on port 8443
   get API_BASE() {
        // Always use the same server that served this page
        return window.location.origin;
    },

    API_VERSION: '1.0.0',

    // Database Configuration
    DB_NAME: 'WMS_Mobile',
    DB_VERSION: 1,

    // App Configuration
    APP_NAME: 'Warehouse Manager',
    APP_VERSION: '1.0.0',

    // Sync Configuration
    SYNC_INTERVAL: 30000, // 30 seconds

    // UI Configuration
    TOAST_DURATION: 3000, // 3 seconds
    LOADING_DELAY: 500, // 0.5 seconds

    // Colors (matching desktop)
    COLORS: {
        PRIMARY_BG: '#0a1929',
        SECONDARY_BG: '#132f4c',
        ACCENT_BG: '#2a4a6a',
        TEXT_PRIMARY: '#ffffff',
        TEXT_SECONDARY: '#b0bec5',
        BORDER: '#2d4a5c',
        ACCENT_BLUE: '#1976d2',
        ACCENT_GREEN: '#2e7d32',
        ACCENT_RED: '#d32f2f',
        ACCENT_ORANGE: '#f57c00',
    },

    // Feature Flags
    FEATURES: {
        OFFLINE_MODE: true,
        QR_SCANNER: true,
        AUTO_SYNC: true,
    },
};

// Validation
Config.validate = function() {
    if (!this.API_BASE) {
        console.warn('[!]️ API_BASE not configured!');
        return false;
    }
    console.log(' API URL:', this.API_BASE);
    return true;
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Config;
}