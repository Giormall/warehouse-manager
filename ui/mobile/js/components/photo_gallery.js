// Warehouse Manager - Photo Gallery Component
// UI for viewing, capturing and managing photos

class PhotoGallery {
    constructor(container, entityType, entityId, api) {
        this.container = container;
        this.entityType = entityType;
        this.entityId = entityId;
        this.api = api;
        this.photos = [];
        this.photoManager = new PhotoManager(api);
    }

    async render() {
        await this.loadPhotos();
        this.container.innerHTML = `
            <div class="photo-gallery">
                <div class="gallery-header">
                    <h4> Φωτογραφίες (${this.photos.length})</h4>
                    <button class="btn-capture" onclick="photoGallery.capturePhoto()"> Λήψη</button>
                </div>
                <div class="gallery-grid" id="photoGrid">${this.renderPhotos()}</div>
            </div>
        `;
        this.addStyles();
    }

    renderPhotos() {
        if (this.photos.length === 0) {
            return '<p class="no-photos">Δεν υπάρχουν φωτογραφίες</p>';
        }
        return this.photos.map(photo => `
            <div class="photo-item" data-id="${photo.id}">
                <img src="/api/attachments/${photo.id}/download" alt="${photo.original_name}" onclick="photoGallery.viewPhoto(${photo.id})">
                <div class="photo-info">
                    <span>${this.formatDate(photo.created_at)}</span>
                    ${photo.gps_latitude ? '<span></span>' : ''}
                </div>
                <button class="photo-delete" onclick="photoGallery.deletePhoto(${photo.id})">️</button>
            </div>
        `).join('');
    }

    async loadPhotos() {
        try {
            const response = await this.api.get(`/api/attachments/entity/${this.entityType}/${this.entityId}`);
            this.photos = response.attachments || [];
        } catch (error) {
            this.photos = [];
        }
    }

    async capturePhoto() {
        try {
            showLoading();
            const photoData = await this.photoManager.capturePhoto();
            const description = prompt('Περιγραφή (προαιρετική):');
            const result = await this.photoManager.uploadPhoto(this.entityType, this.entityId, photoData, description);
            if (result.success) {
                showToast('Φωτογραφία αποθηκεύτηκε!', 'success');
                await this.render();
            }
        } catch (error) {
            showToast('Σφάλμα: ' + error.message, 'error');
        } finally {
            hideLoading();
        }
    }

    viewPhoto(photoId) {
        const photo = this.photos.find(p => p.id === photoId);
        if (!photo) return;
        const viewer = document.createElement('div');
        viewer.className = 'photo-viewer';
        viewer.innerHTML = `
            <div class="viewer-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="viewer-content">
                <img src="/api/attachments/${photoId}/download" alt="Photo">
                <div class="viewer-info">
                    <p><strong>${photo.original_name}</strong></p>
                    <p>${this.formatDate(photo.created_at)}</p>
                    ${photo.description ? `<p>${photo.description}</p>` : ''}
                    ${photo.gps_latitude ? `<p> ${photo.gps_latitude.toFixed(6)}, ${photo.gps_longitude.toFixed(6)}</p>` : ''}
                </div>
                <button class="viewer-close" onclick="this.parentElement.parentElement.remove()"></button>
            </div>
        `;
        document.body.appendChild(viewer);
    }

    async deletePhoto(photoId) {
        if (!confirm('Διαγραφή φωτογραφίας;')) return;
        try {
            showLoading();
            await this.photoManager.deletePhoto(photoId);
            showToast('Διαγράφηκε', 'success');
            await this.render();
        } catch (error) {
            showToast('Σφάλμα', 'error');
        } finally {
            hideLoading();
        }
    }

    formatDate(dateStr) {
        return new Date(dateStr).toLocaleDateString('el-GR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
    }

    addStyles() {
        if (document.getElementById('photo-gallery-styles')) return;
        const style = document.createElement('style');
        style.id = 'photo-gallery-styles';
        style.textContent = `
            .photo-gallery { padding: 15px; background: rgba(255,255,255,0.05); border-radius: 12px; margin-top: 15px; }
            .gallery-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; }
            .gallery-header h4 { margin: 0; color: #fff; font-size: 16px; }
            .btn-capture { background: linear-gradient(135deg, #ffd700, #ffaa00); border: none; color: #1a1a2e; padding: 8px 16px; border-radius: 20px; font-weight: 600; cursor: pointer; }
            .gallery-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
            .photo-item { position: relative; aspect-ratio: 1; border-radius: 8px; overflow: hidden; background: rgba(0,0,0,0.3); }
            .photo-item img { width: 100%; height: 100%; object-fit: cover; cursor: pointer; }
            .photo-info { position: absolute; bottom: 0; left: 0; right: 0; padding: 4px 8px; background: rgba(0,0,0,0.7); font-size: 10px; color: #fff; display: flex; justify-content: space-between; }
            .photo-delete { position: absolute; top: 5px; right: 5px; background: rgba(255,0,0,0.8); border: none; border-radius: 50%; width: 24px; height: 24px; cursor: pointer; opacity: 0; transition: opacity 0.2s; }
            .photo-item:hover .photo-delete { opacity: 1; }
            .no-photos { color: #888; text-align: center; padding: 30px; grid-column: 1/-1; }
            .photo-viewer { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 10000; display: flex; align-items: center; justify-content: center; }
            .viewer-backdrop { position: absolute; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.9); }
            .viewer-content { position: relative; max-width: 90%; max-height: 90%; }
            .viewer-content img { max-width: 100%; max-height: 80vh; border-radius: 8px; }
            .viewer-info { background: rgba(0,0,0,0.8); padding: 15px; border-radius: 8px; margin-top: 10px; color: #fff; }
            .viewer-info p { margin: 5px 0; font-size: 14px; }
            .viewer-close { position: absolute; top: -40px; right: 0; background: none; border: none; color: #fff; font-size: 30px; cursor: pointer; }
        `;
        document.head.appendChild(style);
    }
}

// GPS Live Map Component
class GPSLiveMap {
    constructor(container, api) {
        this.container = container;
        this.api = api;
        this.locations = [];
    }

    async render() {
        await this.loadLocations();
        this.container.innerHTML = `
            <div class="gps-map-container">
                <div class="map-header">
                    <h4> Τεχνικοί στο Πεδίο (${this.locations.length})</h4>
                    <button class="btn-refresh" onclick="gpsMap.refresh()"></button>
                </div>
                <div class="technicians-list">${this.renderTechnicians()}</div>
            </div>
        `;
        this.addStyles();
    }

    renderTechnicians() {
        if (this.locations.length === 0) return '<p class="no-data">Κανένας τεχνικός online</p>';
        return this.locations.map(loc => `
            <div class="technician-card ${loc.status || 'active'}">
                <div class="tech-avatar">${(loc.username || '?').charAt(0).toUpperCase()}</div>
                <div class="tech-info">
                    <strong>${loc.username || 'User ' + loc.user_id}</strong>
                    <span class="tech-status">${this.getStatusLabel(loc.status)}</span>
                    <span class="tech-time"> ${this.timeAgo(loc.last_update)}</span>
                    ${loc.battery_level ? `<span> ${loc.battery_level}%</span>` : ''}
                </div>
                <button class="btn-locate" onclick="gpsMap.openMap(${loc.latitude}, ${loc.longitude})">️</button>
            </div>
        `).join('');
    }

    async loadLocations() {
        try {
            const response = await this.api.get('/api/gps/current');
            this.locations = response.locations || [];
        } catch (error) {
            this.locations = [];
        }
    }

    async refresh() {
        await this.loadLocations();
        const list = this.container.querySelector('.technicians-list');
        if (list) list.innerHTML = this.renderTechnicians();
    }

    openMap(lat, lng) {
        window.open(`https://www.google.com/maps?q=${lat},${lng}`, '_blank');
    }

    getStatusLabel(status) {
        return { 'active': '[GREEN] Ενεργός', 'inactive': ' Ανενεργός', 'busy': '[RED] Απασχολημένος', 'break': '[YELLOW] Διάλειμμα' }[status] || '[GREEN] Ενεργός';
    }

    timeAgo(dateStr) {
        const diff = Math.floor((new Date() - new Date(dateStr)) / 1000);
        if (diff < 60) return 'Τώρα';
        if (diff < 3600) return `${Math.floor(diff / 60)} λεπτά`;
        return `${Math.floor(diff / 3600)} ώρες`;
    }

    addStyles() {
        if (document.getElementById('gps-map-styles')) return;
        const style = document.createElement('style');
        style.id = 'gps-map-styles';
        style.textContent = `
            .gps-map-container { padding: 15px; background: rgba(255,255,255,0.05); border-radius: 12px; }
            .map-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; }
            .map-header h4 { margin: 0; color: #fff; }
            .btn-refresh { background: none; border: 1px solid rgba(255,255,255,0.2); color: #fff; padding: 8px 12px; border-radius: 8px; cursor: pointer; }
            .technicians-list { display: flex; flex-direction: column; gap: 10px; }
            .technician-card { display: flex; align-items: center; background: rgba(255,255,255,0.1); padding: 12px; border-radius: 10px; gap: 12px; }
            .technician-card.active { border-left: 3px solid #4ade80; }
            .technician-card.busy { border-left: 3px solid #f87171; }
            .technician-card.break { border-left: 3px solid #fbbf24; }
            .tech-avatar { width: 40px; height: 40px; background: linear-gradient(135deg, #ffd700, #ffaa00); border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: bold; color: #1a1a2e; }
            .tech-info { flex: 1; display: flex; flex-direction: column; }
            .tech-info strong { color: #fff; font-size: 14px; }
            .tech-status, .tech-time { font-size: 12px; color: #888; }
            .btn-locate { background: rgba(255,255,255,0.1); border: none; padding: 10px; border-radius: 8px; font-size: 18px; cursor: pointer; }
            .no-data { color: #888; text-align: center; padding: 30px; }
        `;
        document.head.appendChild(style);
    }
}

window.PhotoGallery = PhotoGallery;
window.GPSLiveMap = GPSLiveMap;
