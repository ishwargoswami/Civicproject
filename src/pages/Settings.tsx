import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bell, Shield, User } from 'lucide-react';
import NotificationSettings from '../components/settings/NotificationSettings';
import PrivacySecurity from '../components/settings/PrivacySecurity';
import ProfileSettings from '../components/settings/ProfileSettings';
import { ErrorNotice, Spinner } from '../components/ui/Feedback';
import { useAsync } from '../hooks/useAsync';
import { settingsAPI } from '../services/settingsApi';

const TABS = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'security', label: 'Privacy and security', icon: Shield },
];

const Settings: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const active = TABS.find((tab) => tab.id === params.get('tab')) ?? TABS[0];
  const { data, setData, error, reload } = useAsync(
    settingsAPI.getProfile,
    'Could not load your profile.',
  );

  return (
    <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto">
      <h1 className="text-2xl sm:text-3xl font-bold text-white mb-6">Settings</h1>
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <nav aria-label="Settings" className="space-y-1">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              aria-current={active.id === id ? 'page' : undefined}
              onClick={() => setParams({ tab: id }, { replace: true })}
              className={`w-full min-h-[44px] flex items-center gap-3 px-4 rounded-lg text-sm font-medium text-left ${
                active.id === id
                  ? 'bg-white/10 text-white'
                  : 'text-gray-400 hover:bg-white/5 hover:text-white'
              }`}
            >
              <Icon className="h-5 w-5 shrink-0" /> {label}
            </button>
          ))}
        </nav>
        <div className="lg:col-span-3 min-w-0">
          {active.id === 'notifications' && <NotificationSettings />}
          {active.id === 'security' && <PrivacySecurity />}
          {active.id === 'profile' &&
            (data ? (
              <ProfileSettings profile={data} onUpdate={setData} />
            ) : error ? (
              <ErrorNotice message={error} onRetry={reload} />
            ) : (
              <Spinner label="Loading profile" />
            ))}
        </div>
      </div>
    </div>
  );
};

export default Settings;
