/**
 * PWA Installation utilities
 */

const devLog = (...args: unknown[]) => {
  if (import.meta.env.DEV) {
    console.log(...args);
  }
};

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

class PWAInstaller {
  private deferredPrompt: BeforeInstallPromptEvent | null = null;
  private isInstalled = false;

  constructor() {
    this.init();
  }

  private init() {
    // Listen for beforeinstallprompt event
    window.addEventListener('beforeinstallprompt', (e) => {
      e.preventDefault();
      this.deferredPrompt = e as BeforeInstallPromptEvent;
      devLog('[PWA] Install prompt available');
      
      // Dispatch custom event for app to show install button
      window.dispatchEvent(new CustomEvent('pwa-install-available'));
    });

    // Check if already installed (including iOS Safari standalone mode)
    if (
      window.matchMedia('(display-mode: standalone)').matches ||
      (window.navigator as Navigator & { standalone?: boolean }).standalone === true
    ) {
      this.isInstalled = true;
      devLog('[PWA] App is running in standalone mode');
    }

    // Listen for app installed event
    window.addEventListener('appinstalled', () => {
      this.isInstalled = true;
      devLog('[PWA] App installed successfully');
      window.dispatchEvent(new CustomEvent('pwa-installed'));
    });
  }

  /**
   * Check if install prompt is available
   */
  canInstall(): boolean {
    return this.deferredPrompt !== null && !this.isInstalled;
  }

  /**
   * Check if app is already installed
   */
  isAppInstalled(): boolean {
    return this.isInstalled;
  }

  /**
   * Show install prompt
   */
  async showInstallPrompt(): Promise<boolean> {
    if (!this.deferredPrompt) {
      devLog('[PWA] Install prompt not available');
      return false;
    }

    try {
      await this.deferredPrompt.prompt();
      const { outcome } = await this.deferredPrompt.userChoice;
      
      devLog(`[PWA] User ${outcome} the install prompt`);
      
      // Clear the prompt
      this.deferredPrompt = null;
      
      return outcome === 'accepted';
    } catch (error) {
      console.error('[PWA] Error showing install prompt:', error);
      return false;
    }
  }

  /**
   * Get install instructions based on platform
   */
  getInstallInstructions(): string {
    const ua = navigator.userAgent.toLowerCase();
    
    if (/iphone|ipad|ipod/.test(ua)) {
      return 'Tap the Share button and select "Add to Home Screen"';
    }
    
    if (/android/.test(ua)) {
      if (/chrome/.test(ua)) {
        return 'Tap the menu button and select "Install App" or "Add to Home Screen"';
      }
      return 'Look for the "Add to Home Screen" option in your browser menu';
    }
    
    if (/macintosh|mac os x/.test(ua)) {
      return 'Click the install icon in the address bar or browser menu';
    }
    
    if (/windows/.test(ua)) {
      return 'Click the install icon in the address bar';
    }
    
    return 'Look for the install option in your browser';
  }

  /**
   * Check if platform supports PWA
   */
  isPWASupported(): boolean {
    return 'serviceWorker' in navigator;
  }
}

// Singleton instance
export const pwaInstaller = new PWAInstaller();

const CHECK_GAP_MS = 60 * 60 * 1000;

let updateWaiting = false;

/** For a screen that appears after the event was already sent. */
export const isUpdateWaiting = () => updateWaiting;

function announceUpdate() {
  updateWaiting = true;
  window.dispatchEvent(new CustomEvent('pwa-update-available'));
}

/**
 * Register service worker
 */
export async function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!('serviceWorker' in navigator)) {
    devLog('[PWA] Service Worker not supported');
    return null;
  }

  try {
    const registration = await navigator.serviceWorker.register('/service-worker.js', {
      scope: '/',
    });

    devLog('[PWA] Service Worker registered:', registration.scope);

    // An installed app stays open for days, so look for a new version whenever
    // the person comes back to it, at most once an hour.
    let lastCheck = Date.now();
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState !== 'visible' || Date.now() - lastCheck < CHECK_GAP_MS) return;
      lastCheck = Date.now();
      registration.update().catch(() => {}); // no internet: next time
    });

    // A new version may already have been waiting before this page opened.
    if (registration.waiting && navigator.serviceWorker.controller) announceUpdate();

    // Handle service worker updates
    registration.addEventListener('updatefound', () => {
      const newWorker = registration.installing;
      if (newWorker) {
        newWorker.addEventListener('statechange', () => {
          if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
            // New service worker available
            devLog('[PWA] New version available');
            announceUpdate();
          }
        });
      }
    });

    return registration;
  } catch (error) {
    console.error('[PWA] Service Worker registration failed:', error);
    return null;
  }
}

/**
 * Unregister service worker (for development/testing)
 */
export async function unregisterServiceWorker(): Promise<boolean> {
  if (!('serviceWorker' in navigator)) {
    return false;
  }

  try {
    const registration = await navigator.serviceWorker.getRegistration();
    if (registration) {
      const result = await registration.unregister();
      devLog('[PWA] Service Worker unregistered:', result);
      return result;
    }
    return false;
  } catch (error) {
    console.error('[PWA] Service Worker unregister failed:', error);
    return false;
  }
}
