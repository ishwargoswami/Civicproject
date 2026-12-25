import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useOutbox } from '../../hooks/useOutbox';
import { removeWaiting, sendWaiting } from '../../utils/outbox';
import { panelClass, primaryButton, secondaryButton } from '../ui/styles';

/** Reports that are still on this phone. */
const WaitingReports: React.FC = () => {
  const { mine } = useOutbox();
  const [isSending, setIsSending] = useState(false);
  const [hasTried, setHasTried] = useState(false);
  if (mine.length === 0) return null;

  const sendNow = async () => {
    setIsSending(true);
    await sendWaiting().finally(() => {
      setIsSending(false);
      setHasTried(true);
    });
  };
  const remove = (id: string) => {
    if (window.confirm('Delete this saved report? It was never sent.')) void removeWaiting(id);
  };

  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold text-white">Saved on this phone, not sent yet</h2>
      <p className="mt-1 mb-4 text-sm text-gray-400">
        They are sent while this app is open and has internet. Nobody else can see them yet.
      </p>
      <ul className="space-y-3">
        {mine.map(({ id, report, savedAt, problem }) => (
          <li key={id} className="rounded-lg bg-white/5 px-4 py-3">
            <p className="text-white break-words">{report.title}</p>
            <p className="text-xs text-gray-400">
              Saved {new Date(savedAt).toLocaleString()} · {report.images.length}{' '}
              {report.images.length === 1 ? 'photo' : 'photos'}
            </p>
            {problem && <p className="mt-2 text-sm text-red-300">Not accepted: {problem}</p>}
            <div className="mt-3 flex flex-wrap gap-3">
              {problem && (
                <Link to={`/dashboard/issues/new?draft=${id}`} className={primaryButton}>
                  Open and correct
                </Link>
              )}
              <button type="button" onClick={() => remove(id)} className={secondaryButton}>
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
      {mine.some((item) => !item.problem) && (
        <button
          type="button"
          onClick={sendNow}
          disabled={isSending}
          className={`${primaryButton} mt-4`}
        >
          {isSending ? 'Sending...' : 'Send now'}
        </button>
      )}
      {hasTried && !isSending && mine.some((item) => !item.problem) && (
        <p role="alert" className="mt-3 text-sm text-amber-200">
          Could not send it yet. Check your internet. The app keeps trying.
        </p>
      )}
    </section>
  );
};

export default WaitingReports;
