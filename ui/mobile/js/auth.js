// Auth Module
// Handles authentication, sessions, and permissions

const Auth = {
    // Current user data
    currentUser: null,
    token: null,

    // Role definitions with Greek labels
    ROLES: {
        'admin': 'Διαχειριστής',
        'manager': 'Manager',
        'apothikarios': 'Αποθηκάριος',
        'technician': 'Τεχνικός',
        'kls': 'ΚΛΣ'
    },

    // Permissions matrix
    PERMISSIONS: {
        // Dashboard - all can view
        'dashboard.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        
        // Customers
        'customers.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        'customers.create': ['admin', 'manager', 'apothikarios'],
        'customers.edit': ['admin', 'manager', 'apothikarios'],
        'customers.delete': ['admin', 'manager', 'apothikarios'],
        'customers.history': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        
        // Products
        'products.view': ['admin', 'manager', 'apothikarios', 'technician'],
        'products.create': ['admin', 'manager', 'apothikarios'],
        'products.edit': ['admin', 'manager', 'apothikarios'],
        'products.delete': ['admin', 'manager', 'apothikarios'],
        
        // Serials (in Products tab)
        'serials.view': ['admin', 'manager', 'apothikarios', 'technician'],
        'serials.create': ['admin', 'manager', 'apothikarios', 'technician'],
        'serials.edit': ['admin', 'manager', 'apothikarios', 'technician'],
        
        // QR Scanner
        'scanner.use': ['admin', 'manager', 'apothikarios', 'technician'],
        
        // Quotations
        'quotations.view': ['admin', 'manager', 'apothikarios'],
        'quotations.view_kls': ['kls'], // Only KLS-marked quotations
        'quotations.create': ['admin', 'manager', 'apothikarios'],
        'quotations.edit': ['admin', 'manager', 'apothikarios'],
        'quotations.delete': ['admin', 'manager', 'apothikarios'],
        
        // Reports
        'reports.view': ['admin', 'manager', 'apothikarios'],
        'reports.create': ['admin', 'manager', 'apothikarios'],
        'reports.edit': ['admin', 'manager', 'apothikarios'],
        'reports.delete': ['admin', 'manager', 'apothikarios'],
        
        // Settings
        'settings.view': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        'settings.profile': ['admin', 'manager', 'apothikarios', 'technician', 'kls'],
        
        // User Management
        'users.view': ['admin', 'manager'],
        'users.create': ['admin', 'manager'],
        'users.edit': ['admin', 'manager'],
        'users.delete': ['admin', 'manager'],
    },

    // Initialize auth module
    async init() {
        console.log('Auth: Initializing...');
        
        // Check for stored session
        const storedToken = localStorage.getItem('wms_token');
        const storedUser = localStorage.getItem('wms_user');
        
        if (storedToken && storedUser) {
            this.token = storedToken;
            this.currentUser = JSON.parse(storedUser);
            
            // Validate token with server
            const isValid = await this.validateSession();
            
            if (isValid) {
                console.log('Auth: Session restored for', this.currentUser.username);
                return true;
            } else {
                // Session expired, clear storage
                this.clearSession();
                return false;
            }
        }
        
        return false;
    },

    // Login
    async login(username, password) {
        try {
            const response = await fetch(`${Config.API_BASE}/api/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });
            
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Login failed');
            }
            
            const data = await response.json();
            
            // Store session
            this.token = data.token;
            this.currentUser = data.user;
            
            localStorage.setItem('wms_token', data.token);
            localStorage.setItem('wms_user', JSON.stringify(data.user));
            
            console.log('Auth: Login successful for', data.user.username);
            return { success: true, user: data.user };
            
        } catch (error) {
            console.error('Auth: Login error:', error);
            return { success: false, error: error.message };
        }
    },

    // Logout
    async logout() {
        try {
            if (this.token) {
                await fetch(`${Config.API_BASE}/api/auth/logout?token=${this.token}`, {
                    method: 'POST'
                });
            }
        } catch (error) {
            console.warn('Auth: Logout request failed:', error);
        }
        
        this.clearSession();
        console.log('Auth: Logged out');
    },

    // Clear session data
    clearSession() {
        this.token = null;
        this.currentUser = null;
        localStorage.removeItem('wms_token');
        localStorage.removeItem('wms_user');
    },

    // Validate session with server
    async validateSession() {
        try {
            const response = await fetch(
                `${Config.API_BASE}/api/auth/validate?token=${this.token}`,
                { method: 'POST' }
            );
            
            if (!response.ok) return false;
            
            const data = await response.json();
            return data.valid === true;
            
        } catch (error) {
            console.warn('Auth: Session validation failed:', error);
            return false;
        }
    },

    // Check if user is logged in
    isLoggedIn() {
        return this.token !== null && this.currentUser !== null;
    },

    // Get current user
    getUser() {
        return this.currentUser;
    },

    // Get user role
    getRole() {
        return this.currentUser?.role || null;
    },

    // Get role label in Greek
    getRoleLabel(role = null) {
        const r = role || this.getRole();
        return this.ROLES[r] || r;
    },

    // Check permission
    hasPermission(permission) {
        if (!this.currentUser) return false;
        
        const allowedRoles = this.PERMISSIONS[permission];
        if (!allowedRoles) return false;
        
        return allowedRoles.includes(this.currentUser.role);
    },

    // Check if user can manage another role
    canManageRole(targetRole) {
        const role = this.getRole();
        if (role === 'admin') return true;
        if (role === 'manager') return !['admin', 'manager'].includes(targetRole);
        return false;
    },

    // Get auth header for API calls
    getAuthHeader() {
        return this.token ? { 'Authorization': `Bearer ${this.token}` } : {};
    },

    // Get token for API calls
    getToken() {
        return this.token;
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Auth;
}
