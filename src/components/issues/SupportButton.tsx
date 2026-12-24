import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Users } from 'lucide-react';
import { useAppSelector } from '../../store';
import { issuesAPI } from '../../services/realApi';
import type { IssueDetail } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import { formatSupporters } from '../../utils/formatters';

const SupportButton: React.FC<{
  issue: IssueDetail;
  onChange: () => void;
}> = ({ issue, onChange }) => {
  const user = useAppSelector((state) => state.auth.user);
  const navigate = useNavigate();
  const location = useLocation();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  const toggle = async () => {
    if (!user) {
      navigate('/login', { state: { from: location } });
      return;
    }
    setIsSaving(true);
    setError('');
    try {
      await (issue.is_supported ? issuesAPI.unsupport(issue.id) : issuesAPI.support(issue.id));
      onChange();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not save your support.'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={toggle}
          disabled={isSaving}
          aria-pressed={issue.is_supported}
          className={`min-h-[44px] px-5 inline-flex items-center gap-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-60 ${
            issue.is_supported
              ? 'bg-blue-600 text-white hover:bg-blue-700'
              : 'bg-white/10 text-white hover:bg-white/20'
          }`}
        >
          <Users className="h-4 w-4" />
          {issue.is_supported ? 'You support this' : 'This affects me too'}
        </button>
        <span className="text-sm text-gray-300">{formatSupporters(issue.supporter_count)}</span>
      </div>
      <p className="mt-2 text-xs text-gray-400">
        {user
          ? 'Supporters get an update at every step and can check the fix.'
          : 'Sign in to support. It keeps the count honest: one person, one voice.'}
      </p>
      {error && <p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
    </div>
  );
};

export default SupportButton;
