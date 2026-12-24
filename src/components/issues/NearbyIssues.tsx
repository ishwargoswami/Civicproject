import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { issuesAPI } from '../../services/realApi';
import type { Issue } from '../../types/issue';
import { formatSupporters } from '../../utils/formatters';

/** Shows open reports of the same kind close to the pin, before a duplicate is filed. */
const NearbyIssues: React.FC<{
  latitude: number | null;
  longitude: number | null;
  category: string;
}> = ({ latitude, longitude, category }) => {
  const [matches, setMatches] = useState<(Issue & { distance_m: number })[]>([]);

  useEffect(() => {
    setMatches([]);
    if (latitude === null || longitude === null) return;
    let isCurrent = true;
    const timer = setTimeout(() => {
      issuesAPI
        .getNearby({ lat: latitude, lng: longitude, category })
        .then(({ data }) => isCurrent && setMatches(data.results.slice(0, 3)))
        .catch(() => undefined); // only a hint: reporting still works without it
    }, 500);
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [latitude, longitude, category]);

  if (matches.length === 0) return null;
  return (
    <aside className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4">
      <h2 className="text-sm font-semibold text-amber-200">Already reported near this pin?</h2>
      <p className="mt-1 text-xs text-gray-300">
        If it is the same problem, supporting it gets more attention than a second report.
      </p>
      <ul className="mt-3 space-y-2">
        {matches.map((issue) => (
          <li key={issue.id}>
            <Link
              to={`/dashboard/issues/${issue.id}`}
              className="block rounded-lg bg-black/30 hover:bg-black/50 px-3 py-2.5 text-sm text-white"
            >
              {issue.title}
              <span className="block text-xs text-gray-400">
                {Math.round(issue.distance_m)} m away · {formatSupporters(issue.supporter_count)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </aside>
  );
};

export default NearbyIssues;
