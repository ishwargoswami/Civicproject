/** Shared looks for form controls and panels. */
export const inputClass =
  'w-full min-h-[44px] px-4 py-2.5 bg-white/5 border border-white/15 rounded-lg text-base sm:text-sm text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500';
export const selectClass = inputClass.replace('bg-white/5', 'bg-slate-900');
export const primaryButton =
  'min-h-[44px] px-5 py-2.5 inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed';
export const secondaryButton =
  'min-h-[44px] px-4 py-2.5 inline-flex items-center justify-center gap-2 rounded-lg bg-white/10 hover:bg-white/20 text-white text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed';
export const panelClass = 'bg-white/5 border border-white/10 rounded-xl p-4 sm:p-6';
