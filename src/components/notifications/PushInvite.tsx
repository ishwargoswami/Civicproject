import React, { useState } from 'react';
import { BellRing } from 'lucide-react';
import { usePush } from '../../hooks/usePush';
import { panelClass, primaryButton, secondaryButton } from '../ui/styles';

const NOT_NOW = 'phoneNotificationsNotNow';

/** Offers phone notifications once, where the person already looks for news. */
const PushInvite: React.FC = () => {
  const { status, isBusy, error, turnOn } = usePush();
  const [isHidden, setIsHidden] = useState(() => localStorage.getItem(NOT_NOW) !== null);
  if (isHidden || status !== 'off') return null;

  const hide = () => {
    localStorage.setItem(NOT_NOW, '1');
    setIsHidden(true);
  };
  return (
    <aside className={`${panelClass} mb-6 flex flex-col sm:flex-row sm:items-center gap-4`}>
      <BellRing className="h-6 w-6 text-blue-400 shrink-0" />
      <div className="flex-1 min-w-0">
        <h2 className="font-semibold text-white">Get news on this phone</h2>
        <p className="text-sm text-gray-300">Also when the app is closed.</p>
        {error && <p role="alert" className="mt-1 text-sm text-red-300">{error}</p>}
      </div>
      <div className="flex gap-3">
        <button type="button" onClick={turnOn} disabled={isBusy} className={primaryButton}>
          {isBusy ? 'Turning on...' : 'Turn on'}
        </button>
        <button type="button" onClick={hide} className={secondaryButton}>
          Not now
        </button>
      </div>
    </aside>
  );
};

export default PushInvite;
