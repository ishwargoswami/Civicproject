import React, { useState } from 'react';
import { issuesAPI } from '../../services/realApi';
import type { IssueDetail } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import { APP_NAME } from '../../utils/brand';
import { formatDate } from '../../utils/formatters';
import { replyMessage, replyUrl, whatsAppLink } from '../../utils/share';
import { ErrorNotice } from '../ui/Feedback';
import { inputClass, primaryButton, secondaryButton } from '../ui/styles';

/** A private link the reporter sends to an office that does not use the app. */
const ReplyLinkPanel: React.FC<{ issue: IssueDetail; onChange: () => void }> = ({
  issue,
  onChange,
}) => {
  const [url, setUrl] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const run = async (work: () => Promise<void>) => {
    setIsSaving(true);
    setNotice('');
    setError('');
    try {
      await work();
      onChange();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not do this.'));
    } finally {
      setIsSaving(false);
    }
  };

  const make = () =>
    run(async () => {
      const { data } = await issuesAPI.makeReplyLink(issue.id);
      setUrl(replyUrl(window.location.origin, data.key));
    });

  const cancel = () =>
    run(async () => {
      await issuesAPI.cancelReplyLink(issue.id);
      setUrl('');
      setNotice('The link does not work any more.');
    });

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setNotice('Link copied.');
    } catch {
      setNotice('Could not copy. Press and hold the link to copy it.');
    }
  };

  return (
    <div className="mt-4 rounded-lg border border-white/10 bg-black/30 p-4 space-y-4">
      <p className="text-sm text-gray-300">
        Send a private link to the officer, ward member or contractor you know. They can answer
        &quot;started&quot; or &quot;done&quot; without an account. Anyone who has the link can
        answer, so {APP_NAME} marks the answer as not from a verified official.
      </p>
      {url ? (
        <>
          <input
            readOnly
            aria-label="Private link"
            value={url}
            onFocus={(event) => event.target.select()}
            className={inputClass}
          />
          <p className="text-sm text-amber-200">
            Copy or send it now. For safety, we cannot show this link again.
          </p>
          <div className="flex flex-wrap gap-3">
            <a
              href={whatsAppLink(replyMessage(issue, url))}
              target="_blank"
              rel="noopener noreferrer"
              className={primaryButton}
            >
              Send on WhatsApp
            </a>
            <button type="button" onClick={copy} className={secondaryButton}>
              Copy link
            </button>
          </div>
        </>
      ) : (
        <>
          {issue.reply_link_until && (
            <p className="text-sm text-gray-300">
              A link works until {formatDate(issue.reply_link_until)}. A new link stops the old one.
            </p>
          )}
          <button type="button" disabled={isSaving} onClick={make} className={primaryButton}>
            {issue.reply_link_until ? 'Make a new link' : 'Make a private link'}
          </button>
        </>
      )}
      {issue.reply_link_until && (
        <button
          type="button"
          disabled={isSaving}
          onClick={cancel}
          className="block min-h-[44px] text-sm text-red-300 hover:text-red-200"
        >
          Stop the link
        </button>
      )}
      {notice && (
        <p role="status" className="text-sm text-emerald-300">
          {notice}
        </p>
      )}
      <ErrorNotice message={error} />
    </div>
  );
};

export default ReplyLinkPanel;
