import type { QuickReply } from '../../services/chatbot';

/** Shown by the browser itself, so greeting a visitor costs the server nothing. */
export const GREETING =
  'Namaste! How can I help you?\nTell me about a problem in your area, or ask about a report.';

export const STARTERS: QuickReply[] = [
  { text: 'Report a problem', action: 'navigate', url: '/dashboard/issues/new' },
  { text: 'Problems near me', action: 'ask' },
  { text: 'What happened to my complaint?', action: 'ask' },
  { text: 'ફરિયાદ કેવી રીતે નોંધાવવી?', action: 'ask' },
];
