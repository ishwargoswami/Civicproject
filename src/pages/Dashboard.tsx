import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { useAppSelector } from '../store';
import { useAsync } from '../hooks/useAsync';
import { issuesAPI } from '../services/realApi';
import AIInsightsPanel from '../components/issues/AIInsightsPanel';
import CityStats from '../components/issues/CityStats';
import IssueCard from '../components/issues/IssueCard';
import { ErrorNotice, Pagination, Spinner } from '../components/ui/Feedback';
import { panelClass, primaryButton } from '../components/ui/styles';

const PAGE_SIZE = 6;

const loadToConfirm = () => issuesAPI.getIssues({ mine: true, status: 'resolved', page_size: 5 });

const Dashboard: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  const [page, setPage] = useState(1);
  const load = useCallback(
    () => issuesAPI.getIssues({ mine: true, page, page_size: PAGE_SIZE }),
    [page],
  );
  const mine = useAsync(load, 'Could not load your reports.');
  const toConfirm = useAsync(loadToConfirm);

  return (
    <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="text-2xl sm:text-3xl font-bold text-white break-words">
          Hello, {user?.first_name || 'neighbour'}
        </h1>
        <Link to="/dashboard/issues/new" className={primaryButton}>
          <Plus className="h-4 w-4" /> Report an issue
        </Link>
      </div>

      {toConfirm.data && toConfirm.data.count > 0 && (
        <section className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 sm:p-6">
          <h2 className="text-lg font-semibold text-white">Theek hua? Is it really fixed?</h2>
          <p className="mb-3 text-sm text-gray-300">These wait for your answer.</p>
          <ul className="space-y-2">
            {toConfirm.data.results.map((issue) => (
              <li key={issue.id}>
                <Link
                  to={`/dashboard/issues/${issue.id}`}
                  className="block rounded-lg bg-black/30 hover:bg-black/50 px-4 py-3 text-white break-words"
                >
                  {issue.title}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="text-xl font-semibold text-white mb-4">Your reports</h2>
        <ErrorNotice message={mine.error} onRetry={mine.reload} />
        {mine.isLoading && !mine.data && <Spinner label="Loading your reports" />}
        {mine.data?.count === 0 && (
          <p className={`${panelClass} text-gray-300`}>
            You have not reported anything yet. A photo and a pin are enough.
          </p>
        )}
        {mine.data && mine.data.count > 0 && (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {mine.data.results.map((issue) => (
                <IssueCard key={issue.id} issue={issue} />
              ))}
            </div>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              count={mine.data.count}
              onChange={setPage}
            />
          </>
        )}
      </section>

      <section>
        <h2 className="text-xl font-semibold text-white mb-4">Your area</h2>
        <CityStats />
      </section>
      <AIInsightsPanel />
    </div>
  );
};

export default Dashboard;
