import React from 'react';
import { usePush } from '../../hooks/usePush';
import type { PushStatus } from '../../utils/push';

const HINTS: Record<PushStatus, string> = {
  on: 'You get news here, also when the app is closed.',
  off: 'Get news here, also when the app is closed.',
  install:
    'On an iPhone, first add this app to your home screen: tap Share, then "Add to Home Screen". Open it from there and come back to this page.',
  blocked:
    "Notifications are blocked. Allow them for Theek Hua? in your phone's or browser's settings, then come back.",
  unsupported: 'This browser cannot show them. Try the installed app or another browser.',
};

/** Only about this phone: each phone has its own switch. */
const PhoneNotifications: React.FC = () => {
  const { status, isBusy, error, turnOn, turnOff } = usePush();
  if (!status) return null;
  return (
    <label className="flex items-start gap-3 py-4 cursor-pointer">
      <input
        type="checkbox"
        className="mt-1 h-5 w-5 shrink-0"
        checked={status === 'on'}
        disabled={isBusy || (status !== 'on' && status !== 'off')}
        onChange={status === 'on' ? turnOff : turnOn}
      />
      <span>
        <span className="block text-white">Notifications on this phone</span>
        <span className="block text-sm text-gray-400">{HINTS[status]}</span>
        {error && <span role="alert" className="block text-sm text-red-300">{error}</span>}
      </span>
    </label>
  );
};

export default PhoneNotifications;
