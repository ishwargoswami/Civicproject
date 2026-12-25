import React, { useEffect, useState } from 'react';
import { Wifi, WifiOff } from 'lucide-react';

const SHOW_MS = { offline: 8000, online: 3000 };

/** Says so when the internet goes or comes back, then gets out of the way of the menu. */
const OfflineBanner: React.FC = () => {
  const [notice, setNotice] = useState<'offline' | 'online' | null>(
    navigator.onLine ? null : 'offline',
  );

  useEffect(() => {
    const goneOffline = () => setNotice('offline');
    const backOnline = () => setNotice('online');
    window.addEventListener('offline', goneOffline);
    window.addEventListener('online', backOnline);
    return () => {
      window.removeEventListener('offline', goneOffline);
      window.removeEventListener('online', backOnline);
    };
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), SHOW_MS[notice]);
    return () => clearTimeout(timer);
  }, [notice]);

  if (!notice) return null;
  const Icon = notice === 'offline' ? WifiOff : Wifi;
  return (
    <div
      role="status"
      className={`fixed top-0 inset-x-0 z-50 safe-pt pointer-events-none text-white shadow-lg ${
        notice === 'offline' ? 'bg-orange-700' : 'bg-green-700'
      }`}
    >
      <p className="px-4 py-3 flex items-center justify-center gap-2 text-sm font-medium">
        <Icon className="h-5 w-5 shrink-0" />
        {notice === 'offline'
          ? 'No internet. A new report is saved on your phone and sent later.'
          : 'You are back online.'}
      </p>
    </div>
  );
};

export default OfflineBanner;
