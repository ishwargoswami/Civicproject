import React from 'react';
import type { StatusHistoryEntry, Verification } from '../../types/issue';
import { formatDateTime } from '../../utils/formatters';
import { STATUS_LABELS } from '../../utils/issueStatus';

const DOT: Record<string, string> = {
  resolved: 'bg-emerald-400',
  closed: 'bg-emerald-400',
  reopened: 'bg-orange-400',
  in_progress: 'bg-blue-400',
  assigned: 'bg-yellow-400',
};

type Entry = {
  key: string;
  at: string;
  title: string;
  by: string;
  note: string;
  dot: string;
  photo?: string | null;
};

/** One story, oldest first: status changes and what citizens found on the spot. */
function toEntries(history: StatusHistoryEntry[], checks: Verification[]): Entry[] {
  return [
    ...history.map((item) => ({
      key: `s${item.id}`,
      at: item.created_at,
      title: STATUS_LABELS[item.to_status],
      by: item.via_link
        ? 'through the private link, not a verified official'
        : item.actor_role === 'official'
          ? `${item.actor_name}, official`
          : item.actor_name,
      // A reopened issue repeats the note of the check that reopened it.
      note: checks.some((check) => check.note === item.note) ? '' : item.note,
      dot: DOT[item.to_status] ?? 'bg-red-400',
    })),
    ...checks.map((item) => ({
      key: `v${item.id}`,
      at: item.created_at,
      title: item.actually_fixed ? 'Citizen check: fixed' : 'Citizen check: not fixed',
      by: item.user_name,
      note: item.note,
      dot: item.actually_fixed ? 'bg-emerald-400' : 'bg-orange-400',
      photo: item.photo,
    })),
  ].sort((a, b) => a.at.localeCompare(b.at));
}

const IssueTimeline: React.FC<{
  history: StatusHistoryEntry[];
  verifications: Verification[];
}> = ({ history, verifications }) => (
  <ol className="relative border-l border-white/15 ml-2 space-y-6">
    {toEntries(history, verifications).map((entry) => (
      <li key={entry.key} className="pl-6 relative">
        <span
          className={`absolute -left-[7px] top-1.5 h-3.5 w-3.5 rounded-full ring-4 ring-black ${entry.dot}`}
          aria-hidden="true"
        />
        <p className="text-sm font-semibold text-white">{entry.title}</p>
        <p className="text-xs text-gray-400">
          {formatDateTime(entry.at)} · {entry.by}
        </p>
        {entry.note && <p className="mt-1 text-sm text-gray-300 break-words">{entry.note}</p>}
        {entry.photo && (
          <a href={entry.photo} target="_blank" rel="noreferrer">
            <img
              src={entry.photo}
              alt={`${entry.title}, photo by ${entry.by}`}
              loading="lazy"
              className="mt-2 w-48 h-32 object-cover rounded-lg border border-white/10"
            />
          </a>
        )}
      </li>
    ))}
  </ol>
);

export default IssueTimeline;
