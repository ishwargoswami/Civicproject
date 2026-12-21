export function formatVoteCount(count: number | null | undefined): string {
  const safeCount = typeof count === 'number' && Number.isFinite(count) ? Math.max(0, Math.floor(count)) : 0;
  return `${safeCount} ${safeCount === 1 ? 'vote' : 'votes'}`;
}

export function getInitials(
  firstName?: string | null,
  lastName?: string | null,
  fallbackName?: string | null,
): string {
  const f = (firstName || '').trim();
  const l = (lastName || '').trim();
  if (f && l) {
    return `${f.charAt(0)}${l.charAt(0)}`.toUpperCase();
  }
  const source = (f || l || (fallbackName || '')).trim();
  if (!source) return 'U';
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0].charAt(0)}${parts[parts.length - 1].charAt(0)}`.toUpperCase();
  }
  return parts[0].slice(0, 2).toUpperCase();
}

export function formatShortIssueRef(id: string | number | null | undefined): string {
  if (id === null || id === undefined) return '';
  const raw = String(id).trim();
  if (!raw) return '';
  const clean = raw.replace(/-/g, '');
  return `#${clean.slice(0, 8)}`;
}
