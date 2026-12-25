import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAppSelector } from '../store';
import { useAsync } from '../hooks/useAsync';
import { OfficialQueue, officialsAPI } from '../services/officialsApi';
import PushInvite from '../components/notifications/PushInvite';
import IssueCard from '../components/issues/IssueCard';
import { ErrorNotice, Pagination, Spinner, StatTile } from '../components/ui/Feedback';
import { panelClass, primaryButton, secondaryButton } from '../components/ui/styles';
import { getApiErrorMessage } from '../utils/apiError';
import { formatDate, formatDateTime } from '../utils/formatters';

const PAGE_SIZE = 10;

const OfficialDashboard: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  if (user && !user.is_verified) {
    return (
      <div className="p-4 sm:p-6 max-w-2xl mx-auto">
        <p className={`${panelClass} text-gray-200`}>
          Your account is waiting for approval. An administrator checks every official before they
          can handle issues.
        </p>
      </div>
    );
  }
  return <WorkQueue />;
};

const WorkQueue: React.FC = () => {
  const [queue, setQueue] = useState<OfficialQueue>('assigned');
  const [page, setPage] = useState(1);
  const [actionError, setActionError] = useState('');
  const loadQueue = useCallback(() => officialsAPI.getQueue(queue, page), [queue, page]);
  const issues = useAsync(loadQueue, 'Could not load issues.');
  const stats = useAsync(officialsAPI.getStats, 'Could not load your numbers.');
  const activity = useAsync(officialsAPI.getActivity, 'Could not load recent activity.');

  const take = async (issueId: string) => {
    setActionError('');
    try {
      await officialsAPI.assignToMe(issueId);
      await Promise.all([issues.reload(), stats.reload(), activity.reload()]);
    } catch (cause) {
      setActionError(getApiErrorMessage(cause, 'Could not assign this issue.'));
    }
  };

  const numbers = stats.data;
  return (
    <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-white">Your work</h1>
        <p className="text-sm text-gray-400">
          {[numbers?.position, numbers?.department_name, numbers?.area_name]
            .filter(Boolean)
            .join(', ')}
        </p>
      </div>

      <PushInvite />
      <ErrorNotice message={stats.error} onRetry={stats.reload} />
      {numbers && (
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <StatTile label="To start" value={numbers.waiting} />
          <StatTile label="In progress" value={numbers.in_progress} />
          <StatTile label="Past target date" value={numbers.overdue} />
          <StatTile label="Waiting for a citizen's yes" value={numbers.awaiting_confirmation} />
          <StatTile
            label="Average days to fix"
            value={numbers.average_days_to_fix ?? 'None yet'}
          />
        </div>
      )}

      <section>
        <div className="flex flex-wrap gap-3 mb-4">
          {(['assigned', 'unassigned'] as const).map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={queue === name}
              onClick={() => {
                setQueue(name);
                setPage(1);
              }}
              className={queue === name ? primaryButton : secondaryButton}
            >
              {name === 'assigned' ? 'Assigned to me' : 'Nobody has these yet'} (
              {(name === 'assigned' ? numbers?.total : numbers?.unassigned) ?? '…'})
            </button>
          ))}
        </div>
        <ErrorNotice message={actionError || issues.error} onRetry={issues.reload} />
        {issues.isLoading && <Spinner label="Loading issues" />}
        {!issues.isLoading && issues.data?.count === 0 && (
          <p className={`${panelClass} text-gray-300`}>Nothing here.</p>
        )}
        {!issues.isLoading && issues.data && (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {issues.data.results.map((issue) => (
                <IssueCard
                  key={issue.id}
                  issue={issue}
                  footer={
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <span className="text-xs text-gray-400">
                        {issue.sla_due_at && `Target date ${formatDate(issue.sla_due_at)}`}
                      </span>
                      {queue === 'unassigned' ? (
                        <button
                          type="button"
                          onClick={() => take(issue.id)}
                          className={secondaryButton}
                        >
                          Take this on
                        </button>
                      ) : (
                        <Link to={`/dashboard/issues/${issue.id}`} className={secondaryButton}>
                          Open and update
                        </Link>
                      )}
                    </div>
                  }
                />
              ))}
            </div>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              count={issues.data.count}
              onChange={setPage}
            />
          </>
        )}
      </section>

      <section className={panelClass}>
        <h2 className="text-lg font-semibold text-white mb-3">Recent activity</h2>
        <ErrorNotice message={activity.error} onRetry={activity.reload} />
        {activity.data?.count === 0 && <p className="text-sm text-gray-400">Nothing yet.</p>}
        <ul className="divide-y divide-white/10">
          {activity.data?.results.slice(0, 8).map((item) => (
            <li key={item.id} className="py-3 text-sm">
              <Link to={`/dashboard/issues/${item.issue}`} className="text-white hover:underline">
                {item.issue_title}
              </Link>
              <p className="text-gray-400">
                {item.description} · {formatDateTime(item.created_at)}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
};

export default OfficialDashboard;
