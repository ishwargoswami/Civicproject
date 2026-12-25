import React, { useCallback, useState } from 'react';
import { useAsync } from '../../hooks/useAsync';
import { type JoinRequestToReview, officialsAPI } from '../../services/officialsApi';
import { getApiErrorMessage } from '../../utils/apiError';
import { formatDate } from '../../utils/formatters';
import { ErrorNotice, Pagination, Spinner } from '../ui/Feedback';
import { inputClass, panelClass, primaryButton, secondaryButton } from '../ui/styles';

const RequestCard: React.FC<{ request: JoinRequestToReview; onDecided: () => Promise<void> }> = ({
  request,
  onDecided,
}) => {
  const [isRejecting, setIsRejecting] = useState(false);
  const [note, setNote] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  const decide = async (action: 'approve' | 'reject') => {
    setIsSaving(true);
    setError('');
    try {
      await officialsAPI.decideJoinRequest(request.id, action, note.trim());
      await onDecided();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not save this decision.'));
      setIsSaving(false);
    }
  };

  const facts = [
    ['Email', request.email],
    ['Phone', request.phone],
    ['Area', `${request.area_name}, within ${request.area_radius_km} km`],
    ['Proof', request.proof],
  ];
  return (
    <li className="py-4 space-y-3">
      <div>
        <p className="font-semibold text-white break-words">
          {request.name}, {request.position || request.kind_label}
        </p>
        <p className="text-sm text-gray-300 break-words">
          {request.kind_label} · {request.organization_name} · asked {formatDate(request.created_at)}
        </p>
      </div>
      <dl className="text-sm space-y-1">
        {facts.map(
          ([label, value]) =>
            value && (
              <div key={label} className="flex gap-2">
                <dt className="w-14 shrink-0 text-gray-400">{label}</dt>
                <dd className="min-w-0 text-gray-200 break-words">{value}</dd>
              </div>
            ),
        )}
      </dl>
      {request.joins_existing && !['representative', 'officer'].includes(request.kind) && (
        <p className="text-sm text-amber-200">
          {request.organization_name} is already here. Approving adds this person to it, and they
          will see all of its jobs.
        </p>
      )}
      <ErrorNotice message={error} />
      {isRejecting ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void decide('reject');
          }}
          className="space-y-3"
        >
          <input
            required
            maxLength={500}
            aria-label="Reason, sent to this person"
            placeholder="Reason, sent to this person"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className={inputClass}
          />
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={isSaving} className={primaryButton}>
              Reject
            </button>
            <button type="button" onClick={() => setIsRejecting(false)} className={secondaryButton}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={isSaving}
            onClick={() => decide('approve')}
            className={primaryButton}
          >
            Approve
          </button>
          <button
            type="button"
            disabled={isSaving}
            onClick={() => setIsRejecting(true)}
            className={secondaryButton}
          >
            Reject
          </button>
        </div>
      )}
    </li>
  );
};

/** Officials and contractors who wait for access. */
const JoinRequests: React.FC = () => {
  const [page, setPage] = useState(1);
  const load = useCallback(() => officialsAPI.getJoinRequests(page), [page]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load the requests.');

  const afterDecision = async () => {
    // The last item of a later page is gone, so that page no longer exists.
    if (data?.results.length === 1 && page > 1) setPage(page - 1);
    else await reload();
  };

  return (
    <section className={panelClass}>
      <h2 className="text-xl font-semibold text-white">Requests to join</h2>
      <p className="mt-1 mb-2 text-sm text-gray-400">
        Check the proof yourself before you approve, for example by calling the office. An approved
        person appears publicly as an official or contractor.
      </p>
      <ErrorNotice message={error} onRetry={reload} />
      {isLoading && !data && <Spinner label="Loading requests" />}
      {data?.count === 0 && <p className="text-sm text-gray-300">Nobody is waiting.</p>}
      <ul className="divide-y divide-white/10">
        {data?.results.map((request) => (
          <RequestCard key={request.id} request={request} onDecided={afterDecision} />
        ))}
      </ul>
      {data && <Pagination page={page} pageSize={20} count={data.count} onChange={setPage} />}
    </section>
  );
};

export default JoinRequests;
