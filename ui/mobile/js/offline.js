// Warehouse Manager - Offline Manager
// Handles offline data storage and sync

class OfflineManager {
    constructor() {
        this.dbName = 'WMS_Offline';
        this.dbVersion = 1;
        this.db = null;
        this.syncInProgress = false;
    }

    // Initialize IndexedDB
    async init() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.dbName, this.dbVersion);
            
            request.onerror = () => reject(request.error);
            request.onsuccess = () => {
                this.db = request.result;
                resolve(this.db);
            };
            
            request.onupgradeneeded = (event) => {
                const db = event.target.result;
                
                // Cached API data
                if (!db.objectStoreNames.contains('cache')) {
                    db.createObjectStore('cache', { keyPath: 'key' });
                }
                
                // Pending actions queue
                if (!db.objectStoreNames.contains('queue')) {
                    const store = db.createObjectStore('queue', { keyPath: 'id', autoIncrement: true });
                    store.createIndex('timestamp', 'timestamp');
                }
                
                // Local data store
                if (!db.objectStoreNames.contains('local')) {
                    db.createObjectStore('local', { keyPath: 'key' });
                }
            };
        });
    }

    // Save data to cache
    async cacheData(key, data) {
        const tx = this.db.transaction('cache', 'readwrite');
        const store = tx.objectStore('cache');
        
        await store.put({
            key: key,
            data: data,
            timestamp: Date.now()
        });
        
        return new Promise((resolve, reject) => {
            tx.oncomplete = () => resolve();
            tx.onerror = () => reject(tx.error);
        });
    }

    // Get cached data
    async getCachedData(key) {
        const tx = this.db.transaction('cache', 'readonly');
        const store = tx.objectStore('cache');
        
        return new Promise((resolve, reject) => {
            const request = store.get(key);
            request.onsuccess = () => resolve(request.result?.data);
            request.onerror = () => reject(request.error);
        });
    }

    // Add action to queue
    async queueAction(action) {
        const tx = this.db.transaction('queue', 'readwrite');
        const store = tx.objectStore('queue');
        
        await store.add({
            ...action,
            timestamp: Date.now(),
            synced: false
        });
        
        return new Promise((resolve, reject) => {
            tx.oncomplete = () => {
                this.updatePendingBadge();
                resolve();
            };
            tx.onerror = () => reject(tx.error);
        });
    }

    // Get pending actions count
    async getPendingCount() {
        const tx = this.db.transaction('queue', 'readonly');
        const store = tx.objectStore('queue');
        
        return new Promise((resolve, reject) => {
            const request = store.count();
            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    // Process queue when online
    async processQueue() {
        if (this.syncInProgress || !navigator.onLine) return;
        
        this.syncInProgress = true;
        
        const tx = this.db.transaction('queue', 'readwrite');
        const store = tx.objectStore('queue');
        
        const request = store.getAll();
        
        request.onsuccess = async () => {
            const actions = request.result;
            
            for (const action of actions) {
                try {
                    const response = await fetch(action.url, {
                        method: action.method,
                        headers: action.headers,
                        body: action.body
                    });
                    
                    if (response.ok) {
                        // Remove from queue
                        const deleteTx = this.db.transaction('queue', 'readwrite');
                        deleteTx.objectStore('queue').delete(action.id);
                        console.log('[Offline] Synced:', action.url);
                    }
                } catch (error) {
                    console.error('[Offline] Sync failed:', action.url, error);
                    break;
                }
            }
            
            this.syncInProgress = false;
            this.updatePendingBadge();
            localStorage.setItem('lastSync', Date.now().toString());
        };
    }

    // Update pending badge
    async updatePendingBadge() {
        const count = await this.getPendingCount();
        const badge = document.getElementById('offlineBadge');
        if (badge) {
            badge.textContent = count;
            badge.style.display = count > 0 ? 'flex' : 'none';
        }
    }

    // Check if online
    isOnline() {
        return navigator.onLine;
    }
}

// GPS Manager
class GPSManager {
    constructor(apiClient) {
        this.api = apiClient;
        this.watchId = null;
        this.lastUpdate = null;
        this.updateInterval = 30000; // 30 seconds
    }

    // Start tracking
    startTracking(userId, username) {
        if (!navigator.geolocation) {
            console.error('[GPS] Geolocation not supported');
            return false;
        }

        this.userId = userId;
        this.username = username;

        // Watch position
        this.watchId = navigator.geolocation.watchPosition(
            (position) => this.onPositionUpdate(position),
            (error) => this.onPositionError(error),
            {
                enableHighAccuracy: true,
                maximumAge: 10000,
                timeout: 5000
            }
        );

        console.log('[GPS] Tracking started');
        return true;
    }

    // Stop tracking
    stopTracking() {
        if (this.watchId) {
            navigator.geolocation.clearWatch(this.watchId);
            this.watchId = null;
            console.log('[GPS] Tracking stopped');
        }
    }

    // Position update handler
    async onPositionUpdate(position) {
        const now = Date.now();
        
        // Throttle updates
        if (this.lastUpdate && (now - this.lastUpdate) < this.updateInterval) {
            return;
        }
        
        this.lastUpdate = now;

        const data = {
            user_id: this.userId,
            username: this.username,
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
            altitude: position.coords.altitude,
            speed: position.coords.speed,
            heading: position.coords.heading,
            battery_level: await this.getBatteryLevel()
        };

        try {
            await this.api.post('/api/gps/update', data);
            console.log('[GPS] Location updated');
        } catch (error) {
            console.error('[GPS] Update failed:', error);
        }
    }

    // Get battery level
    async getBatteryLevel() {
        try {
            if (navigator.getBattery) {
                const battery = await navigator.getBattery();
                return Math.round(battery.level * 100);
            }
        } catch (e) {}
        return null;
    }

    // Position error handler
    onPositionError(error) {
        console.error('[GPS] Error:', error.message);
    }

    // Get current position once
    getCurrentPosition() {
        return new Promise((resolve, reject) => {
            navigator.geolocation.getCurrentPosition(resolve, reject, {
                enableHighAccuracy: true,
                timeout: 10000
            });
        });
    }
}

// Photo Manager
class PhotoManager {
    constructor(apiClient) {
        this.api = apiClient;
    }

    // Capture photo from camera
    async capturePhoto() {
        return new Promise((resolve, reject) => {
            const input = document.createElement('input');
            input.type = 'file';
            input.accept = 'image/*';
            input.capture = 'environment'; // Use back camera
            
            input.onchange = async (e) => {
                const file = e.target.files[0];
                if (file) {
                    const base64 = await this.fileToBase64(file);
                    const gps = await this.getPhotoLocation();
                    resolve({
                        file: file,
                        base64: base64,
                        name: file.name,
                        type: file.type,
                        gps: gps
                    });
                } else {
                    reject(new Error('No file selected'));
                }
            };
            
            input.click();
        });
    }

    // Convert file to base64
    fileToBase64(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => {
                // Remove data:image/...;base64, prefix
                const base64 = reader.result.split(',')[1];
                resolve(base64);
            };
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    }

    // Get GPS location for photo
    async getPhotoLocation() {
        try {
            const position = await new Promise((resolve, reject) => {
                navigator.geolocation.getCurrentPosition(resolve, reject, {
                    enableHighAccuracy: true,
                    timeout: 5000
                });
            });
            return {
                latitude: position.coords.latitude,
                longitude: position.coords.longitude
            };
        } catch (e) {
            return null;
        }
    }

    // Upload photo
    async uploadPhoto(entityType, entityId, photoData, description = null) {
        const payload = {
            entity_type: entityType,
            entity_id: entityId,
            file_data: photoData.base64,
            original_name: photoData.name,
            mime_type: photoData.type,
            description: description,
            gps_latitude: photoData.gps?.latitude,
            gps_longitude: photoData.gps?.longitude
        };

        return await this.api.post('/api/attachments', payload);
    }

    // Get photos for entity
    async getPhotos(entityType, entityId) {
        return await this.api.get(`/api/attachments/entity/${entityType}/${entityId}`);
    }

    // Delete photo
    async deletePhoto(attachmentId) {
        return await this.api.delete(`/api/attachments/${attachmentId}`);
    }
}

// Export managers
window.OfflineManager = OfflineManager;
window.GPSManager = GPSManager;
window.PhotoManager = PhotoManager;
