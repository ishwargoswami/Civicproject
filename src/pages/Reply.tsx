import React, { useCallback, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { MapPin } from 'lucide-react';
import { ErrorNotice, Spinner } from '../components/ui/Feedback';
import Logo from '../components/ui/Logo';
import PhotoInput from '../components/ui/PhotoInput';
import { inputClass, panelClass, primaryButton, secondaryButton } from '../components/ui/styles';
import { useAsync } from '../hooks/useAsync';
import { type LinkAnswer, type LinkedReport, replyAPI } from '../services/realApi';
import { getApiErrorMessage } from '../utils/apiError';
import { APP_NAME } from '../utils/brand';
import { formatDate } from '../utils/formatters';
import { STATUS_LABELS } from '../utils/issueStatus';
import { extractIssueCoordinates } from '../utils/location';
import type { SpotPhoto } from '../utils/spotPhoto';

const ANSWER_LABELS: Record<LinkAnswer, string> = {
  started: 'Work has started',
  done: 'It is done',
};

const AnswerForm: React.FC<{
  linkKey: string;
  answers: LinkAnswer[];
  onSaved: (report: LinkedReport) => void;
}> = ({ linkKey, answers, onSaved }) => {
  const [answer, setAnswer] = useState<LinkAnswer | null>(null);
  const [note, setNote] = useState('');
  const [photo, setPhoto] = useState<SpotPhoto | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!answer) return;
    if (answer === 'done' && !photo) {
      setError('Add a photo of the finished work.');
      return;
    }
    setIsSaving(true);
    setError('');
    try {
      const { data } = await replyAPI.answer(linkKey, {
        answer,
        note: note.trim(),
        photo: answer === 'done' ? photo : null,
      });
      onSaved(data);
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not save your answer.'));
      setIsSaving(false);
    }
  };

  return (
    <form onSubmit={submit} aria-label="Your answer" className="space-y-4">
      <div role="group" aria-label="What happened" className="flex flex-wrap gap-3">
        {answers.map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={answer === name}
            onClick={() => setAnswer(name)}
            className={answer === name ? primaryButton : secondaryButton}
          >
            {ANSWER_LABELS[name]}
          </button>
        ))}
      </div>
      {answer && (
        <>
          {answer === 'done' && (
            <PhotoInput label="Photo of the finished work" photo={photo} onChange={setPhoto} />
          )}
          <textarea
            rows={2}
            maxLength={500}
            aria-label="Anything to add? (optional)"
            placeholder="Anything to add? (optional)"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className={inputClass}
          />
          <p className="text-xs text-gray-400">
            Your answer is public and marked as not from a verified official. Please do not write
            names or phone numbers.
          </p>
          <ErrorNotice message={error} />
          <button type="submit" disabled={isSaving} className={primaryButton}>
            {isSaving ? 'Sending...' : 'Send answer'}
          </button>
        </>
      )}
    </form>
  );
};

const Report: React.FC<{ linkKey: string }> = ({ linkKey }) => {
  const load = useCallback(() => replyAPI.open(linkKey), [linkKey]);
  const { data, setData, error, isLoading, reload } = useAsync(load, 'Could not open this link.');
  const [isSaved, setIsSaved] = useState(false);

  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Opening the report" />;

  const { issue, answers } = data;
  const picture = issue.before_photo ?? issue.images[0]?.image;
  const pin = extractIssueCoordinates(issue);
  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl sm:text-3xl font-bold break-words">{issue.title}</h1>
        <p className="text-sm text-gray-400">
          {issue.category_name} · reported on {formatDate(issue.created_at)} ·{' '}
          {STATUS_LABELS[issue.status]}
        </p>
      </div>
      <p className="text-gray-200 whitespace-pre-wrap break-words">{issue.description}</p>
      {picture && (
        <img
          src={picture}
          alt="The reported problem"
          className="w-full max-h-80 object-cover rounded-lg border border-white/10"
        />
      )}
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm text-gray-300">
          {[issue.area, issue.address].filter(Boolean).join(', ')}
        </p>
        {pin && (
          <a
            href={`https://www.google.com/maps/search/?api=1&query=${pin.latitude},${pin.longitude}`}
            target="_blank"
            rel="noopener noreferrer"
            className={secondaryButton}
          >
            <MapPin className="h-4 w-4" /> Open the place in Maps
          </a>
        )}
      </div>
      <section className={`${panelClass} space-y-4`}>
        <div>
          <h2 className="text-lg font-semibold">Your answer</h2>
          <p className="mt-1 text-sm text-gray-400">You do not need an account.</p>
        </div>
        {isSaved && (
          <p role="status" className="text-emerald-300">
            Thank you, your answer is saved.
            {issue.status === 'resolved' && ' The reporter now checks the repair.'}
          </p>
        )}
        {answers.length > 0 ? (
          <AnswerForm
            key={issue.status}
            linkKey={linkKey}
            answers={answers}
            onSaved={(report) => {
              setData(report);
              setIsSaved(true);
            }}
          />
        ) : (
          !isSaved && (
            <p className="text-sm text-gray-300">
              No answer is needed now. The work was marked as done, or an official handles it in
              the app.
            </p>
          )
        )}
      </section>
    </>
  );
};

/** Opened from the private link a reporter sends to an office without an account. */
const Reply: React.FC = () => {
  const linkKey = useLocation().hash.slice(1);
  return (
    <div className="min-h-screen bg-black text-white">
      <main className="max-w-2xl mx-auto px-4 py-6 sm:py-10 space-y-6">
        <Link to="/" className="inline-flex items-center gap-2 min-h-[44px] hover:opacity-80">
          <Logo className="h-8 w-8" />
          <span className="text-lg font-bold">{APP_NAME}</span>
        </Link>
        {linkKey ? (
          <Report key={linkKey} linkKey={linkKey} />
        ) : (
          <p className="text-gray-300">
            This link is not complete. Open it again from the message you got.
          </p>
        )}
        <p className="text-sm text-gray-400">
          Do you handle problems like this often?{' '}
          <Link to="/join" className="text-blue-400 underline">
            Join as an official or contractor
          </Link>
        </p>
      </main>
    </div>
  );
};

export default Reply;
