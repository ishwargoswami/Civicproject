import { useEffect, useState } from 'react';
import { getApiErrorMessage } from '../utils/apiError';
import { getPushStatus, turnOffPush, turnOnPush, type PushStatus } from '../utils/push';

/** The state of notifications on this phone. Null until it is known. */
export function usePush() {
  const [status, setStatus] = useState<PushStatus | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let isCurrent = true;
    const refresh = () =>
      getPushStatus()
        .catch((): PushStatus => 'unsupported')
        .then((next) => isCurrent && setStatus(next));
    void refresh();
    // The person may have changed it in the phone's settings.
    document.addEventListener('visibilitychange', refresh);
    return () => {
      isCurrent = false;
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  const change = async (act: () => Promise<PushStatus>) => {
    setIsBusy(true);
    setError('');
    try {
      setStatus(await act());
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not change this now. Please try again.'));
    } finally {
      setIsBusy(false);
    }
  };

  return {
    status,
    isBusy,
    error,
    turnOn: () => change(turnOnPush),
    turnOff: () => change(turnOffPush),
  };
}
