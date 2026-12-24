import React, { useId, useState } from 'react';
import { Flag } from 'lucide-react';
import { moderationAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';
import { inputClass, primaryButton, secondaryButton, selectClass } from '../ui/styles';

const REASONS = [
  { value: 'spam', label: 'Spam or advertising' },
  { value: 'abuse', label: 'Abusive or hateful' },
  { value: 'private_info', label: 'Shows private information' },
  { value: 'false_report', label: 'False or misleading' },
  { value: 'other', label: 'Something else' },
];

/** Flag an issue or a comment for a moderator. Works without an account. */
const ReportContentButton: React.FC<{ issue?: string; comment?: number }> = (target) => {
  const id = useId();
  const [isOpen, setIsOpen] = useState(false);
  const [reason, setReason] = useState(REASONS[0].value);
  const [note, setNote] = useState('');
  const [message, setMessage] = useState('');
  const [isSent, setIsSent] = useState(false);
  const what = target.comment ? 'comment' : 'issue';

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      const { data } = await moderationAPI.report({ ...target, reason, note: note.trim() });
      setMessage(data.message);
      setIsSent(true);
    } catch (cause) {
      setMessage(getApiErrorMessage(cause, 'Could not send this report.'));
    }
  };

  if (isSent) return <p role="status" className="text-xs text-gray-300">{message}</p>;
  return (
    <div>
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        className="min-h-[36px] inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white"
      >
        <Flag className="h-3.5 w-3.5" /> Report {what}
      </button>
      {isOpen && (
        <form
          onSubmit={submit}
          className="mt-2 p-4 rounded-lg border border-white/15 bg-slate-950 space-y-3 max-w-md"
        >
          <label htmlFor={`${id}-reason`} className="block text-sm text-gray-300">
            What is wrong with this {what}?
          </label>
          <select
            id={`${id}-reason`}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className={selectClass}
          >
            {REASONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
          <input
            aria-label="More detail (optional)"
            placeholder="More detail (optional)"
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className={inputClass}
          />
          <div className="flex gap-2">
            <button type="submit" className={primaryButton}>Send</button>
            <button type="button" onClick={() => setIsOpen(false)} className={secondaryButton}>
              Cancel
            </button>
          </div>
          {message && <p role="alert" className="text-sm text-red-300">{message}</p>}
        </form>
      )}
    </div>
  );
};

export default ReportContentButton;
