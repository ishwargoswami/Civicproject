import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.tsx';
import './index.css';
import 'leaflet/dist/leaflet.css';
import { registerServiceWorker, unregisterServiceWorker } from './utils/pwaInstall';

// The worker caches scripts, which would serve stale code during development.
if (import.meta.env.PROD) void registerServiceWorker();
else void unregisterServiceWorker();

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
