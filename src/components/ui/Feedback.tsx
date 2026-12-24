import React from 'react';
import { Loader2 } from 'lucide-react';
import { secondaryButton } from './styles';

export const Spinner: React.FC<{ label?: string }> = ({ label = 'Loading' }) => (
  <div role="status" className="py-12 flex justify-center">
    <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
    <span className="sr-only">{label}</span>
  </div>
);

export const FullPageSpinner: React.FC = () => (
  <div className="min-h-screen bg-black flex items-center justify-center">
    <Spinner />
  </div>
);

export const ErrorNotice: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) =>
  message ? (
    <div
      role="alert"
      className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300 flex flex-wrap items-center justify-between gap-3"
    >
      <span>{message}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className={secondaryButton}>
          Try again
        </button>
      )}
    </div>
  ) : null;

export const Pagination: React.FC<{
  page: number;
  pageSize: number;
  count: number;
  onChange: (page: number) => void;
}> = ({ page, pageSize, count, onChange }) => {
  const pages = Math.ceil(count / pageSize);
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pages" className="mt-6 flex items-center justify-center gap-4">
      <button
        type="button"
        className={secondaryButton}
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
      >
        Previous
      </button>
      <span className="text-sm text-gray-400">
        Page {page} of {pages}
      </span>
      <button
        type="button"
        className={secondaryButton}
        disabled={page >= pages}
        onClick={() => onChange(page + 1)}
      >
        Next
      </button>
    </nav>
  );
};

export const StatTile: React.FC<{ label: string; value: React.ReactNode; hint?: string }> = ({
  label,
  value,
  hint,
}) => (
  <div className="bg-white/5 border border-white/10 rounded-xl p-4 min-w-0">
    <p className="text-2xl font-bold text-white">{value}</p>
    <p className="text-sm text-gray-300">{label}</p>
    {hint && <p className="mt-1 text-xs text-gray-400">{hint}</p>}
  </div>
);
