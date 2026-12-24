import React, { useCallback } from 'react';
import { Link } from 'react-router-dom';
import AreaBar from '../components/area/AreaBar';
import { ErrorNotice, Spinner } from '../components/ui/Feedback';
import { panelClass } from '../components/ui/styles';
import { useAsync } from '../hooks/useAsync';
import { useLocalArea } from '../hooks/useLocalArea';
import { issuesAPI } from '../services/realApi';
import type { AreaParams, TrackFigures } from '../types/issue';
import { STEP_LABELS } from '../utils/chain';

const Figures: React.FC<{ row: TrackFigures; needed: number }> = ({ row, needed }) => (
  <dl className="mt-3 grid grid-cols-2 sm:grid-cols-5 gap-3 text-sm">
    {[
      ['Has now', row.waiting],
      ['Late now', row.late_now],
      ['Turns done', row.done],
      ...(row.average_days === null
        ? []
        : [
            ['Average time', row.average_days < 1 ? 'Under a day' : `${row.average_days} days`],
            ['On time', `${row.on_time_percent}%`],
            ...(row.repairs_failed ? [['Repairs that failed', row.repairs_failed]] : []),
          ]),
    ].map(([label, value]) => (
      <div key={label}>
        <dt className="text-gray-400">{label}</dt>
        <dd className="text-lg font-semibold text-white">{value}</dd>
      </div>
    ))}
    {row.average_days === null && (
      <div className="col-span-2 text-gray-400">
        Averages appear after {needed} finished turns.
      </div>
    )}
  </dl>
);

const Records: React.FC<{ paramsKey: string }> = ({ paramsKey }) => {
  const load = useCallback(
    () => issuesAPI.getRecords(JSON.parse(paramsKey) as AreaParams),
    [paramsKey],
  );
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load the records.');
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Loading records" />;
  if (data.steps.length === 0) {
    return (
      <p className={`${panelClass} text-gray-300`}>
        No office or contractor here has handled an issue in the app yet. Until they do, there is
        nothing fair to show about them.
      </p>
    );
  }
  const needed = data.enough_turns;
  return (
    <div className="space-y-8">
      <section>
        <h2 className="text-xl font-semibold text-white mb-3">Where issues wait</h2>
        <div className="grid gap-4">
          {data.steps.map((row) => (
            <article key={row.step} className={panelClass}>
              <h3 className="font-semibold text-white">{row.label}</h3>
              <Figures row={row} needed={needed} />
            </article>
          ))}
        </div>
      </section>
      {data.organizations.length > 0 && (
        <section>
          <h2 className="text-xl font-semibold text-white mb-3">Contractors and city teams</h2>
          <div className="grid gap-4">
            {data.organizations.map((row) => (
              <article key={row.id} className={panelClass}>
                <h3 className="font-semibold text-white break-words">{row.name}</h3>
                <Figures row={row} needed={needed} />
                <Link
                  to={`/dashboard/issues?organization=${row.id}`}
                  className="mt-3 min-h-[44px] inline-flex items-center text-sm text-blue-400 underline"
                >
                  See the work queue
                </Link>
              </article>
            ))}
          </div>
        </section>
      )}
      {data.people.length > 0 && (
        <section>
          <h2 className="text-xl font-semibold text-white mb-3">Officials</h2>
          <div className="grid gap-4">
            {data.people.map((row) => (
              <article key={`${row.id}-${row.step}`} className={panelClass}>
                <h3 className="font-semibold text-white break-words">{row.name}</h3>
                <p className="text-sm text-gray-400">{row.position || STEP_LABELS[row.step]}</p>
                <Figures row={row} needed={needed} />
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

/** Time per turn, not a score: each person answers only for their own part. */
const TrackRecords: React.FC = () => {
  const { isReady, paramsKey, radius } = useLocalArea();
  return (
    <div className="p-4 sm:p-6 pb-24 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-white">Track record</h1>
        <p className="mt-1 text-sm text-gray-400">
          How long each office and contractor keeps an issue. Everyone is measured only on their
          own turn, and only on work done in this app.
        </p>
      </div>
      <AreaBar radius={radius} />
      {isReady ? <Records paramsKey={paramsKey} /> : <Spinner label="Finding your area" />}
    </div>
  );
};

export default TrackRecords;
