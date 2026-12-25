const LEGACY_KILLED_PHRASES = [
  'points',
  '48 hours',
  '48h',
  'civic levels',
  'community credits',
  'leaderboard',
  '/dashboard/events',
  '/dashboard/forum',
  '/dashboard/transparency',
];

const CHAT_HIDDEN_ROUTES = [
  '/login',
  '/register',
  '/forgot-password',
  '/join',
  '/reply',
  '/dashboard/issues/new',
  '/dashboard/events/create',
  '/dashboard/settings',
];

export function isLegacyBotMessage(sender: string, message: string): boolean {
  if (sender !== 'bot') return false;
  const lowered = (message || '').toLowerCase();
  return LEGACY_KILLED_PHRASES.some((phrase) => lowered.includes(phrase));
}

export function filterLegacyChatMessages<
  T extends { sender: string; message: string },
>(messages: T[]): T[] {
  return (messages || []).filter(
    (msg) => !isLegacyBotMessage(msg.sender, msg.message),
  );
}

export function shouldHideChatLauncher(pathname: string): boolean {
  const normalized = (pathname || '').split('?')[0].replace(/\/+$/, '') || '/';
  return CHAT_HIDDEN_ROUTES.includes(normalized);
}
