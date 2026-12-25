import React from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Smartphone } from 'lucide-react';
import { useOutbox } from '../../hooks/useOutbox';
import { panelClass, primaryButton } from '../ui/styles';

/** Shown instead of the tracking code when the report could not be sent yet. */
const ReportKept: React.FC<{ id: string; title: string }> = ({ id, title }) => {
  const sent = useOutbox().sent.find((report) => report.waitingId === id);
  const Icon = sent ? CheckCircle2 : Smartphone;
  return (
    <div className="p-4 sm:p-6 max-w-xl mx-auto">
      <div role="status" className={`${panelClass} text-center space-y-5`}>
        <Icon className={`h-12 w-12 mx-auto ${sent ? 'text-emerald-400' : 'text-amber-300'}`} />
        <div>
          <h1 className="text-2xl font-bold text-white">
            {sent ? 'Report sent' : 'Saved on your phone'}
          </h1>
          <p className="mt-1 text-gray-300 break-words">{title}</p>
        </div>
        {sent ? (
          <p className="text-gray-300">
            Your tracking code is <strong className="font-mono text-white">{sent.code}</strong>
          </p>
        ) : (
          <p className="text-gray-300">
            There is no good internet now, so it is <strong>not sent yet</strong>. Open this app
            again when you have internet. It is then sent by itself, and you get your tracking code.
          </p>
        )}
        <Link to={sent ? `/dashboard/issues/${sent.id}` : '/dashboard/track'} className={primaryButton}>
          {sent ? 'Open the report' : 'See saved reports'}
        </Link>
      </div>
    </div>
  );
};

export default ReportKept;
