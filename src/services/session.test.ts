import { AxiosError, AxiosHeaders, InternalAxiosRequestConfig } from 'axios';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const stored = vi.hoisted(() => {
  const values = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  });
  return values;
});

import apiClient, { setSessionEndedHandler } from './apiClient';
import { saveGuestReport } from '../utils/guestReports';

const ID = '11111111-2222-3333-4444-555555555555';

type Reply = { status: number; data?: unknown };

/** Replaces the network. Returns the requests that were sent. */
function answerWith(reply: (config: InternalAxiosRequestConfig) => Reply | null) {
  const sent: InternalAxiosRequestConfig[] = [];
  apiClient.defaults.adapter = async (config) => {
    sent.push({ ...config, headers: new AxiosHeaders(config.headers) });
    const answer = reply(config);
    if (!answer) throw new AxiosError('Network Error', 'ERR_NETWORK', config);
    const response = { ...answer, statusText: '', headers: {}, config, data: answer.data ?? {} };
    if (answer.status >= 400) {
      throw new AxiosError('failed', undefined, config, null, response);
    }
    return response;
  };
  return sent;
}

describe('session handling', () => {
  const onEnded = vi.fn();
  beforeEach(() => {
    stored.clear();
    onEnded.mockClear();
    setSessionEndedHandler(onEnded);
  });

  it('refreshes once for requests that fail together, and keeps the new refresh token', async () => {
    stored.set('token', 'old');
    stored.set('refreshToken', 'r1');
    const sent = answerWith((config) => {
      if (config.url === '/auth/token/refresh/') {
        return { status: 200, data: { access: 'new', refresh: 'r2' } };
      }
      return { status: config.headers.Authorization === 'Bearer new' ? 200 : 401 };
    });
    await Promise.all([apiClient.get('/issues/'), apiClient.get('/auth/me/')]);
    expect(sent.filter((c) => c.url === '/auth/token/refresh/')).toHaveLength(1);
    expect(stored.get('refreshToken')).toBe('r2');
    expect(onEnded).not.toHaveBeenCalled();
  });

  it('keeps the session when the refresh fails because the network is down', async () => {
    stored.set('token', 'old');
    stored.set('refreshToken', 'r1');
    answerWith((config) => (config.url === '/auth/token/refresh/' ? null : { status: 401 }));
    await expect(apiClient.get('/issues/')).rejects.toBeDefined();
    expect(stored.get('refreshToken')).toBe('r1');
    expect(onEnded).not.toHaveBeenCalled();
  });

  it('reads public pages as a guest once the session is over', async () => {
    stored.set('token', 'old');
    stored.set('refreshToken', 'r1');
    answerWith((config) => ({ status: config.headers.Authorization ? 401 : 200 }));
    // The refresh call itself is refused.
    const refuse = apiClient.defaults.adapter as (c: InternalAxiosRequestConfig) => Promise<never>;
    apiClient.defaults.adapter = (config) =>
      config.url === '/auth/token/refresh/'
        ? Promise.reject(
            new AxiosError('refused', undefined, config, null, {
              status: 401, statusText: '', headers: {}, config, data: {},
            }),
          )
        : refuse(config);
    await expect(apiClient.get('/issues/')).resolves.toMatchObject({ status: 200 });
    expect(stored.has('token')).toBe(false);
    expect(onEnded).toHaveBeenCalledOnce();
  });

  it('sends a guest key only for the report it belongs to', async () => {
    saveGuestReport({ id: ID, key: 'secret', code: 'CP-1', title: 'Pothole' });
    const sent = answerWith(() => ({ status: 200 }));
    await apiClient.get(`/issues/${ID}/`);
    await apiClient.get('/issues/');
    await apiClient.get('/issues/99999999-2222-3333-4444-555555555555/');
    expect(sent.map((c) => c.headers['X-Report-Key'])).toEqual(['secret', undefined, undefined]);
  });
});
