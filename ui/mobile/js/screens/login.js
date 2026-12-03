// Login Screen Module
// Handles login UI and authentication flow

const Login = {
    // Show login screen
    show() {
        // Hide all screens
        document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
        
        // Hide bottom navigation
        const nav = document.querySelector('.bottom-nav');
        if (nav) nav.style.display = 'none';
        
        // Show login screen
        const loginScreen = document.getElementById('loginScreen');
        if (loginScreen) {
            loginScreen.classList.add('active');
            loginScreen.style.display = 'flex';
        }
        
        // Focus username field
        setTimeout(() => {
            const usernameInput = document.getElementById('loginUsername');
            if (usernameInput) usernameInput.focus();
        }, 100);
    },

    // Hide login screen
    hide() {
        const loginScreen = document.getElementById('loginScreen');
        if (loginScreen) {
            loginScreen.classList.remove('active');
            loginScreen.style.display = 'none';
        }
        
        // Show bottom navigation
        const nav = document.querySelector('.bottom-nav');
        if (nav) nav.style.display = 'flex';
    },

    // Handle login form submission
    async handleLogin(event) {
        if (event) event.preventDefault();
        
        const username = document.getElementById('loginUsername').value.trim();
        const password = document.getElementById('loginPassword').value;
        const errorDiv = document.getElementById('loginError');
        const submitBtn = document.getElementById('loginSubmit');
        
        // Clear previous error
        if (errorDiv) errorDiv.style.display = 'none';
        
        // Validate
        if (!username || !password) {
            Login.showError('Συμπληρώστε όλα τα πεδία');
            return;
        }
        
        // Show loading
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Σύνδεση...';
        }
        
        try {
            const result = await Auth.login(username, password);
            
            if (result.success) {
                // Login successful
                Login.hide();
                
                // Update UI for user
                Login.updateUserInfo();
                
                // Show dashboard
                if (typeof Navigation !== 'undefined') {
                    Navigation.showScreen('dashboard');
                }
                
                Utils.showToast(`Καλωσήρθες, ${result.user.full_name}!`, 'success');
                
            } else {
                Login.showError(result.error || 'Λάθος στοιχεία');
            }
            
        } catch (error) {
            console.error('Login error:', error);
            Login.showError('Σφάλμα σύνδεσης. Δοκιμάστε ξανά.');
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Σύνδεση';
            }
        }
    },

    // Show error message
    showError(message) {
        const errorDiv = document.getElementById('loginError');
        if (errorDiv) {
            errorDiv.textContent = message;
            errorDiv.style.display = 'block';
        }
    },

    // Update user info in settings
    updateUserInfo() {
        const user = Auth.getUser();
        if (!user) return;
        
        // Update settings profile
        const nameEl = document.querySelector('#settingsScreen .settings-value');
        if (nameEl) nameEl.textContent = user.full_name;
        
        // Update any user display elements
        const userNameEls = document.querySelectorAll('.user-name');
        userNameEls.forEach(el => el.textContent = user.full_name);
        
        const userRoleEls = document.querySelectorAll('.user-role');
        userRoleEls.forEach(el => el.textContent = Auth.getRoleLabel());
    },

    // Toggle password visibility
    togglePassword() {
        const passwordInput = document.getElementById('loginPassword');
        const toggleBtn = document.getElementById('togglePassword');
        
        if (passwordInput.type === 'password') {
            passwordInput.type = 'text';
            if (toggleBtn) toggleBtn.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12 7c2.76 0 5 2.24 5 5 0 .65-.13 1.26-.36 1.83l2.92 2.92c1.51-1.26 2.7-2.89 3.43-4.75-1.73-4.39-6-7.5-11-7.5-1.4 0-2.74.25-3.98.7l2.16 2.16C10.74 7.13 11.35 7 12 7zM2 4.27l2.28 2.28.46.46C3.08 8.3 1.78 10.02 1 12c1.73 4.39 6 7.5 11 7.5 1.55 0 3.03-.3 4.38-.84l.42.42L19.73 22 21 20.73 3.27 3 2 4.27zM7.53 9.8l1.55 1.55c-.05.21-.08.43-.08.65 0 1.66 1.34 3 3 3 .22 0 .44-.03.65-.08l1.55 1.55c-.67.33-1.41.53-2.2.53-2.76 0-5-2.24-5-5 0-.79.2-1.53.53-2.2zm4.31-.78l3.15 3.15.02-.16c0-1.66-1.34-3-3-3l-.17.01z"/>
                </svg>
            `;
        } else {
            passwordInput.type = 'password';
            if (toggleBtn) toggleBtn.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12 4.5C7 4.5 2.73 7.61 1 12c1.73 4.39 6 7.5 11 7.5s9.27-3.11 11-7.5c-1.73-4.39-6-7.5-11-7.5zM12 17c-2.76 0-5-2.24-5-5s2.24-5 5-5 5 2.24 5 5-2.24 5-5 5zm0-8c-1.66 0-3 1.34-3 3s1.34 3 3 3 3-1.34 3-3-1.34-3-3-3z"/>
                </svg>
            `;
        }
    },

    // Handle Enter key in form
    handleKeyPress(event) {
        if (event.key === 'Enter') {
            Login.handleLogin(event);
        }
    }
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Login;
}
