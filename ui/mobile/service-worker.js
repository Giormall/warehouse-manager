// Warehouse Manager Mobile - Service Worker
// Handles offline caching and background sync
const CACHE_NAME = 'wms-v5'; // Bumped version to force refresh
const urlsToCache = [
  './',
  './index.html',
  './styles.css',
  './manifest.json',
  './js/config.js',
  './js/utils.js',
  './js/database.js',
  './js/api.js',
  './js/main.js'
];

// Install event - cache files
self.addEventListener('install', event => {
  console.log('[OK] Service Worker: Installing...');

  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        console.log('[PKG] Service Worker: Caching files');
        return cache.addAll(urlsToCache);
      })
      .then(() => self.skipWaiting())
  );
});

// Activate event - cleanup old caches
self.addEventListener('activate', event => {
  console.log('[OK] Service Worker: Activating...');

  event.waitUntil(
    caches.keys()
      .then(cacheNames => {
        return Promise.all(
          cacheNames.map(cacheName => {
            if (cacheName !== CACHE_NAME) {
              console.log('️ Service Worker: Deleting old cache:', cacheName);
              return caches.delete(cacheName);
            }
          })
        );
      })
      .then(() => self.clients.claim())
  );
});

// Fetch event - serve from cache, fallback to network
self.addEventListener('fetch', event => {
  event.respondWith(
    caches.match(event.request)
      .then(response => {
        // Cache hit - return response
        if (response) {
          return response;
        }

        // Clone the request
        const fetchRequest = event.request.clone();

        return fetch(fetchRequest).then(response => {
          // Check if valid response
          if (!response || response.status !== 200 || response.type !== 'basic') {
            return response;
          }

          // Clone the response
          const responseToCache = response.clone();

          // Cache the new resource
          caches.open(CACHE_NAME)
            .then(cache => {
              cache.put(event.request, responseToCache);
            });

          return response;
        });
      })
      .catch(() => {
        // If both cache and network fail, show offline page
        return caches.match('/mobile/index.html');
      })
  );
});

// Background Sync (for offline form submissions)
self.addEventListener('sync', event => {
  console.log(' Service Worker: Background sync triggered');

  if (event.tag === 'sync-serials') {
    event.waitUntil(syncPendingData());
  }
});

async function syncPendingData() {
  // This will be triggered when connection is restored
  console.log('[UP] Syncing pending data...');

  // Notify the app to sync
  const clients = await self.clients.matchAll();
  clients.forEach(client => {
    client.postMessage({
      type: 'SYNC_NOW'
    });
  });
}

// Push notifications (optional - for future use)
self.addEventListener('push', event => {
  const options = {
    body: event.data ? event.data.text() : 'Νέα ειδοποίηση',
    icon: '/mobile/icons/icon-192.png',
    badge: '/mobile/icons/icon-192.png',
    vibrate: [200, 100, 200],
  };

  event.waitUntil(
    self.registration.showNotification('Warehouse Manager', options)
  );
});

console.log('[OK] Service Worker loaded');