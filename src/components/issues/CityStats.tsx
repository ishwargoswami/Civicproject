import React from 'react';
import { useAsync } from '../../hooks/useAsync';
import { issuesAPI } from '../../services/realApi';
import { ErrorNotice, Spinner, StatTile } from '../ui/Feedback';

/** Live totals. Nothing here is estimated: "confirmed" means a citizen checked. */
const CityStats: React.FC = () => {
  const { data, error, isLoading, reload } = useAsync(
    issuesAPI.getStats,
    'Could not load the numbers.',
  );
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
        hint={`${data.resolved_issues} marked fixed by officials`}
      />
      <StatTile
        label="Average time to fix"
        value={days === null ? 'None yet' : days < 1 ? 'Under a day' : `${days} days`}
        hint="From report to fix"
      />
    </div>
  );
};

export default CityStats;
