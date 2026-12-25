import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { issuesAPI } from '../services/realApi';
import WaitingReports from '../components/outbox/WaitingReports';
import { inputClass, panelClass, primaryButton } from '../components/ui/styles';
import { getApiErrorMessage } from '../utils/apiError';
import { listGuestReports } from '../utils/guestReports';

const TrackReport: React.FC = () => {
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [reports] = useState(listGuestReports);

  const find = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsLoading(true);
    setError('');
    try {
      const { data } = await issuesAPI.trackIssue(code.trim());
      navigate(`/dashboard/issues/${data.id}`);
    } catch (cause) {
      const isUnknown = (cause as { response?: { status?: number } }).response?.status === 404;
      setError(
        isUnknown
          ? 'No report has this code. Check it and try again.'
          : getApiErrorMessage(cause, 'Could not look up this code.'),
      );
      setIsLoading(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 max-w-xl mx-auto space-y-6">
      <div className={panelClass}>
        <h1 className="text-2xl font-bold text-white">Track a report</h1>
        <p className="mt-1 mb-4 text-sm text-gray-400">
          Enter the code you got when the problem was reported.
        </p>
        <form onSubmit={find} className="flex flex-col sm:flex-row gap-3">
          <input
            aria-label="Tracking code"
            required
            autoComplete="off"
            pattern="\s*[A-Za-z0-9\-]+\s*"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder="CP-XXXXXXXX"
            className={`${inputClass} font-mono uppercase`}
          />
          <button type="submit" disabled={isLoading} className={primaryButton}>
            {isLoading ? 'Looking...' : 'Track'}
          </button>
        </form>
        {error && <p role="alert" className="mt-3 text-sm text-red-300">{error}</p>}
      </div>

      <WaitingReports />

      {reports.length > 0 && (
        <div className={panelClass}>
          <h2 className="text-lg font-semibold text-white mb-3">Reported from this device</h2>
          <ul className="space-y-2">
            {reports.map((report) => (
              <li key={report.id}>
                <Link
                  to={`/dashboard/issues/${report.id}`}
                  className="block rounded-lg bg-white/5 hover:bg-white/10 px-4 py-3 text-white break-words"
                >
                  {report.title}
                  <span className="block text-xs font-mono text-gray-400">{report.code}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export default TrackReport;
