import React from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Building2,
  Camera,
  Check,
  ExternalLink,
  Gauge,
  Languages,
  Loader2,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { AISuggestionResponse } from '../../services/ai';

interface AISuggestionCardProps {
  suggestion: AISuggestionResponse | null;
  isLoading: boolean;
  error: string;
  currentTitle: string;
  onAccept: (suggestion: AISuggestionResponse) => void;
  onDismiss: () => void;
  onApplyCleanTitle?: (cleanTitle: string) => void;
}

const PRIORITY_BADGE_CLASSES: Record<string, string> = {
  critical: 'bg-red-500/20 text-red-200 border border-red-500/40',
  high: 'bg-orange-500/20 text-orange-200 border border-orange-500/40',
  medium: 'bg-yellow-500/20 text-yellow-200 border border-yellow-500/40',
  low: 'bg-blue-500/20 text-blue-200 border border-blue-500/40',
};

const AISuggestionCard: React.FC<AISuggestionCardProps> = ({
  suggestion,
  isLoading,
  error,
  currentTitle,
  onAccept,
  onDismiss,
  onApplyCleanTitle,
}) => {
  if (!isLoading && !error && !suggestion) {
    return null;
  }

  return (
    <section
      aria-label="Report assistant suggestions"
      className="rounded-xl border border-blue-500/30 bg-slate-900/90 p-4 space-y-3 min-w-0"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="h-4 w-4 text-blue-400 shrink-0" />
          <span className="text-sm font-semibold text-white">
            Report Assistant Suggestions
          </span>
          {suggestion && (
            <span className="text-[11px] px-2 py-0.5 rounded bg-white/10 text-gray-300 font-mono">
              {suggestion.model_version}
            </span>
          )}
        </div>
        <span className="text-xs text-gray-400">
          Advisory only — you confirm before submitting
        </span>
      </div>

      {isLoading && (
        <div className="flex items-center gap-2 text-sm text-gray-300 py-1">
          <Loader2 className="h-4 w-4 animate-spin text-blue-400 shrink-0" />
          <span>Checking category, priority, nearby open duplicates, photo quality, and routing...</span>
        </div>
      )}

      {error && !isLoading && (
        <p role="status" className="text-xs text-amber-300">
          {error}
        </p>
      )}

      {suggestion && !isLoading && (
        <div className="space-y-3 min-w-0">
          {/* Category + Priority + Language */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <div className="rounded-lg border border-white/10 bg-white/5 p-3 min-w-0">
              <p className="text-xs text-gray-400 mb-1">Suggested Category</p>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-white">
                  {suggestion.category.label}
                </span>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                    suggestion.category.low_confidence
                      ? 'bg-amber-500/20 text-amber-200 border border-amber-500/30'
                      : 'bg-blue-500/20 text-blue-200 border border-blue-500/30'
                  }`}
                >
                  {Math.round(suggestion.category.confidence * 100)}% match
                  {suggestion.category.low_confidence ? ' (low confidence)' : ''}
                </span>
              </div>
              {suggestion.category.reasons.length > 0 && (
                <p className="text-xs text-gray-400 mt-1.5 break-words">
                  Cue words: {suggestion.category.reasons.join(', ')}
                </p>
              )}
            </div>

            {suggestion.priority && (
              <div className="rounded-lg border border-white/10 bg-white/5 p-3 min-w-0">
                <p className="text-xs text-gray-400 mb-1 flex items-center gap-1.5">
                  <Gauge className="h-3.5 w-3.5 text-amber-300 shrink-0" />
                  <span>Suggested Priority (Editable)</span>
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                      PRIORITY_BADGE_CLASSES[suggestion.priority.level] || PRIORITY_BADGE_CLASSES.medium
                    }`}
                  >
                    {suggestion.priority.label}
                  </span>
                  <span className="text-xs text-gray-300">
                    {Math.round(suggestion.priority.confidence * 100)}% confidence
                  </span>
                </div>
                {suggestion.priority.reasons.length > 0 && (
                  <ul className="mt-1.5 space-y-0.5 text-[11px] text-gray-400">
                    {suggestion.priority.reasons.slice(0, 2).map((reason) => (
                      <li key={reason} className="break-words">
                        • {reason}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <div className="rounded-lg border border-white/10 bg-white/5 p-3 min-w-0">
              <p className="text-xs text-gray-400 mb-1 flex items-center gap-1.5">
                <Languages className="h-3.5 w-3.5 text-purple-300 shrink-0" />
                <span>Detected Language & Clean Title</span>
              </p>
              <p className="text-sm font-medium text-white">
                {suggestion.language.label}
              </p>
              {suggestion.text_suggestion.title && (
                <p className="text-xs text-gray-300 mt-1 break-words">
                  Title hint: <span className="text-white">{suggestion.text_suggestion.title}</span>
                </p>
              )}
            </div>
          </div>

          {/* Nearby Duplicates within 500m */}
          {suggestion.duplicates.length > 0 && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 space-y-2 min-w-0">
              <div className="flex items-center gap-2 text-amber-200 text-sm font-medium">
                <Users className="h-4 w-4 text-amber-400 shrink-0" />
                <span>
                  Possible nearby {suggestion.duplicates.length === 1 ? 'duplicate' : 'duplicates'} within 500m
                </span>
              </div>
              <div className="space-y-2">
                {suggestion.duplicates.map((dup) => (
                  <div
                    key={dup.id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg bg-black/30 border border-white/10 p-2.5 min-w-0"
                  >
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className="text-xs font-mono text-gray-400">
                        {dup.short_ref} · {dup.distance_m != null ? `${Math.round(dup.distance_m)}m away · ` : ''}
                        {dup.match_type === 'nearby_category'
                          ? `${Math.round(dup.similarity_score * 100)}% nearby category match`
                          : `${Math.round(dup.similarity_score * 100)}% text similar`}{' '}
                        · {dup.supporter_count}{' '}
                        {dup.supporter_count === 1 ? 'supporter' : 'supporters'}
                      </p>
                      <p className="text-sm text-white font-medium break-words">
                        {dup.title}
                      </p>
                      {dup.similarity_reasons && dup.similarity_reasons.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-0.5">
                          {dup.similarity_reasons.map((reason) => (
                            <span
                              key={reason}
                              className="text-[11px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-200 border border-amber-500/25"
                            >
                              {reason}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <Link
                      to={`/dashboard/issues/${dup.id}`}
                      className="min-h-[44px] px-3 py-2 bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/40 text-amber-100 rounded-lg text-xs font-medium inline-flex items-center justify-center gap-1.5 shrink-0 transition-colors"
                    >
                      <span>Support theirs</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Photo Quality Warnings */}
          {suggestion.photo_quality.checked &&
            suggestion.photo_quality.warnings.length > 0 && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 space-y-1.5 min-w-0">
                <p className="text-xs font-semibold text-amber-200 flex items-center gap-1.5">
                  <Camera className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                  <span>Photo quality advisories (never blocks submission)</span>
                </p>
                {suggestion.photo_quality.warnings.map((warn) => (
                  <p key={warn.code} className="text-xs text-amber-100 flex items-start gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
                    <span>{warn.message}</span>
                  </p>
                ))}
                <p className="text-[11px] text-gray-400">
                  EXIF location & camera metadata are stripped automatically when saved.
                </p>
              </div>
            )}

          {/* Deterministic Municipal Routing Hint */}
          <div className="rounded-lg border border-white/10 bg-white/5 p-3 text-xs text-gray-300 space-y-1 min-w-0">
            <p className="font-medium text-white flex items-center gap-1.5">
              <Building2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
              <span>Municipal Routing Reference</span>
            </p>
            {suggestion.routing.matched ? (
              <>
                <p className="break-words">
                  <span className="text-gray-400">Likely department:</span>{' '}
                  <span className="text-white">{suggestion.routing.department}</span>{' '}
                  ({suggestion.routing.authority})
                </p>
                <p className="text-[11px] text-gray-400 break-words">
                  {suggestion.routing.source_label || 'Seeded source'} ({suggestion.routing.checked_date}):{' '}
                  {suggestion.routing.source}. {suggestion.routing.note}
                </p>
              </>
            ) : (
              <p className="text-gray-400">{suggestion.routing.note}</p>
            )}
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => onAccept(suggestion)}
              className="min-h-[44px] px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 transition-colors"
            >
              <Check className="h-4 w-4" />
              <span>Accept Suggestion</span>
            </button>
            {onApplyCleanTitle &&
              suggestion.text_suggestion.title &&
              currentTitle.trim().length > 0 &&
              suggestion.text_suggestion.title !== currentTitle.trim() && (
                <button
                  type="button"
                  onClick={() => onApplyCleanTitle(suggestion.text_suggestion.title)}
                  className="min-h-[44px] px-3.5 py-2 bg-white/10 hover:bg-white/20 text-gray-200 rounded-lg text-xs font-medium transition-colors"
                >
                  Apply Clean Title
                </button>
              )}
            <button
              type="button"
              onClick={onDismiss}
              className="min-h-[44px] px-3.5 py-2 border border-white/15 hover:bg-white/10 text-gray-300 rounded-lg text-sm font-medium inline-flex items-center gap-1.5 transition-colors"
            >
              <X className="h-4 w-4" />
              <span>Dismiss</span>
            </button>
          </div>
        </div>
      )}
    </section>
  );
};

export default AISuggestionCard;
