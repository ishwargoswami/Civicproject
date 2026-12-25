import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAsync } from '../hooks/useAsync';
import { moderationAPI } from '../services/realApi';
import JoinRequests from '../components/admin/JoinRequests';
import AIInsightsPanel from '../components/issues/AIInsightsPanel';
import CityStats from '../components/issues/CityStats';
import { ErrorNotice, Pagination, Spinner } from '../components/ui/Feedback';
import { panelClass, secondaryButton } from '../components/ui/styles';
import { getApiErrorMessage } from '../utils/apiError';
import { formatDateTime } from '../utils/formatters';

type Decision = 'hide' | 'dismiss' | 'suspend_author';

const ModerationQueue: React.FC = () => {
  const [page, setPage] = useState(1);
  const [actionError, setActionError] = useState('');
  const load = useCallback(() => moderationAPI.getQueue(page), [page]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load reported content.');

  const decide = async (id: number, action: Decision) => {
    if (
      action === 'suspend_author' &&
      !window.confirm('Hide this and stop its author from signing in?')
    ) {
      return;
    }
    setActionError('');
    try {
      await moderationAPI.decide(id, action);
      // The last item of a later page is gone, so that page no longer exists.
      if (data?.results.length === 1 && page > 1) setPage(page - 1);
      else await reload();
    } catch (cause) {
      setActionError(getApiErrorMessage(cause, 'Could not save this decision.'));
    }
  };

  return (
    <section className={panelClass}>
      <h2 className="text-xl font-semibold text-white">Reported content</h2>
      <p className="mt-1 mb-4 text-sm text-gray-400">
        Hiding removes it from the public pages. Nothing is deleted.
      </p>
      <ErrorNotice message={actionError || error} onRetry={reload} />
      {isLoading && !data && <Spinner label="Loading reported content" />}
      {data?.count === 0 && <p className="text-sm text-gray-300">Nothing to review.</p>}
      <ul className="divide-y divide-white/10">
        {data?.results.map((report) => (
          <li key={report.id} className="py-4 space-y-2">
            <p className="text-xs text-gray-400">
              {report.target_type === 'issue' ? 'Issue' : 'Comment'} by {report.author_name} ·
              reported {formatDateTime(report.created_at)}
            </p>
            <Link
              to={`/dashboard/issues/${report.issue_id}`}
              className="block text-white hover:underline break-words"
            >
              {report.preview}
            </Link>
            <p className="text-sm text-orange-300 break-words">
              {report.reason_label}
              {report.note && `: ${report.note}`}
            </p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => decide(report.id, 'hide')}
                className={secondaryButton}
              >
                Hide
              </button>
              <button
                type="button"
                onClick={() => decide(report.id, 'dismiss')}
                className={secondaryButton}
              >
                Keep
              </button>
              {report.can_suspend && (
                <button
                  type="button"
                  onClick={() => decide(report.id, 'suspend_author')}
                  className={`${secondaryButton} !text-red-300`}
                >
                  Hide and suspend author
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {data && (
        <Pagination page={page} pageSize={20} count={data.count} onChange={setPage} />
      )}
    </section>
  );
};

const AdminDashboard: React.FC = () => (
  <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto space-y-8">
    <h1 className="text-2xl sm:text-3xl font-bold text-white">Administration</h1>
    <CityStats everywhere />
    <JoinRequests />
    <ModerationQueue />
    <AIInsightsPanel />
  </div>
);

export default AdminDashboard;
