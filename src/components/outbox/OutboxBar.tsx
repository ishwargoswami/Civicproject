import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Clock, X } from 'lucide-react';
import { useOutbox } from '../../hooks/useOutbox';
import { useAppSelector } from '../../store';
import { dismissSent, loadWaiting, sendWaiting } from '../../utils/outbox';

const TRY_AGAIN_MS = 60_000;

const rowClass = 'flex items-start gap-2 px-4 sm:px-6 py-3 text-sm border-b';

/** Sends reports that were written without internet, and says what happened to them. */
const OutboxBar: React.FC = () => {
  const { mine, sent, needsSignIn } = useOutbox();
  const userId = useAppSelector((state) => state.auth.user?.id);
  const refused = mine.filter((item) => item.problem).length;
  const waiting = mine.length - refused;

  useEffect(() => {
    void loadWaiting().then(sendWaiting);
  }, [userId]);

  useEffect(() => {
    if (waiting === 0) return;
    const trySending = () => {
      if (document.visibilityState === 'visible') void sendWaiting();
    };
    trySending();
    const timer = setInterval(trySending, TRY_AGAIN_MS);
    window.addEventListener('online', trySending);
    document.addEventListener('visibilitychange', trySending);
    return () => {
      clearInterval(timer);
      window.removeEventListener('online', trySending);
      document.removeEventListener('visibilitychange', trySending);
    };
  }, [waiting]);

  return (
    <div role="status">
      {waiting + refused > 0 && (
        <p className={`${rowClass} border-amber-500/30 bg-amber-500/10 text-amber-100`}>
          <Clock className="h-5 w-5 shrink-0" />
          <span>
            {refused > 0
              ? 'A saved report could not be sent.'
              : `${waiting === 1 ? '1 report is' : `${waiting} reports are`} saved on this phone and not sent yet.`}{' '}
            <Link to="/dashboard/track" className="underline whitespace-nowrap">
              See more
            </Link>
          </span>
        </p>
      )}
      {needsSignIn && (
        <p className={`${rowClass} border-amber-500/30 bg-amber-500/10 text-amber-100`}>
          <Clock className="h-5 w-5 shrink-0" />
          <span>
            A saved report waits for the person who wrote it.{' '}
            <Link to="/login" className="underline">
              Sign in to send it
            </Link>
          </span>
        </p>
      )}
      {sent.map(({ id, title, code }) => (
        <p
          key={id}
          className={`${rowClass} border-emerald-500/30 bg-emerald-500/10 text-emerald-100`}
        >
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          <span className="flex-1 min-w-0 break-words">
            Your saved report was sent:{' '}
            <Link to={`/dashboard/issues/${id}`} className="underline">
              {title}
            </Link>{' '}
            <span className="font-mono">{code}</span>
          </span>
          <button type="button" aria-label="Hide" onClick={() => dismissSent(id)} className="p-1 -m-1">
            <X className="h-4 w-4" />
          </button>
        </p>
      ))}
    </div>
  );
};

export default OutboxBar;
