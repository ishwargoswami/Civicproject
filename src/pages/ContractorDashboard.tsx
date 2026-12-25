import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import IssueCard from '../components/issues/IssueCard';
import PushInvite from '../components/notifications/PushInvite';
import { ErrorNotice, Pagination, Spinner } from '../components/ui/Feedback';
import { panelClass, secondaryButton } from '../components/ui/styles';
import { useAsync } from '../hooks/useAsync';
import { officialsAPI } from '../services/officialsApi';
import { useAppSelector } from '../store';

const PAGE_SIZE = 10;

const JobQueue: React.FC = () => {
  const [page, setPage] = useState(1);
  const load = useCallback(() => officialsAPI.getJobs(page), [page]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load your jobs.');
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Loading jobs" />;
  if (data.count === 0) {
    return <p className={`${panelClass} text-gray-300`}>No jobs are waiting for you.</p>;
  }
  return (
    <>
      <ol className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {data.results.map((issue) => (
          <li key={issue.id} className="min-w-0">
            <IssueCard
              issue={issue}
              footer={
                <Link to={`/dashboard/issues/${issue.id}`} className={secondaryButton}>
                  Open and update
                </Link>
              }
            />
          </li>
        ))}
      </ol>
      <Pagination page={page} pageSize={PAGE_SIZE} count={data.count} onChange={setPage} />
    </>
  );
};

const ContractorDashboard: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  const isReady = Boolean(user?.is_verified && user.organization_name);
  return (
    <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-white">
          {user?.organization_name || 'Your jobs'}
        </h1>
        <p className="text-sm text-gray-400">
          Danger comes first, then the longest wait, then the most supporters. Citizens see the
          same order.
        </p>
      </div>
      {isReady ? (
        <>
          <PushInvite />
          <JobQueue />
        </>
      ) : (
        <p className={`${panelClass} text-gray-200`}>
          Your account is waiting for approval. An administrator links it to your organisation.
        </p>
      )}
    </div>
  );
};

export default ContractorDashboard;
