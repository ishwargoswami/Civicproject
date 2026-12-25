import React, { useCallback } from 'react';
import { useAsync } from '../../hooks/useAsync';
import { useLocalArea } from '../../hooks/useLocalArea';
import { issuesAPI } from '../../services/realApi';
import type { AreaParams } from '../../types/issue';
import { ErrorNotice, Spinner, StatTile } from '../ui/Feedback';

const Numbers: React.FC<{ paramsKey: string }> = ({ paramsKey }) => {
  const load = useCallback(
    () => issuesAPI.getStats(JSON.parse(paramsKey) as AreaParams),
    [paramsKey],
  );
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load the numbers.');
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Loading numbers" />;
  const days = data.average_days_to_fix;
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-left">
      <StatTile label="Reported" value={data.total_issues} hint="Since the start" />
      <StatTile label="Not fixed yet" value={data.open_issues} />
      <StatTile
        label="Fixes confirmed by citizens"
        value={data.confirmed_fixes}
        hint={`${data.resolved_issues} marked fixed`}
      />
      <StatTile
        label="Average time to fix"
        value={days === null ? 'None yet' : days < 1 ? 'Under a day' : `${days} days`}
        hint="From report to fix"
      />
    </div>
  );
};

const LocalNumbers: React.FC = () => {
  const { area, isNear, isReady, radius, paramsKey } = useLocalArea();
  if (!isReady) return <Spinner label="Loading numbers" />;
  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-400">
        {isNear ? `Near ${area?.name}, within ${radius} km` : 'All of India'}
      </p>
      <Numbers paramsKey={paramsKey} />
    </div>
  );
};

/** Live totals for the person's area. Nothing here is estimated. */
const CityStats: React.FC<{ everywhere?: boolean }> = ({ everywhere = false }) =>
  everywhere ? <Numbers paramsKey="{}" /> : <LocalNumbers />;

export default CityStats;
