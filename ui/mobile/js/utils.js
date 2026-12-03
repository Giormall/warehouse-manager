// Utility Functions
// Helper methods used across the app

const Utils = {

    // Show loading overlay
    showLoading() {
        document.getElementById('loadingOverlay')?.classList.remove('hidden');
    },

    // Hide loading overlay
    hideLoading() {
        document.getElementById('loadingOverlay')?.classList.add('hidden');
    },

    // Show toast notification
    showToast(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;

        const icons = {
            success: `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/></svg>`,
            error: `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/></svg>`,
            warning: `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>`,
            info: `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/></svg>`,
        };

        toast.innerHTML = `
            <div class="toast-icon">${icons[type] || icons.info}</div>
            <div class="toast-message">${message}</div>
        `;

        container.appendChild(toast);

        // Auto remove after 3 seconds
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    },

    // Format currency
    formatCurrency(amount) {
        return `€${parseFloat(amount).toFixed(2)}`;
    },

    // Format date
    formatDate(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('el-GR');
    },

    // Format datetime
    formatDateTime(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleString('el-GR');
    },

    // Format time
    formatTime(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleTimeString('el-GR');
    },

    // Escape HTML
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },

    // Debounce function
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },

    // Check if online
    isOnline() {
        return navigator.onLine;
    },

    // Update connection status indicator
    updateConnectionStatus(isOnline) {
        const indicator = document.querySelector('.status-indicator');
        const text = document.querySelector('.status-text');

        if (indicator) {
            if (isOnline) {
                indicator.classList.add('online');
            } else {
                indicator.classList.remove('online');
            }
        }

        if (text) {
            text.textContent = isOnline ? 'Online' : 'Offline';
        }
    },

    // Vibrate (if supported)
    vibrate(pattern = 200) {
        if (navigator.vibrate) {
            navigator.vibrate(pattern);
        }
    },

    // Show modal
    showModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.add('active');
            document.body.style.overflow = 'hidden';
        }
    },

    // Close modal
    closeModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('active');
            document.body.style.overflow = '';
        }
    },

    // Close all modals
    closeAllModals() {
        document.querySelectorAll('.modal').forEach(modal => {
            modal.classList.remove('active');
        });
        document.body.style.overflow = '';
    },

    // Empty table message
    showEmptyTable(tableBodyId, message, colspan = 3) {
        const tbody = document.getElementById(tableBodyId);
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="${colspan}" class="empty-message">${message}</td>
                </tr>
            `;
        }
    },

    // Loading table message
    showLoadingTable(tableBodyId, colspan = 3) {
        const tbody = document.getElementById(tableBodyId);
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="${colspan}" class="loading-message">Φόρτωση...</td>
                </tr>
            `;
        }
    },

    // Create status badge HTML
    getStatusBadge(status) {
        const statusMap = {
            'Available': 'available',
            'Sold': 'sold',
            'Reserved': 'reserved',
        };

        const cssClass = statusMap[status] || 'available';
        return `<span class="status-badge ${cssClass}">${status}</span>`;
    },

    // Filter array by search query
    filterBySearch(items, query, fields) {
        if (!query) return items;

        const lowerQuery = query.toLowerCase();

        return items.filter(item => {
            return fields.some(field => {
                const value = item[field];
                return value && value.toString().toLowerCase().includes(lowerQuery);
            });
        });
    },

    // Get full image URL (prepends API_BASE for relative paths)
    getImageUrl(url) {
        if (!url) return null;
        // If URL starts with /, prepend API_BASE
        if (url.startsWith('/')) {
            return Config.API_BASE + url;
        }
        // If URL starts with http, return as-is
        if (url.startsWith('http')) {
            return url;
        }
        // Otherwise, assume it's relative to assets
        return Config.API_BASE + '/assets/images/products/' + url;
    },
};

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = Utils;
}
