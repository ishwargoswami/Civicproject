import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Download, X, Smartphone, Share } from 'lucide-react';
import { pwaInstaller } from '../../utils/pwaInstall';
import { APP_NAME } from '../../utils/brand';

const DISMISS_COOLDOWN_MS = 3 * 24 * 60 * 60 * 1000; // 3 days
const SHOW_DELAY_MS = 30000; // The assistant greets first, in the same corner

function isDismissedRecently(): boolean {
  const dismissedAt = localStorage.getItem('pwa-prompt-dismissed');
  if (!dismissedAt) return false;
  const elapsed = Date.now() - Number(dismissedAt);
  return !Number.isNaN(elapsed) && elapsed < DISMISS_COOLDOWN_MS;
}

const PWAInstallPrompt: React.FC = () => {
  const [showPrompt, setShowPrompt] = useState(false);
  const [isInstalling, setIsInstalling] = useState(false);
  const [canNativeInstall, setCanNativeInstall] = useState(false);
  const [showManualHint, setShowManualHint] = useState(false);

  useEffect(() => {
    if (
      pwaInstaller.isAppInstalled() ||
      localStorage.getItem('pwa-installed') === 'true' ||
      isDismissedRecently()
    ) {
      return;
    }

    let timer: ReturnType<typeof setTimeout> | undefined;

    const schedulePrompt = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => {
        // Never cover the chat, or the form of someone who is reporting a problem.
        if (
          window.location.pathname.endsWith('/issues/new') ||
          document.querySelector('[data-chat]')
        ) {
          schedulePrompt();
          return;
        }
        setCanNativeInstall(pwaInstaller.canInstall());
        setShowPrompt(true);
      }, SHOW_DELAY_MS);
    };

    const handleInstallAvailable = () => {
      setCanNativeInstall(true);
      schedulePrompt();
    };

    const handleInstalled = () => {
      if (timer) clearTimeout(timer);
      setShowPrompt(false);
      localStorage.setItem('pwa-installed', 'true');
    };

    window.addEventListener('pwa-install-available', handleInstallAvailable);
    window.addEventListener('pwa-installed', handleInstalled);

    // iPhones never offer a prompt, so show how to do it by hand. Other
    // browsers fire the event above when installing is possible.
    if (/iphone|ipad|ipod/i.test(navigator.userAgent)) schedulePrompt();
    else if (pwaInstaller.canInstall()) handleInstallAvailable();

    return () => {
      if (timer) clearTimeout(timer);
      window.removeEventListener('pwa-install-available', handleInstallAvailable);
      window.removeEventListener('pwa-installed', handleInstalled);
    };
  }, []);

  const handleInstall = async () => {
    if (pwaInstaller.canInstall()) {
      setIsInstalling(true);
      const accepted = await pwaInstaller.showInstallPrompt();

      if (accepted) {
        setShowPrompt(false);
        localStorage.setItem('pwa-installed', 'true');
      } else {
        setIsInstalling(false);
      }
      return;
    }

    // Fallback for iOS Safari & browsers without beforeinstallprompt
    setShowManualHint(true);
  };

  const handleDismiss = () => {
    setShowPrompt(false);
    localStorage.setItem('pwa-prompt-dismissed', Date.now().toString());
  };

  if (!showPrompt || pwaInstaller.isAppInstalled()) {
    return null;
  }

  const instructions = pwaInstaller.getInstallInstructions();

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: 50 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: 50 }}
        className="fixed bottom-4 right-4 left-4 md:left-auto md:w-96 z-50"
      >
        <div className="relative bg-gradient-to-r from-blue-600 to-purple-600 rounded-xl shadow-2xl p-5 text-white">
          {/* Close button */}
          <button
            onClick={handleDismiss}
            className="absolute top-2 right-2 p-1 hover:bg-white/20 rounded-full transition-colors"
            aria-label="Dismiss"
          >
            <X className="w-4 h-4" />
          </button>

          <div className="flex items-start space-x-3">
            <div className="flex-shrink-0">
              <div className="w-11 h-11 bg-white/20 rounded-xl flex items-center justify-center">
                <Smartphone className="w-6 h-6" />
              </div>
            </div>

            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-base mb-1">
                Install {APP_NAME}
              </h3>
              <p className="text-xs sm:text-sm text-white/90 mb-3">
                Open it from your home screen, like any other app.
              </p>

              {/* Show platform-specific instructions when native prompt isn't supported */}
              {(!canNativeInstall || showManualHint) && (
                <div className="bg-white/15 rounded-lg p-2.5 mb-3 text-xs text-white flex items-start space-x-2">
                  <Share className="w-4 h-4 flex-shrink-0 mt-0.5" />
                  <span>{instructions}</span>
                </div>
              )}

              {/* Actions */}
              <div className="flex space-x-2">
                {canNativeInstall ? (
                  <button
                    onClick={handleInstall}
                    disabled={isInstalling}
                    className="flex-1 bg-white text-blue-600 px-3 py-2 rounded-lg text-sm font-medium hover:bg-gray-100 transition-colors disabled:opacity-50 flex items-center justify-center"
                  >
                    {isInstalling ? (
                      <span>Installing...</span>
                    ) : (
                      <>
                        <Download className="w-4 h-4 mr-1.5" />
                        Install App
                      </>
                    )}
                  </button>
                ) : (
                  <button
                    onClick={handleDismiss}
                    className="flex-1 bg-white text-blue-600 px-3 py-2 rounded-lg text-sm font-medium hover:bg-gray-100 transition-colors"
                  >
                    Got It
                  </button>
                )}
                <button
                  onClick={handleDismiss}
                  className="px-3 py-2 rounded-lg text-sm font-medium hover:bg-white/10 transition-colors"
                >
                  Not Now
                </button>
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </AnimatePresence>
  );
};

export default PWAInstallPrompt;
