import React, { useState } from 'react';
import { CheckCircle, XCircle } from 'lucide-react';
import { issuesAPI } from '../../services/realApi';
import type { IssueDetail } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import type { SpotPhoto } from '../../utils/spotPhoto';
import { ErrorNotice } from '../ui/Feedback';
import PhotoInput from '../ui/PhotoInput';
import { inputClass, primaryButton, secondaryButton } from '../ui/styles';

const PHOTO_WARNINGS = {
  same_as_report: 'The repair photo looks like the same picture as in the report.',
  used_before: 'The repair photo looks like a picture already used for another repair.',
};

/** "Is it really fixed?" The reporter's yes closes the issue; any no reopens it. */
const FixCheck: React.FC<{
  issue: IssueDetail;
  /** The fix was reported through the private link, not by a checked official. */
  isUnverified?: boolean;
  onDone: () => void;
}> = ({ issue, isUnverified = false, onDone }) => {
  const [answer, setAnswer] = useState<boolean | null>(null);
  const [photo, setPhoto] = useState<SpotPhoto | null>(null);
  const [note, setNote] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const { can_verify, has_verified, fixed, not_fixed, photo_warning } = issue.verification;

  if (issue.status !== 'resolved') return null;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (answer === null) return;
    setIsSaving(true);
    setError('');
    try {
      await issuesAPI.verify(issue.id, {
        actually_fixed: answer,
        photo,
        note: note.trim(),
      });
      onDone();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not save your answer.'));
      setIsSaving(false);
    }
  };

  return (
    <section
      aria-labelledby="fix-check-title"
      className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 sm:p-6 space-y-4"
    >
      <div>
        <h2 id="fix-check-title" className="text-xl font-semibold text-white">
          <span lang="hi-Latn">Theek hua?</span>
          <span className="block text-base font-normal text-gray-300">Is it really fixed?</span>
        </h2>
        <p className="mt-1 text-sm text-gray-300">
          This was marked as done. It only closes once the reporter confirms it.
          {fixed + not_fixed > 0 && ` So far ${fixed} said fixed and ${not_fixed} said not fixed.`}
        </p>
      </div>

      {isUnverified && (
        <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          This answer came through the reporter&apos;s private link, not from a verified official.
          Please look at the place itself before you answer.
        </p>
      )}
      {photo_warning && (
        <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          {PHOTO_WARNINGS[photo_warning]} It may be a simple mistake, so please look at the place
          itself before you answer. (Automatic check)
        </p>
      )}

      {has_verified && (
        <p className="text-sm text-emerald-300">
          Thank you, your answer is saved. We are waiting for the reporter.
        </p>
      )}
      {!has_verified && !can_verify && (
        <p className="text-sm text-gray-300">
          The reporter and supporters can answer. Support this issue to add your check.
        </p>
      )}

      {can_verify && (
        <form onSubmit={submit} className="space-y-4">
          <div role="group" aria-label="Your answer" className="flex flex-wrap gap-3">
            <button
              type="button"
              aria-pressed={answer === true}
              onClick={() => setAnswer(true)}
              className={answer === true ? `${primaryButton} !bg-emerald-600` : secondaryButton}
            >
              <CheckCircle className="h-5 w-5 shrink-0" />
              <span className="text-left">
                <span lang="hi-Latn" className="block">Haan, ho gaya</span>{' '}
                <span className="block text-xs font-normal">Yes, it&apos;s fixed</span>
              </span>
            </button>
            <button
              type="button"
              aria-pressed={answer === false}
              onClick={() => setAnswer(false)}
              className={answer === false ? `${primaryButton} !bg-orange-600` : secondaryButton}
            >
              <XCircle className="h-5 w-5 shrink-0" />
              <span className="text-left">
                <span lang="hi-Latn" className="block">Nahi, abhi nahi</span>{' '}
                <span className="block text-xs font-normal">No, not yet</span>
              </span>
            </button>
          </div>
          {answer !== null && (
            <>
              <PhotoInput label="Photo of it now" photo={photo} onChange={setPhoto} />
              <div>
                <label htmlFor="fix-note" className="block text-sm text-gray-300 mb-1.5">
                  {answer ? 'Anything to add? (optional)' : 'What is still wrong? (optional)'}
                </label>
                <textarea
                  id="fix-note"
                  rows={2}
                  maxLength={500}
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  className={inputClass}
                />
              </div>
              <ErrorNotice message={error} />
              <button type="submit" disabled={isSaving} className={primaryButton}>
                {isSaving ? 'Saving...' : answer ? 'Confirm the fix' : 'Reopen this issue'}
              </button>
            </>
          )}
        </form>
      )}
    </section>
  );
};

export default FixCheck;
