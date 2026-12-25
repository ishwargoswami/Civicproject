import React, { useState } from 'react';
import { issuesAPI } from '../../services/realApi';
import type { IssueDetail } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import { inputClass, panelClass, primaryButton } from '../ui/styles';
import SwachhataTip from './SwachhataTip';

/** Links this report to the complaint filed in the city's own system. */
const OfficialReference: React.FC<{
  issue: IssueDetail;
  canEdit: boolean;
  onSaved: () => void;
}> = ({ issue, canEdit, onSaved }) => {
  const [value, setValue] = useState(issue.official_token);
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState('');

  if (!canEdit) {
    return issue.has_official_reference ? (
      <p className="text-sm text-gray-300">
        This problem is also registered as an official complaint with the city.
      </p>
    ) : null;
  }

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setMessage('');
    try {
      await issuesAPI.setOfficialReference(issue.id, value.trim());
      setMessage('Saved.');
      onSaved();
    } catch (cause) {
      setMessage(getApiErrorMessage(cause, 'Could not save the number.'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold text-white">Official complaint number</h2>
      <p className="mt-1 mb-3 text-sm text-gray-400">
        Did you also complain to the city? Save the number they gave you, so follow-ups can quote
        it. Only you and officials can see it.
      </p>
      {issue.category === 'garbage' && !issue.official_token && (
        <div className="mb-3">
          <SwachhataTip />
        </div>
      )}
      <form onSubmit={save} className="flex flex-col sm:flex-row gap-3">
        <input
          aria-label="Official complaint number"
          value={value}
          maxLength={120}
          onChange={(event) => setValue(event.target.value)}
          placeholder="For example GMC/2026/12345"
          className={inputClass}
        />
        <button
          type="submit"
          disabled={isSaving || value.trim() === issue.official_token}
          className={primaryButton}
        >
          {isSaving ? 'Saving...' : 'Save'}
        </button>
      </form>
      {message && <p role="status" className="mt-2 text-sm text-gray-300">{message}</p>}
    </section>
  );
};

export default OfficialReference;
