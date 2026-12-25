// scripts/prerender.js fills in the two values below after each build. So every
// release changes this file, which is how phones notice that there is a new version.
const VERSION = '__VERSION__';
const FILES = ['__FILES__'];

const CACHE_NAME = `theek-hua-${VERSION}`;
const SHELL = '/app.html';
// On a very weak signal, open the stored app instead of a blank screen.
const PATIENCE_MS = 4000;

/** Files under /assets/ never change, so take them from the last version if it has them. */
async function store(cache, url) {
  const known = url.startsWith('/assets/') && (await caches.match(url));
  const response = known || (await fetch(url, { cache: 'reload' }));
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  await cache.put(url, response);
}

// The whole app is stored, so every page opens without internet. A new version
// waits until the person accepts it, so the page never changes under them.
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all([SHELL, ...FILES].map((url) => store(cache, url))),
    ),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(names.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name))),
      )
      .then(() => self.clients.claim()),
  );
});

async function openPage(request) {
  const stored = await caches.match(SHELL);
  if (!stored) return fetch(request);
  let timer;
  const tooSlow = new Promise((resolve) => {
    timer = setTimeout(() => resolve(stored), PATIENCE_MS);
  });
  const fromNetwork = fetch(request)
    .then((response) => (response.status >= 500 ? stored : response))
    .catch(() => stored);
  const response = await Promise.race([fromNetwork, tooSlow]);
  clearTimeout(timer);
  return response;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  // Reports always come fresh from the API; map pictures come from other sites.
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;

  if (request.mode === 'navigate') event.respondWith(openPage(request));
  else event.respondWith(caches.match(request).then((stored) => stored || fetch(request)));
});

// A phone notification from backend/notifications/push.py.
self.addEventListener('push', (event) => {
  if (!event.data) return;
  const { id, title, body, path } = event.data.json();
  event.waitUntil(
    Promise.all([
      self.registration.showNotification(title, {
        body,
        tag: id,
        icon: '/icons/app-icon-192.png',
        badge: '/icons/badge.png',
        data: { path },
      }),
      // An open app shows the new number at its bell.
      self.clients
        .matchAll({ type: 'window' })
        .then((pages) => pages.forEach((page) => page.postMessage({ type: 'NEWS' }))),
    ]),
  );
});

async function openFromNotification(path) {
  const url = new URL(path || '/dashboard/notifications', self.location.origin);
  if (url.origin !== self.location.origin) return;
  const [page] = await self.clients.matchAll({ type: 'window' });
  if (!page) {
    await self.clients.openWindow(url.href);
    return;
  }
  // The open app changes page by itself, without loading everything again.
  page.postMessage({ type: 'OPEN', path: url.pathname + url.search });
  await page.focus();
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(openFromNotification(event.notification.data && event.notification.data.path));
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});
