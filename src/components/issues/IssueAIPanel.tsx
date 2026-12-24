import React, { useEffect, useState } from 'react';
import {
  Check,
  Copy,
  FileText,
  Gauge,
  Loader2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import {
  aiAPI,
  EscalationDraftResponse,
  IssuePriorityHintResponse,
} from '../../services/ai';
import { issuesAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';

interface IssueAIPanelProps {
  issueId: string;
  currentPriority: string;
  canOverridePriority: boolean;
  onPriorityUpdated?: (newPriority: string) => void;
  initialPriorityHint?: IssuePriorityHintResponse | null;
  initialDraft?: EscalationDraftResponse | null;
}

const PRIORITY_OPTIONS = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
];

const PRIORITY_BADGE_MAP: Record<string, string> = {
  critical: 'bg-red-500/20 text-red-200 border border-red-500/40',
  high: 'bg-orange-500/20 text-orange-200 border border-orange-500/40',
  medium: 'bg-yellow-500/20 text-yellow-200 border border-yellow-500/40',
  low: 'bg-blue-500/20 text-blue-200 border border-blue-500/40',
};

const LANGUAGE_OPTIONS: Array<{ code: 'en' | 'hi' | 'gu'; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी (Hindi)' },
  { code: 'gu', label: 'ગુજરાતી (Gujarati)' },
];

const IssueAIPanel: React.FC<IssueAIPanelProps> = ({
  issueId,
  currentPriority,
  canOverridePriority,
  onPriorityUpdated,
  initialPriorityHint,
  initialDraft,
}) => {
  const [hint, setHint] = useState<IssuePriorityHintResponse | null>(
    initialPriorityHint ?? null,
  );
  const [hintLoading, setHintLoading] = useState(initialPriorityHint === undefined);
  const [hintError, setHintError] = useState('');

  const [selectedPriority, setSelectedPriority] = useState(currentPriority || 'medium');
  const [savingPriority, setSavingPriority] = useState(false);
  const [prioritySavedMsg, setPrioritySavedMsg] = useState('');

  const [draftLang, setDraftLang] = useState<'en' | 'hi' | 'gu'>('en');
  const [draft, setDraft] = useState<EscalationDraftResponse | null>(initialDraft ?? null);
  const [editableBody, setEditableBody] = useState(initialDraft?.body ?? '');
  const [draftLoading, setDraftLoading] = useState(false);
  const [draftError, setDraftError] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setSelectedPriority(currentPriority || 'medium');
  }, [currentPriority]);

  useEffect(() => {
    if (initialPriorityHint !== undefined) {
      return;
    }
    let active = true;
    const loadHint = async () => {
      setHintLoading(true);
      setHintError('');
      try {
        const res = await aiAPI.getIssuePriorityHint(issueId);
        if (active) {
          setHint(res);
        }
      } catch {
        if (active) {
          setHintError('Priority advisory unavailable right now.');
        }
      } finally {
        if (active) {
          setHintLoading(false);
        }
      }
    };
    void loadHint();
    return () => {
      active = false;
    };
  }, [issueId, initialPriorityHint]);

  const handleSavePriority = async () => {
    if (!canOverridePriority || savingPriority) return;
    setSavingPriority(true);
    setPrioritySavedMsg('');
    try {
      await issuesAPI.updateIssue(issueId, { priority: selectedPriority });
      setPrioritySavedMsg(`Priority saved as ${selectedPriority}.`);
      onPriorityUpdated?.(selectedPriority);
    } catch (cause) {
      setPrioritySavedMsg(getApiErrorMessage(cause, 'Could not update the priority.'));
    } finally {
      setSavingPriority(false);
    }
  };

  const handleGenerateDraft = async () => {
    setDraftLoading(true);
    setDraftError('');
    setCopied(false);
    try {
      const res = await aiAPI.generateEscalationDraft(issueId, draftLang);
      setDraft(res);
      setEditableBody(res.body);
    } catch {
      setDraftError('Could not generate escalation draft right now.');
    } finally {
      setDraftLoading(false);
    }
  };

  const handleCopyDraft = async () => {
    if (!draft) return;
    const fullText = `Subject: ${draft.subject}\n\n${editableBody}`;
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard) {
        await navigator.clipboard.writeText(fullText);
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
      }
    } catch {
      // Clipboard blocked in non-HTTPS contexts; textarea remains directly selectable
    }
  };

  const isOverridden =
    hint != null && currentPriority && currentPriority !== hint.prediction.level;

  return (
    <section
      aria-label="AI Priority Advisory and Escalation Draft"
      className="rounded-xl border border-blue-500/25 bg-slate-900/70 p-4 sm:p-6 space-y-5 min-w-0"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-blue-400 shrink-0" />
          <h2 className="text-lg font-semibold text-white">
            AI Priority & Escalation Tools
          </h2>
        </div>
        <span className="text-xs text-gray-400">
          Human-in-the-loop — advisory only, manual submission
        </span>
      </div>

      {/* Priority Prediction & Override */}
      <div className="rounded-lg border border-white/10 bg-white/5 p-4 space-y-3 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-medium text-white flex items-center gap-2">
            <Gauge className="h-4 w-4 text-amber-300 shrink-0" />
            <span>AI Priority Assessment</span>
          </p>
          {hint && (
            <span className="text-[11px] px-2 py-0.5 rounded bg-white/10 text-gray-300 font-mono">
              {hint.prediction.model_version}
            </span>
          )}
        </div>

        {hintLoading && (
          <div className="flex items-center gap-2 text-xs text-gray-300">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-400" />
            <span>Evaluating text cues, category SLA, and supporter backing...</span>
          </div>
        )}

        {hintError && !hintLoading && (
          <p className="text-xs text-amber-300">{hintError}</p>
        )}

        {hint && !hintLoading && (
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-gray-400">Predicted:</span>
              <span
                className={`text-xs px-2.5 py-0.5 rounded-full font-semibold ${
                  PRIORITY_BADGE_MAP[hint.prediction.level] || PRIORITY_BADGE_MAP.medium
                }`}
              >
                {hint.prediction.label}
              </span>
              <span className="text-xs text-gray-300">
                {Math.round(hint.prediction.confidence * 100)}% confidence
              </span>
              {isOverridden && (
                <span className="text-xs px-2 py-0.5 rounded bg-purple-500/20 text-purple-200 border border-purple-500/30">
                  Overridden to {currentPriority}
                </span>
              )}
            </div>

            {hint.prediction.reasons.length > 0 && (
              <ul className="space-y-1 text-xs text-gray-300">
                {hint.prediction.reasons.map((reason) => (
                  <li key={reason} className="break-words">
                    • {reason}
                  </li>
                ))}
              </ul>
            )}

            {canOverridePriority && (
              <div className="pt-2 border-t border-white/10 flex flex-wrap items-center gap-2">
                <label
                  htmlFor="issue-priority-override"
                  className="text-xs text-gray-300"
                >
                  Override Priority:
                </label>
                <select
                  id="issue-priority-override"
                  aria-label="Override priority"
                  value={selectedPriority}
                  onChange={(e) => setSelectedPriority(e.target.value)}
                  className="min-h-[40px] px-3 py-1.5 bg-slate-900 border border-white/15 rounded-lg text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  {PRIORITY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={handleSavePriority}
                  disabled={savingPriority || selectedPriority === currentPriority}
                  className="min-h-[40px] px-3.5 py-1.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
                >
                  {savingPriority ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <ShieldCheck className="h-3.5 w-3.5" />
                  )}
                  <span>Save Priority</span>
                </button>
                {prioritySavedMsg && (
                  <span className="text-xs text-emerald-300">{prioritySavedMsg}</span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Escalation Draft Generator */}
      <div className="rounded-lg border border-white/10 bg-white/5 p-4 space-y-3 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-white flex items-center gap-2">
              <FileText className="h-4 w-4 text-emerald-400 shrink-0" />
              <span>Escalation Draft Generator</span>
            </p>
            <p className="text-xs text-gray-400 mt-0.5">
              Grounded in real issue age, supporters, SLA, and directory authority — copy and submit manually.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="escalation-lang" className="text-xs text-gray-300">
            Language:
          </label>
          <select
            id="escalation-lang"
            aria-label="Escalation draft language"
            value={draftLang}
            onChange={(e) => setDraftLang(e.target.value as 'en' | 'hi' | 'gu')}
            className="min-h-[40px] px-3 py-1.5 bg-slate-900 border border-white/15 rounded-lg text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {LANGUAGE_OPTIONS.map((opt) => (
              <option key={opt.code} value={opt.code}>
                {opt.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleGenerateDraft}
            disabled={draftLoading}
            className="min-h-[40px] px-4 py-1.5 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
          >
            {draftLoading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <FileText className="h-3.5 w-3.5" />
            )}
            <span>{draftLoading ? 'Generating...' : 'Generate Escalation Draft'}</span>
          </button>
        </div>

        {draftError && <p className="text-xs text-amber-300">{draftError}</p>}

        {draft && (
          <div className="space-y-2.5 pt-2 border-t border-white/10">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-gray-300 break-words">
                <span className="text-gray-400">Subject:</span>{' '}
                <span className="text-white font-medium">{draft.subject}</span>
              </p>
              <button
                type="button"
                onClick={handleCopyDraft}
                className="min-h-[36px] px-3 py-1.5 bg-white/10 hover:bg-white/20 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors shrink-0"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                    <span>Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Draft</span>
                  </>
                )}
              </button>
            </div>

            <textarea
              aria-label="Editable escalation draft body"
              rows={9}
              value={editableBody}
              onChange={(e) => setEditableBody(e.target.value)}
              className="w-full px-3 py-2.5 bg-black/40 border border-white/15 rounded-lg text-xs text-gray-200 font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-emerald-500"
            />

            <p className="text-[11px] text-gray-400">{draft.disclaimer}</p>
          </div>
        )}
      </div>
    </section>
  );
};

export default IssueAIPanel;
