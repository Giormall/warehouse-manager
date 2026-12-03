// Warehouse Manager - Theme Manager
// Dark/Light theme toggle - controlled from Settings

class ThemeManager {
    constructor() {
        this.currentTheme = 'dark'; // default
        this.storageKey = 'wms_theme';
    }

    // Initialize theme
    init() {
        // Load saved preference or detect system preference
        const saved = localStorage.getItem(this.storageKey);
        if (saved) {
            this.currentTheme = saved;
        } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
            this.currentTheme = 'light';
        }

        this.applyTheme(this.currentTheme);
        this.addStyles();

        // Listen for system theme changes
        window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
            if (!localStorage.getItem(this.storageKey)) {
                this.applyTheme(e.matches ? 'dark' : 'light');
            }
        });
    }

    // Apply theme
    applyTheme(theme) {
        this.currentTheme = theme;
        document.documentElement.setAttribute('data-theme', theme);
        document.body.classList.remove('theme-dark', 'theme-light');
        document.body.classList.add(`theme-${theme}`);
        
        // Update meta theme-color
        const metaTheme = document.querySelector('meta[name="theme-color"]');
        if (metaTheme) {
            metaTheme.content = theme === 'dark' ? '#0a1929' : '#f5f5f5';
        }

        // Save preference
        localStorage.setItem(this.storageKey, theme);
        
        // Update settings UI if exists
        this.updateSettingsUI();
    }

    // Toggle theme
    toggle() {
        const newTheme = this.currentTheme === 'dark' ? 'light' : 'dark';
        this.applyTheme(newTheme);
        showToast('Θεμα: ' + (newTheme === 'dark' ? 'Σκοτεινο' : 'Φωτεινο'), 'success');
    }

    // Update settings UI to reflect current theme
    updateSettingsUI() {
        const themeSelect = document.getElementById('themeSelect');
        if (themeSelect) {
            themeSelect.value = this.currentTheme;
        }
    }

    // Add theme CSS variables
    addStyles() {
        if (document.getElementById('theme-styles')) return;

        const style = document.createElement('style');
        style.id = 'theme-styles';
        style.textContent = `
            /* ===== DARK THEME (Default) ===== */
            :root, [data-theme="dark"] {
                --primary-bg: #0a1929;
                --secondary-bg: #132f4c;
                --card-bg: #1e3a5f;
                --text-primary: #ffffff;
                --text-secondary: #b0bec5;
                --text-muted: #64748b;
                --border-color: rgba(255,255,255,0.1);
                --accent-color: #ffd700;
                --accent-gradient: linear-gradient(135deg, #ffd700, #ffaa00);
                --success-color: #4ade80;
                --error-color: #f87171;
                --warning-color: #fbbf24;
                --input-bg: rgba(255,255,255,0.1);
                --shadow: rgba(0,0,0,0.3);
            }

            /* ===== LIGHT THEME ===== */
            [data-theme="light"] {
                --primary-bg: #f5f5f5;
                --secondary-bg: #ffffff;
                --card-bg: #ffffff;
                --text-primary: #1a1a2e;
                --text-secondary: #4a5568;
                --text-muted: #718096;
                --border-color: rgba(0,0,0,0.1);
                --accent-color: #d4a700;
                --accent-gradient: linear-gradient(135deg, #d4a700, #b8920a);
                --success-color: #22c55e;
                --error-color: #ef4444;
                --warning-color: #f59e0b;
                --input-bg: rgba(0,0,0,0.05);
                --shadow: rgba(0,0,0,0.1);
            }

            /* ===== APPLY THEME VARIABLES ===== */
            body {
                background: var(--primary-bg) !important;
                color: var(--text-primary) !important;
                transition: background 0.3s ease, color 0.3s ease;
            }

            /* Cards */
            .card, .dashboard-card, .list-item, .customer-card, .product-card, 
            .serial-item, .quotation-card, .message-item, .settings-item {
                background: var(--card-bg) !important;
                border-color: var(--border-color) !important;
                color: var(--text-primary) !important;
            }

            /* Inputs */
            input, select, textarea {
                background: var(--input-bg) !important;
                border-color: var(--border-color) !important;
                color: var(--text-primary) !important;
            }

            input::placeholder, textarea::placeholder {
                color: var(--text-muted) !important;
            }

            /* Text colors */
            h1, h2, h3, h4, h5, h6 {
                color: var(--text-primary) !important;
            }

            p, span, label {
                color: var(--text-secondary);
            }

            .text-muted {
                color: var(--text-muted) !important;
            }

            /* Headers and navigation */
            .header, .nav-bar, .bottom-nav, .screen-header {
                background: var(--secondary-bg) !important;
                border-color: var(--border-color) !important;
            }

            /* Modals */
            .modal-content, .bulk-modal-content, .search-container {
                background: var(--card-bg) !important;
            }

            /* Buttons */
            .btn-primary, .btn-accent {
                background: var(--accent-gradient) !important;
                color: #1a1a2e !important;
            }

            .btn-secondary {
                background: var(--input-bg) !important;
                color: var(--text-primary) !important;
                border-color: var(--border-color) !important;
            }

            /* Status badges */
            .badge-success { background: var(--success-color); }
            .badge-error { background: var(--error-color); }
            .badge-warning { background: var(--warning-color); }

            /* Shadows */
            .card, .modal-content {
                box-shadow: 0 4px 15px var(--shadow) !important;
            }

            /* Dividers */
            hr, .divider {
                border-color: var(--border-color) !important;
            }

            /* Toast messages */
            .toast {
                background: var(--card-bg) !important;
                color: var(--text-primary) !important;
                border-left: 4px solid var(--accent-color) !important;
            }

            /* Light theme specific overrides */
            .theme-light .screen {
                background: var(--primary-bg) !important;
            }

            .theme-light .gold-text, .theme-light .accent-text {
                color: var(--accent-color) !important;
            }

            .theme-light input:focus, .theme-light select:focus {
                border-color: var(--accent-color) !important;
            }

            /* Transitions for smooth theme switching */
            * {
                transition: background-color 0.3s ease, border-color 0.3s ease, color 0.2s ease;
            }

            /* Override specific app styles for light theme */
            .theme-light #loginScreen {
                background: linear-gradient(135deg, #e8e8e8 0%, #d0d0d0 100%) !important;
            }

            .theme-light #loginScreen > div > div {
                background: rgba(255,255,255,0.95) !important;
                border-color: rgba(0,0,0,0.1) !important;
            }

            .theme-light .loading-overlay {
                background: rgba(245,245,245,0.9) !important;
            }
        `;
        document.head.appendChild(style);
    }

    // Get current theme
    getTheme() {
        return this.currentTheme;
    }

    // Check if dark mode
    isDark() {
        return this.currentTheme === 'dark';
    }
}

// Export
window.ThemeManager = ThemeManager;
