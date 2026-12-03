// Service Worker for Warehouse Manager Mobile
// Enables offline functionality with caching
// VERSION 7 - Mobile scanner redesign

const CACHE_NAME = 'wms-v8';
const OFFLINE_URL = '/mobile/offline.html';

// Files to cache for offline use
const STATIC_CACHE = [
    '/mobile/',
    '/mobile/index.html',
    '/mobile/styles.css',
    '/mobile/manifest.json',
    '/mobile/js/config.js',
    '/mobile/js/utils.js',
    '/mobile/js/database.js',
    '/mobile/js/api.js',
    '/mobile/js/auth.js',
    '/mobile/js/main.js',
    '/mobile/js/offline.js',
    '/mobile/js/screens/login.js',
    '/mobile/js/screens/dashboard.js',
    '/mobile/js/screens/customers.js',
    '/mobile/js/screens/products.js',
    '/mobile/js/screens/quotations.js',
    '/mobile/js/screens/messages.js',
    '/mobile/js/screens/settings.js',
    '/mobile/js/screens/users.js',
    '/mobile/js/screens/quick_scan.js',
    '/mobile/js/modals/customer_history.js',
    '/mobile/js/modals/serial_form.js',
    '/mobile/js/modals/customer_picker_modal.js',
    '/mobile/js/modals/quotation_modal.js',
    '/mobile/js/modals/customer_form.js',
    '/mobile/js/modals/product_form.js',
    '/mobile/js/components/photo_gallery.js',
    '/mobile/js/components/global_search.js',
    '/mobile/js/components/bulk_operations.js',
    '/mobile/js/components/theme_manager.js',
    '/mobile/js/components/dashboard_charts.js',
    '/mobile/js/components/export_manager.js',
    '/mobile/js/components/drag_drop.js',
    '/mobile/js/components/backup_manager.js',
    '/mobile/offline.html'
];

// API endpoints to cache
const API_CACHE_ROUTES = [
    '/api/products',
    '/api/customers',
    '/api/serials',
    '/api/quotations'
];

// Install event - cache static files
self.addEventListener('install', (event) => {
    console.log('[SW] Installing v5...');
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then((cache) => {
                console.log('[SW] Caching static files');
                // Cache files individually to avoid failing on missing files
                return Promise.allSettled(
                    STATIC_CACHE.map(url => 
                        cache.add(url).catch(err => console.log('[SW] Failed to cache:', url))
                    )
                );
            })
            .then(() => self.skipWaiting())
    );
});

// Activate event - cleanup old caches
self.addEventListener('activate', (event) => {
    console.log('[SW] Activating v5...');
    event.waitUntil(
        caches.keys()
            .then((cacheNames) => {
                return Promise.all(
                    cacheNames
                        .filter((name) => name !== CACHE_NAME)
                        .map((name) => {
                            console.log('[SW] Deleting old cache:', name);
                            return caches.delete(name);
                        })
                );
            })
            .then(() => self.clients.claim())
    );
});

// Fetch event - network first, cache fallback
self.addEventListener('fetch', (event) => {
    const url = new URL(event.request.url);
    
    // Skip non-GET requests
    if (event.request.method !== 'GET') {
        return;
    }
    
    // API requests - network first
    if (url.pathname.startsWith('/api/')) {
        event.respondWith(
            fetch(event.request)
                .then((response) => {
                    // Cache successful API responses
                    if (response.ok && API_CACHE_ROUTES.some(route => url.pathname.startsWith(route))) {
                        const clonedResponse = response.clone();
                        caches.open(CACHE_NAME).then((cache) => {
                            cache.put(event.request, clonedResponse);
                        });
                    }
                    return response;
                })
                .catch(() => {
                    // Try cache if network fails
                    return caches.match(event.request);
                })
        );
        return;
    }
    
    // Static files - network first with cache fallback
    event.respondWith(
        fetch(event.request)
            .then((response) => {
                // Cache successful responses
                if (response.ok) {
                    const clonedResponse = response.clone();
                    caches.open(CACHE_NAME).then((cache) => {
                        cache.put(event.request, clonedResponse);
                    });
                }
                return response;
            })
            .catch(() => {
                // Try cache
                return caches.match(event.request)
                    .then((cachedResponse) => {
                        if (cachedResponse) {
                            return cachedResponse;
                        }
                        // Return offline page for navigation requests
                        if (event.request.mode === 'navigate') {
                            return caches.match(OFFLINE_URL);
                        }
                        return new Response('Offline', { status: 503 });
                    });
            })
    );
});

// Background sync for offline actions
self.addEventListener('sync', (event) => {
    if (event.tag === 'sync-pending') {
        console.log('[SW] Background sync triggered');
        event.waitUntil(syncPendingActions());
    }
});

// Sync pending actions
async function syncPendingActions() {
    // This will be handled by the main app
    const clients = await self.clients.matchAll();
    clients.forEach(client => {
        client.postMessage({ type: 'SYNC_REQUIRED' });
    });
}

// Handle messages from main app
self.addEventListener('message', (event) => {
    if (event.data.type === 'SKIP_WAITING') {
        self.skipWaiting();
    }
    if (event.data.type === 'CLEAR_CACHE') {
        caches.delete(CACHE_NAME).then(() => {
            console.log('[SW] Cache cleared');
        });
    }
});

console.log('[SW] Service Worker v5 loaded');
