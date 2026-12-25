import React, { useState } from 'react';
import { useAsync } from '../../hooks/useAsync';
import { NotificationSettings as Preferences, notificationsAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';
import { ErrorNotice, Spinner } from '../ui/Feedback';
import { panelClass } from '../ui/styles';
import PhoneNotifications from './PhoneNotifications';

const OPTIONS: { key: keyof Preferences; label: string; hint: string }[] = [
  {
    key: 'emailNotifications',
    label: 'Email me',
    hint: 'Turns every email off or on, except sign-in and password codes.',
  },
  {
    key: 'issueUpdates',
    label: 'Updates on issues I report or support',
    hint: 'Each status change, new comments on your reports, and requests to check a fix.',
  },
];

const NotificationSettings: React.FC = () => {
  const { data, setData, error, isLoading, reload } = useAsync(
    notificationsAPI.getSettings,
    'Could not load your notification settings.',
  );
  const [saveError, setSaveError] = useState('');

  const toggle = async (key: keyof Preferences) => {
    if (!data) return;
    setSaveError('');
    try {
      setData((await notificationsAPI.updateSettings({ [key]: !data[key] })).data);
    } catch (cause) {
      setSaveError(getApiErrorMessage(cause, 'Could not save this setting.'));
    }
  };

  if (isLoading && !data) return <Spinner label="Loading settings" />;
  if (!data) return <ErrorNotice message={error} onRetry={reload} />;
  return (
    <div className={panelClass}>
      <ErrorNotice message={saveError} />
      <ul className="divide-y divide-white/10">
        <li>
          <PhoneNotifications />
        </li>
        {OPTIONS.map(({ key, label, hint }) => (
          <li key={key}>
            <label className="flex items-start gap-3 py-4 cursor-pointer">
              <input
                type="checkbox"
                className="mt-1 h-5 w-5 shrink-0"
                checked={data[key]}
                disabled={key === 'issueUpdates' && !data.emailNotifications}
                onChange={() => toggle(key)}
              />
              <span>
                <span className="block text-white">{label}</span>
                <span className="block text-sm text-gray-400">{hint}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-sm text-gray-400">
        Notifications inside the app always stay on, so nothing gets lost.
      </p>
    </div>
  );
};

export default NotificationSettings;
