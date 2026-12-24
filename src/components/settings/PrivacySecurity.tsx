import React, { useState } from 'react';
import { useAsync } from '../../hooks/useAsync';
import { saveSession } from '../../services/apiClient';
import { moderationAPI } from '../../services/realApi';
import { settingsAPI } from '../../services/settingsApi';
import { getApiErrorMessage } from '../../utils/apiError';
import PasswordInput from '../auth/PasswordInput';
import { ErrorNotice } from '../ui/Feedback';
import { panelClass, primaryButton, secondaryButton } from '../ui/styles';

const ChangePassword: React.FC = () => {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [isSaving, setIsSaving] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setError('');
    setMessage('');
    try {
      const { data } = await settingsAPI.changePassword(current, next);
      saveSession(data.token, data.refresh);
      setMessage(data.message);
      setCurrent('');
      setNext('');
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not change your password.'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form onSubmit={submit} className={`${panelClass} space-y-4`}>
      <h3 className="text-lg font-semibold text-white">Change password</h3>
      <ErrorNotice message={error} />
      {message && <p role="status" className="text-sm text-emerald-300">{message}</p>}
      <PasswordInput
        id="current-password"
        label="Current password"
        value={current}
        onChange={setCurrent}
      />
      <PasswordInput id="new-password" label="New password" isNew value={next} onChange={setNext} />
      <button type="submit" disabled={isSaving} className={primaryButton}>
        {isSaving ? 'Saving...' : 'Change password'}
      </button>
    </form>
  );
};

const BlockedPeople: React.FC = () => {
  const { data, error, reload } = useAsync(moderationAPI.getBlocks, 'Could not load this list.');
  const [actionError, setActionError] = useState('');

  const unblock = async (userId: number) => {
    try {
      await moderationAPI.unblock(userId);
      await reload();
    } catch (cause) {
      setActionError(getApiErrorMessage(cause, 'Could not unblock this person.'));
    }
  };

  return (
    <section className={panelClass}>
      <h3 className="text-lg font-semibold text-white">Blocked people</h3>
      <p className="mt-1 mb-3 text-sm text-gray-400">You do not see their comments.</p>
      <ErrorNotice message={actionError || error} onRetry={reload} />
      {data?.count === 0 && <p className="text-sm text-gray-300">You have not blocked anyone.</p>}
      <ul className="divide-y divide-white/10">
        {data?.results.map((person) => (
          <li key={person.user_id} className="py-2 flex items-center justify-between gap-3">
            <span className="text-white">{person.name}</span>
            <button
              type="button"
              onClick={() => unblock(person.user_id)}
              className={secondaryButton}
            >
              Unblock
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
};

const PrivacySecurity: React.FC = () => (
  <div className="space-y-6">
    <ChangePassword />
    <BlockedPeople />
  </div>
);

export default PrivacySecurity;
