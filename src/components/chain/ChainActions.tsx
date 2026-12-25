import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAsync } from '../../hooks/useAsync';
import { officialsAPI } from '../../services/officialsApi';
import { issuesAPI } from '../../services/realApi';
import type { ChainAction, HandoverStep, IssueDetail } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import { STEP_LABELS } from '../../utils/chain';
import type { SpotPhoto } from '../../utils/spotPhoto';
import { ErrorNotice, Spinner } from '../ui/Feedback';
import PhotoInput from '../ui/PhotoInput';
import { inputClass, primaryButton, secondaryButton, selectClass } from '../ui/styles';
import ReplyLinkPanel from './ReplyLinkPanel';

interface FormSpec {
  button: string;
  help: string;
  submit: string;
  note?: 'optional' | 'required';
  noteLabel?: string;
  photo?: 'optional' | 'required';
}

/** Every step but the private link, which has a panel of its own. */
type FormAction = Exclude<ChainAction, 'reply_link'>;

const FORMS: Record<FormAction, FormSpec> = {
  take: {
    button: 'Take this on',
    help: 'Your name is shown and your time starts now.',
    submit: 'Take this on',
  },
  forward: {
    button: 'Forward to another official',
    help: 'Their time starts now. Your turn stays on the record.',
    submit: 'Forward',
    note: 'optional',
    noteLabel: 'Note, shown to everyone (optional)',
  },
  give_work: {
    button: 'Give the work out',
    help: 'Choose the contractor or city team that will repair this.',
    submit: 'Give the work',
    note: 'optional',
    noteLabel: 'Note, shown to everyone (optional)',
  },
  start: {
    button: 'Start the work',
    help: 'If other jobs were in front of this one, say why it goes first.',
    submit: 'Start',
    note: 'optional',
    noteLabel: 'Reason, shown to everyone',
  },
  finish: {
    button: 'The work is done',
    help: 'Add a photo of the repair. The reporter then checks it.',
    submit: 'Send for checking',
    note: 'optional',
    noteLabel: 'What was done? (optional)',
    photo: 'required',
  },
  send_back: {
    button: 'Send back',
    help: 'It returns to the officer who gave you the work.',
    submit: 'Send back',
    note: 'required',
    noteLabel: 'Why? Shown to everyone',
  },
  delay: {
    button: 'Explain a delay',
    help: 'Citizens see your reason and the new date. The target stays the same.',
    submit: 'Publish the reason',
    note: 'required',
    noteLabel: 'What is holding it up?',
  },
  remind: {
    button: 'Remind them',
    help: 'The target date has passed. You can remind them once a day.',
    submit: 'Send a reminder',
  },
  record: {
    button: 'I told an office about this',
    help: 'Write down which office you told, and when. It is shown as your word. Please do not write names or phone numbers.',
    submit: 'Save',
    note: 'optional',
    noteLabel: 'Anything to add? (optional)',
  },
  mark_fixed: {
    button: 'It is fixed',
    help: 'This closes your report. A photo helps others trust it.',
    submit: 'Close as fixed',
    note: 'optional',
    noteLabel: 'Anything to add? (optional)',
    photo: 'optional',
  },
};

const today = () => new Date().toLocaleDateString('en-CA');

const HolderSelect: React.FC<{
  issueId: string;
  kind: 'officials' | 'organizations';
  value: string;
  onChange: (value: string) => void;
}> = ({ issueId, kind, value, onChange }) => {
  const load = useCallback(() => officialsAPI.getHandoverOptions(issueId), [issueId]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load the list.');
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Loading the list" />;
  const options = data[kind];
  if (options.length === 0) {
    return (
      <p className="text-sm text-amber-200">
        Nobody suitable has joined for this area yet. They can ask to join on the{' '}
        <Link to="/join" className="underline">
          page for officials and contractors
        </Link>
        .
      </p>
    );
  }
  return (
    <select
      required
      aria-label={kind === 'officials' ? 'Official' : 'Contractor or city team'}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={selectClass}
    >
      <option value="">Choose</option>
      {options.map((option) => (
        <option key={option.id} value={option.id}>
          {option.name} ({option.detail})
        </option>
      ))}
    </select>
  );
};

const ActionForm: React.FC<{
  action: FormAction;
  issue: IssueDetail;
  onDone: () => void;
  onCancel: () => void;
}> = ({ action, issue, onDone, onCancel }) => {
  const spec = FORMS[action];
  const [note, setNote] = useState('');
  const [photo, setPhoto] = useState<SpotPhoto | null>(null);
  const [holder, setHolder] = useState('');
  const [step, setStep] = useState<HandoverStep>('officer');
  const [priority, setPriority] = useState<string>(issue.priority);
  const [date, setDate] = useState(action === 'record' ? today() : '');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const needsHolder = action === 'forward' || action === 'give_work';

  const send = () => {
    const text = note.trim();
    switch (action) {
      case 'take':
        return officialsAPI.assignToMe(issue.id);
      case 'forward':
        return issuesAPI.moveChain(issue.id, 'forward', { official: holder, note: text });
      case 'give_work':
        return issuesAPI.moveChain(issue.id, 'forward', {
          organization: holder,
          priority,
          note: text,
        });
      case 'send_back':
        return issuesAPI.moveChain(issue.id, 'send-back', { note: text });
      case 'delay':
        return issuesAPI.moveChain(issue.id, 'delay', { note: text, expected_on: date });
      case 'record':
        return issuesAPI.moveChain(issue.id, 'record-step', { step, told_on: date, note: text });
      case 'mark_fixed':
        return issuesAPI.moveChain(issue.id, 'fixed', { note: text, photo });
      default:
        return issuesAPI.moveChain(issue.id, action, { note: text, photo });
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (spec.photo === 'required' && !photo) {
      setError('Add a photo of the finished work.');
      return;
    }
    setIsSaving(true);
    setError('');
    try {
      await send();
      onDone();
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not save this.'));
      setIsSaving(false);
    }
  };

  return (
    <form
      onSubmit={submit}
      aria-label={spec.button}
      className="mt-4 rounded-lg border border-white/10 bg-black/30 p-4 space-y-4"
    >
      <p className="text-sm text-gray-300">{spec.help}</p>
      {needsHolder && (
        <HolderSelect
          issueId={issue.id}
          kind={action === 'forward' ? 'officials' : 'organizations'}
          value={holder}
          onChange={setHolder}
        />
      )}
      {action === 'give_work' && (
        <label className="block text-sm text-gray-300">
          How urgent is it? The reporter only suggested this; your choice decides the queue.
          <select
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
            className={`${selectClass} mt-1.5`}
          >
            <option value="critical">Critical: someone could get hurt</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </label>
      )}
      {action === 'record' && (
        <select
          aria-label="Office you told"
          value={step}
          onChange={(event) => setStep(event.target.value as HandoverStep)}
          className={selectClass}
        >
          {Object.entries(STEP_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      )}
      {(action === 'record' || action === 'delay') && (
        <label className="block text-sm text-gray-300">
          {action === 'record' ? 'When did you tell them?' : 'New date'}
          <input
            type="date"
            required
            value={date}
            {...(action === 'record' ? { max: today() } : { min: today() })}
            onChange={(event) => setDate(event.target.value)}
            className={`${inputClass} mt-1.5 [color-scheme:dark]`}
          />
        </label>
      )}
      {spec.photo && <PhotoInput label="Photo of it now" photo={photo} onChange={setPhoto} />}
      {spec.note && (
        <textarea
          rows={2}
          maxLength={500}
          required={spec.note === 'required'}
          aria-label={spec.noteLabel}
          placeholder={spec.noteLabel}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          className={inputClass}
        />
      )}
      <ErrorNotice message={error} />
      <div className="flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={isSaving || (needsHolder && !holder)}
          className={primaryButton}
        >
          {isSaving ? 'Saving...' : spec.submit}
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Cancel
        </button>
      </div>
    </form>
  );
};

function buttonLabel(action: ChainAction, issue: IssueDetail): string {
  if (action === 'reply_link') return 'Ask an office to answer';
  if (action === 'take' && issue.with_now?.organization) return 'Take it back';
  return FORMS[action].button;
}

/** Only what the server says this person may do now. */
const ChainActions: React.FC<{ issue: IssueDetail; onDone: () => void }> = ({ issue, onDone }) => {
  const [active, setActive] = useState<ChainAction | null>(null);
  if (issue.actions.length === 0) return null;
  return (
    <div className="mt-5 pt-5 border-t border-white/10">
      <div className="flex flex-wrap gap-2">
        {issue.actions.map((action) => (
          <button
            key={action}
            type="button"
            aria-expanded={active === action}
            onClick={() => setActive(active === action ? null : action)}
            className={secondaryButton}
          >
            {buttonLabel(action, issue)}
          </button>
        ))}
      </div>
      {active === 'reply_link' && <ReplyLinkPanel issue={issue} onChange={onDone} />}
      {active && active !== 'reply_link' && (
        <ActionForm
          key={active}
          action={active}
          issue={issue}
          onDone={() => {
            setActive(null);
            onDone();
          }}
          onCancel={() => setActive(null)}
        />
      )}
    </div>
  );
};

export default ChainActions;
