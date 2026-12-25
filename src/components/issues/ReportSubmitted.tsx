import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Copy } from 'lucide-react';
import type { CreatedIssue } from '../../types/issue';
import SwachhataTip from './SwachhataTip';
import { panelClass, primaryButton, secondaryButton } from '../ui/styles';

const ReportSubmitted: React.FC<{ issue: CreatedIssue; isSaved: boolean }> = ({
  issue,
  isSaved,
}) => {
  const [isCopied, setIsCopied] = useState(false);
  const top = useRef<HTMLDivElement>(null);
  // Braces matter: newer browsers return a promise here, which React must not get.
  useEffect(() => {
    top.current?.scrollIntoView();
  }, []);

  const issuePath = `/dashboard/issues/${issue.id}`;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(issue.tracking_code);
      setIsCopied(true);
    } catch {
      // Clipboard is blocked on some browsers; the code stays selectable.
    }
  };

  return (
    <div ref={top} className="p-4 sm:p-6 max-w-xl mx-auto">
      <div className={`${panelClass} text-center space-y-5`}>
        <CheckCircle2 className="h-12 w-12 text-emerald-400 mx-auto" />
        <div>
          <h1 className="text-2xl font-bold text-white">Thank you, it is reported</h1>
          <p className="mt-1 text-gray-300 break-words">{issue.title}</p>
        </div>
        <div className="rounded-lg bg-black/40 border border-white/10 p-4">
          <p className="text-sm text-gray-400">Your tracking code</p>
          <p className="my-1 text-2xl font-mono font-bold text-white select-all">
            {issue.tracking_code}
          </p>
          <button type="button" onClick={copy} className={secondaryButton}>
            <Copy className="h-4 w-4" /> {isCopied ? 'Copied' : 'Copy code'}
          </button>
        </div>
        {issue.guest_key && (
          <p className="text-sm text-gray-300">
            {isSaved
              ? 'Anyone can follow the report with this code. Only this device can confirm the fix, because you reported without an account. Sign in to keep the report in your account and get updates by email.'
              : 'Your browser did not let us remember this report, so keep the code to follow it. To confirm fixes later, report while signed in.'}
          </p>
        )}
        {issue.category === 'garbage' && <SwachhataTip />}
        <div className="flex flex-col sm:flex-row justify-center gap-3">
          <Link to={issuePath} className={primaryButton}>
            View your report
          </Link>
          {issue.guest_key && isSaved && (
            <Link to="/login" state={{ from: { pathname: issuePath } }} className={secondaryButton}>
              Sign in to keep it
            </Link>
          )}
        </div>
      </div>
    </div>
  );
};

export default ReportSubmitted;
