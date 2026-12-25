import React, { useState } from 'react';
import { issuesAPI } from '../../services/realApi';
import type { IssueDetail, IssueStatus } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import type { SpotPhoto } from '../../utils/spotPhoto';
import { ErrorNotice } from '../ui/Feedback';
import PhotoInput from '../ui/PhotoInput';
import { inputClass, panelClass, primaryButton, selectClass } from '../ui/styles';

/** Status changes for officials. Closing needs a citizen's yes, or an admin. */
const OfficialActions: React.FC<{
  issue: IssueDetail;
  isAdmin: boolean;
  onDone: () => void;
}> = ({ issue, isAdmin, onDone }) => {
  const options: { value: IssueStatus; label: string }[] = [
    { value: 'in_progress', label: 'Work has started' },
    { value: 'resolved', label: 'Fixed: ask the reporter to confirm' },
    ...(isAdmin ? [{ value: 'closed' as const, label: 'Close without confirmation' }] : []),
  ];
  const available = options.filter((option) => option.value !== issue.status);
  const [status, setStatus] = useState<string>(available[0].value);
  const [note, setNote] = useState('');
  const [photo, setPhoto] = useState<SpotPhoto | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setError('');
    try {
      await issuesAPI.updateStatus(issue.id, {
        status,
        note: note.trim(),
        after_photo: status === 'resolved' ? photo : null,
      });
      onDone();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not update the status.'));
      setIsSaving(false);
    }
  };

  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold text-white mb-1">Update this issue</h2>
      <p className="text-sm text-gray-400 mb-4">
        The reporter and every supporter are told about each change.
      </p>
      <form onSubmit={submit} className="space-y-4">
        <select
          aria-label="New status"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className={selectClass}
        >
          {available.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <textarea
          aria-label="Note for citizens (optional)"
          rows={2}
          maxLength={500}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          placeholder="Note for citizens (optional)"
          className={inputClass}
        />
        {status === 'resolved' && (
          <PhotoInput label="Photo of the fix" photo={photo} onChange={setPhoto} />
        )}
        <ErrorNotice message={error} />
        <button type="submit" disabled={isSaving} className={primaryButton}>
          {isSaving ? 'Saving...' : 'Update'}
        </button>
      </form>
    </section>
  );
};

export default OfficialActions;
