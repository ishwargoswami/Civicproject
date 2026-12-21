import { describe, expect, it } from 'vitest';
import {
  filterLegacyChatMessages,
  isLegacyBotMessage,
  shouldHideChatLauncher,
} from './chatbotFilter';

describe('chatbot history filter and launcher visibility', () => {
  it('filters stored bot messages mentioning legacy points, 48h, or removed modules', () => {
    const raw = [
      { id: 1, sender: 'bot', message: 'Issues are resolved within 48 hours! Earn 10 points!' },
      { id: 2, sender: 'user', message: 'Why did points go away?' },
      { id: 3, sender: 'bot', message: 'You can track status updates on /dashboard/issues.' },
      { id: 4, sender: 'bot', message: 'Check /dashboard/events or civic levels on the leaderboard.' },
    ];

    expect(isLegacyBotMessage(raw[0].sender, raw[0].message)).toBe(true);
    expect(isLegacyBotMessage(raw[1].sender, raw[1].message)).toBe(false);
    expect(filterLegacyChatMessages(raw).map((m) => m.id)).toEqual([2, 3]);
  });

  it('hides floating AI launcher on focused form pages to protect primary actions', () => {
    expect(shouldHideChatLauncher('/login')).toBe(true);
    expect(shouldHideChatLauncher('/register')).toBe(true);
    expect(shouldHideChatLauncher('/dashboard/issues/new')).toBe(true);
    expect(shouldHideChatLauncher('/dashboard/settings')).toBe(true);
    expect(shouldHideChatLauncher('/dashboard/maps')).toBe(false);
    expect(shouldHideChatLauncher('/')).toBe(false);
  });
});
