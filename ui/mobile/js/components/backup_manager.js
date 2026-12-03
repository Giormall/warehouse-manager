// Warehouse Manager - Backup Manager UI
// Manage backups from mobile app

class BackupManagerUI {
    constructor(api) {
        this.api = api;
        this.config = {};
    }

    // Show backup manager modal
    async showModal() {
        showLoading();
        
        try {
            // Load backups and config
            const [backupsRes, configRes] = await Promise.all([
                this.api.get('/api/backup/list'),
                this.api.get('/api/backup/config')
            ]);
            
            this.backups = backupsRes.backups || [];
            this.config = configRes;
        } catch (error) {
            this.backups = [];
            this.config = { enabled: true, interval_hours: 24, keep_days: 30 };
        }
        
        hideLoading();

        const modal = document.createElement('div');
        modal.className = 'backup-modal';
        modal.id = 'backupModal';
        modal.innerHTML = `
            <div class="backup-backdrop" onclick="backupUI.closeModal()"></div>
            <div class="backup-content">
                <div class="backup-header">
                    <h3>[SAVE] Διαχείριση Backup</h3>
                    <button class="backup-close" onclick="backupUI.closeModal()"></button>
                </div>
                
                <div class="backup-tabs">
                    <button class="tab-btn active" onclick="backupUI.showTab('backups')">Backups</button>
                    <button class="tab-btn" onclick="backupUI.showTab('settings')">Ρυθμίσεις</button>
                </div>
                
                <div class="backup-tab-content" id="backupsTab">
                    <div class="backup-actions">
                        <button class="btn-backup-now" onclick="backupUI.createBackup()">
                             Δημιουργία Backup
                        </button>
                    </div>
                    <div class="backup-list" id="backupList">
                        ${this.renderBackupList()}
                    </div>
                </div>
                
                <div class="backup-tab-content hidden" id="settingsTab">
                    ${this.renderSettings()}
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        this.addStyles();
    }

    // Render backup list
    renderBackupList() {
        if (this.backups.length === 0) {
            return '<p class="no-backups">Δεν υπάρχουν backups</p>';
        }

        return this.backups.map(b => `
            <div class="backup-item">
                <div class="backup-info">
                    <strong>${this.formatDate(b.created_at || b.timestamp)}</strong>
                    <span class="backup-meta">
                        ${this.formatSize(b.size_bytes || 0)}
                        ${b.compressed ? '[PKG]' : ''}
                        ${b.encrypted ? '' : ''}
                        ${b.manual ? '' : '⏰'}
                    </span>
                    <span class="backup-stats">
                        ${b.stats ? `${b.stats.customers || 0} πελάτες, ${b.stats.products || 0} προϊόντα` : ''}
                    </span>
                </div>
                <div class="backup-actions-row">
                    <button class="btn-restore" onclick="backupUI.restoreBackup('${b.name}')">↩️</button>
                    <button class="btn-delete-backup" onclick="backupUI.deleteBackup('${b.name}')">️</button>
                </div>
            </div>
        `).join('');
    }

    // Render settings
    renderSettings() {
        return `
            <div class="backup-setting">
                <label>
                    <input type="checkbox" id="backupEnabled" ${this.config.enabled ? 'checked' : ''} 
                           onchange="backupUI.updateConfig()">
                    Αυτόματο Backup
                </label>
            </div>
            <div class="backup-setting">
                <label>Backup κάθε:</label>
                <select id="backupInterval" onchange="backupUI.updateConfig()">
                    <option value="6" ${this.config.interval_hours == 6 ? 'selected' : ''}>6 ώρες</option>
                    <option value="12" ${this.config.interval_hours == 12 ? 'selected' : ''}>12 ώρες</option>
                    <option value="24" ${this.config.interval_hours == 24 ? 'selected' : ''}>24 ώρες</option>
                    <option value="48" ${this.config.interval_hours == 48 ? 'selected' : ''}>2 μέρες</option>
                    <option value="168" ${this.config.interval_hours == 168 ? 'selected' : ''}>1 εβδομάδα</option>
                </select>
            </div>
            <div class="backup-setting">
                <label>Διατήρηση για:</label>
                <select id="backupKeepDays" onchange="backupUI.updateConfig()">
                    <option value="7" ${this.config.keep_days == 7 ? 'selected' : ''}>7 μέρες</option>
                    <option value="14" ${this.config.keep_days == 14 ? 'selected' : ''}>14 μέρες</option>
                    <option value="30" ${this.config.keep_days == 30 ? 'selected' : ''}>30 μέρες</option>
                    <option value="60" ${this.config.keep_days == 60 ? 'selected' : ''}>60 μέρες</option>
                    <option value="90" ${this.config.keep_days == 90 ? 'selected' : ''}>90 μέρες</option>
                </select>
            </div>
            <div class="backup-setting">
                <label>
                    <input type="checkbox" id="backupCompress" ${this.config.compress ? 'checked' : ''} 
                           onchange="backupUI.updateConfig()">
                    Συμπίεση (μικρότερο μέγεθος)
                </label>
            </div>
            <div class="backup-setting">
                <label>
                    <input type="checkbox" id="backupEncrypt" ${this.config.encrypt ? 'checked' : ''} 
                           onchange="backupUI.updateConfig()">
                    Κρυπτογράφηση (AES-128)
                </label>
            </div>
            <div class="backup-info-box">
                <p> Τελευταίο backup: ${this.config.last_backup ? this.formatDate(this.config.last_backup) : 'Ποτέ'}</p>
                <p>[CHART] Συνολικά backups: ${this.config.backup_count || 0}</p>
            </div>
        `;
    }

    // Show tab
    showTab(tab) {
        document.querySelectorAll('.backup-tab-content').forEach(t => t.classList.add('hidden'));
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        
        document.getElementById(`${tab}Tab`).classList.remove('hidden');
        event.target.classList.add('active');
    }

    // Create backup
    async createBackup() {
        if (!confirm('Δημιουργία backup τώρα;')) return;

        try {
            showLoading();
            const result = await this.api.post('/api/backup/create', {});
            showToast('Backup δημιουργήθηκε!', 'success');
            
            // Refresh list
            const backupsRes = await this.api.get('/api/backup/list');
            this.backups = backupsRes.backups || [];
            document.getElementById('backupList').innerHTML = this.renderBackupList();
        } catch (error) {
            showToast('Σφάλμα: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Restore backup
    async restoreBackup(name) {
        if (!confirm('[!]️ Επαναφορά backup;\n\nΑυτή η ενέργεια θα αντικαταστήσει όλα τα τρέχοντα δεδομένα!')) return;

        try {
            showLoading();
            await this.api.post(`/api/backup/restore/${name}`, {});
            showToast('Backup επαναφέρθηκε! Επανεκκινήστε την εφαρμογή.', 'success');
            this.closeModal();
        } catch (error) {
            showToast('Σφάλμα: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    // Delete backup
    async deleteBackup(name) {
        if (!confirm('Διαγραφή αυτού του backup;')) return;

        try {
            await this.api.delete(`/api/backup/${name}`);
            showToast('Backup διαγράφηκε', 'success');
            
            // Refresh list
            const backupsRes = await this.api.get('/api/backup/list');
            this.backups = backupsRes.backups || [];
            document.getElementById('backupList').innerHTML = this.renderBackupList();
        } catch (error) {
            showToast('Σφάλμα: ' + error.message, 'error');
        }
    }

    // Update config
    async updateConfig() {
        const config = {
            enabled: document.getElementById('backupEnabled').checked,
            interval_hours: parseInt(document.getElementById('backupInterval').value),
            keep_days: parseInt(document.getElementById('backupKeepDays').value),
            compress: document.getElementById('backupCompress').checked,
            encrypt: document.getElementById('backupEncrypt').checked
        };

        try {
            await this.api.put('/api/backup/config', config);
            this.config = { ...this.config, ...config };
            showToast('Ρυθμίσεις αποθηκεύτηκαν', 'success');
        } catch (error) {
            showToast('Σφάλμα αποθήκευσης', 'error');
        }
    }

    // Close modal
    closeModal() {
        document.getElementById('backupModal')?.remove();
    }

    // Format date
    formatDate(dateStr) {
        if (!dateStr) return '-';
        return new Date(dateStr).toLocaleString('el-GR', {
            day: '2-digit', month: '2-digit', year: 'numeric',
            hour: '2-digit', minute: '2-digit'
        });
    }

    // Format size
    formatSize(bytes) {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    }

    // Add styles
    addStyles() {
        if (document.getElementById('backup-styles')) return;

        const style = document.createElement('style');
        style.id = 'backup-styles';
        style.textContent = `
            .backup-modal { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 10000; display: flex; align-items: center; justify-content: center; }
            .backup-backdrop { position: absolute; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.7); }
            .backup-content { position: relative; background: var(--card-bg, #132f4c); border-radius: 16px; width: 95%; max-width: 500px; max-height: 80vh; display: flex; flex-direction: column; }
            .backup-header { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; border-bottom: 1px solid rgba(255,255,255,0.1); }
            .backup-header h3 { margin: 0; color: var(--text-primary, #fff); }
            .backup-close { background: none; border: none; color: #888; font-size: 24px; cursor: pointer; }
            .backup-tabs { display: flex; border-bottom: 1px solid rgba(255,255,255,0.1); }
            .tab-btn { flex: 1; padding: 12px; background: none; border: none; color: #888; cursor: pointer; font-size: 14px; }
            .tab-btn.active { color: #ffd700; border-bottom: 2px solid #ffd700; }
            .backup-tab-content { padding: 16px; overflow-y: auto; flex: 1; }
            .backup-tab-content.hidden { display: none; }
            .backup-actions { margin-bottom: 15px; }
            .btn-backup-now { width: 100%; padding: 12px; background: linear-gradient(135deg, #ffd700, #ffaa00); border: none; border-radius: 8px; color: #1a1a2e; font-weight: 600; cursor: pointer; }
            .backup-list { display: flex; flex-direction: column; gap: 10px; }
            .backup-item { display: flex; justify-content: space-between; align-items: center; padding: 12px; background: rgba(255,255,255,0.05); border-radius: 8px; }
            .backup-info { display: flex; flex-direction: column; gap: 2px; }
            .backup-info strong { color: var(--text-primary, #fff); font-size: 14px; }
            .backup-meta { font-size: 12px; color: #888; }
            .backup-stats { font-size: 11px; color: #666; }
            .backup-actions-row { display: flex; gap: 8px; }
            .btn-restore, .btn-delete-backup { background: rgba(255,255,255,0.1); border: none; padding: 8px 12px; border-radius: 6px; cursor: pointer; font-size: 16px; }
            .btn-delete-backup { background: rgba(239,68,68,0.2); }
            .no-backups { text-align: center; color: #888; padding: 30px; }
            .backup-setting { margin-bottom: 15px; }
            .backup-setting label { display: flex; align-items: center; gap: 10px; color: var(--text-primary, #fff); }
            .backup-setting select { flex: 1; padding: 10px; background: rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2); border-radius: 8px; color: #fff; }
            .backup-setting input[type="checkbox"] { width: 20px; height: 20px; accent-color: #ffd700; }
            .backup-info-box { background: rgba(255,215,0,0.1); border: 1px solid rgba(255,215,0,0.3); padding: 15px; border-radius: 8px; margin-top: 20px; }
            .backup-info-box p { margin: 5px 0; color: #888; font-size: 13px; }
        `;
        document.head.appendChild(style);
    }
}

window.BackupManagerUI = BackupManagerUI;
