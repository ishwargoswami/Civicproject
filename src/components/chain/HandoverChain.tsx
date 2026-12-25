import React from 'react';
import { Link } from 'react-router-dom';
import type { Handover, IssueDetail } from '../../types/issue';
import { daysBetween, describeHolder, formatDays, isLate } from '../../utils/chain';
import { formatDate } from '../../utils/formatters';
import { isOpen } from '../../utils/issueStatus';
import { panelClass } from '../ui/styles';
import ChainActions from './ChainActions';

const OUTCOMES: Record<string, string> = {
  forwarded: 'passed it on',
  finished: 'finished',
  sent_back: 'sent it back',
};

const Turn: React.FC<{ step: Handover }> = ({ step }) => {
  const isNow = step.ended_at === null;
  const late = isLate(step);
  const role = step.position || (step.holder === step.step_label ? '' : step.step_label);
  return (
    <li className="pl-6 relative">
      <span
        aria-hidden="true"
        className={`absolute -left-[7px] top-1.5 w-3 h-3 rounded-full ${
          late ? 'bg-red-400' : isNow ? 'bg-blue-400' : 'bg-gray-500'
        }`}
      />
      <p className="font-semibold text-white break-words">{describeHolder(step)}</p>
      <p className="text-xs text-gray-400">
        {[
          role,
          `since ${formatDate(step.started_at)}`,
          step.source === 'app' && step.outcome && OUTCOMES[step.outcome],
        ]
          .filter(Boolean)
          .join(' · ')}
      </p>
      {step.target_at && (
        <p className={`text-sm ${late ? 'text-red-300' : 'text-gray-300'}`}>
          {isNow
            ? `${late ? 'Late. Target was' : 'Target'} ${formatDate(step.target_at)}`
            : late
              ? 'Took longer than the target'
              : 'Within the target'}
        </p>
      )}
      {isNow && step.delay_reason && (
        <p className="text-sm text-amber-200 break-words">
          Reason given: {step.delay_reason}
          {step.expected_on && ` New date: ${formatDate(step.expected_on)}.`}
        </p>
      )}
      {step.reminder_count > 0 && (
        <p className="text-sm text-gray-300">
          Reminded {step.reminder_count === 1 ? 'once' : `${step.reminder_count} times`}
        </p>
      )}
      {step.repair_failed && (
        <p className="text-sm text-orange-300">A citizen checked: the repair did not hold.</p>
      )}
      {step.note && <p className="mt-1 text-sm text-gray-300 break-words">{step.note}</p>}
    </li>
  );
};

/** Like a parcel: who has it now, for how long, and who had it before. */
const HandoverChain: React.FC<{ issue: IssueDetail; onDone: () => void }> = ({
  issue,
  onDone,
}) => {
  const open = isOpen(issue.status);
  const now = issue.with_now;
  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold text-white">Who has it now</h2>
      <p className="mt-1 text-sm text-gray-300">
        {open
          ? `Waiting ${formatDays(daysBetween(issue.created_at))} since it was reported.`
          : issue.status === 'resolved'
            ? 'Marked fixed. A citizen now checks the repair.'
            : 'A citizen confirmed the fix.'}
        {open &&
          issue.supporter_count > 0 &&
          ` ${issue.supporter_count} ${issue.supporter_count === 1 ? 'person supports' : 'people support'} it.`}
      </p>
      {open && !now && (
        <p className="mt-2 text-sm text-gray-400">
          No office has taken this in the app yet, so nobody is marked late.
        </p>
      )}
      {issue.queue && now?.organization && (
        <p className="mt-2 text-sm text-gray-300">
          Number {issue.queue.position} of {issue.queue.total} waiting jobs.{' '}
          <Link
            to={`/dashboard/issues?organization=${now.organization}`}
            className="text-blue-400 underline"
          >
            See the queue
          </Link>
        </p>
      )}
      {issue.handovers.length > 0 && (
        <ol className="mt-5 ml-2 relative border-l border-white/15 space-y-5">
          {issue.handovers.map((step) => (
            <Turn key={step.id} step={step} />
          ))}
        </ol>
      )}
      <ChainActions issue={issue} onDone={onDone} />
    </section>
  );
};

export default HandoverChain;
