import { configureStore } from '@reduxjs/toolkit';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { service } = vi.hoisted(() => {
  const saved = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => saved.get(key) ?? null,
    setItem: (key: string, value: string) => saved.set(key, value),
    removeItem: (key: string) => saved.delete(key),
  });
  return { service: { startSession: vi.fn(), sendMessage: vi.fn(), getChatHistory: vi.fn() } };
});
vi.mock('../../services/chatbot', () => ({ default: service }));

import chatbot, { askAssistant, openChat } from './chatbotSlice';
import { sessionEnded } from './authSlice';

const answer = {
  user_message: { id: 1, sender: 'user', message: 'hi', created_at: '' },
  bot_response: { id: 2, sender: 'bot', message: 'Namaste!', created_at: '' },
};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const makeStore = () => configureStore({ reducer: { chatbot } }) as any;

describe('talking to the assistant', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    localStorage.removeItem('chat_session_id');
    service.startSession.mockResolvedValue({ session_id: 'new' });
    service.sendMessage.mockResolvedValue(answer);
  });

  it('stores nothing on the server until something is asked', async () => {
    const store = makeStore();
    store.dispatch(openChat());
    expect(service.startSession).not.toHaveBeenCalled();
    const asked = store.dispatch(askAssistant('hi'));
    // The question shows at once, before the answer is there.
    expect(store.getState().chatbot.messages).toHaveLength(1);
    await asked;
    expect(service.sendMessage).toHaveBeenCalledWith('new', 'hi', null);
    expect(store.getState().chatbot.messages).toHaveLength(2);
  });

  it('starts again when the old chat no longer works', async () => {
    localStorage.setItem('chat_session_id', 'old');
    service.sendMessage.mockRejectedValueOnce({ response: { status: 403 } });
    const store = makeStore();
    await store.dispatch(askAssistant('hi'));
    expect(service.sendMessage.mock.calls.map(([id]) => id)).toEqual(['old', 'new']);
    expect(store.getState().chatbot.sessionId).toBe('new');
  });

  it('keeps the question when the answer does not arrive', async () => {
    service.sendMessage.mockRejectedValue(new Error('offline'));
    const store = makeStore();
    await store.dispatch(askAssistant('hi'));
    const { messages, error, failedMessage, isTyping } = store.getState().chatbot;
    expect([messages.length, failedMessage, isTyping]).toEqual([0, 'hi', false]);
    expect(error).toBeTruthy();
  });

  it('forgets the talk when the person signs out', async () => {
    const store = makeStore();
    await store.dispatch(askAssistant('hi'));
    store.dispatch(sessionEnded());
    expect(store.getState().chatbot.messages).toEqual([]);
    expect(localStorage.getItem('chat_session_id')).toBeNull();
  });
});
