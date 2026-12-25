import { AxiosError, type AxiosResponse } from 'axios';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { clearSession, saveSession } from '../services/apiClient';
import { issuesAPI, type NewIssue } from '../services/realApi';
import { listGuestReports } from './guestReports';
import { newReportId, outboxStore, sendOrKeep, sendWaiting } from './outbox';

/** Just enough of the browser's database for these tests. */
function fakeDatabase() {
  const rows = new Map<string, { id: string }>();
  const later = (target: object, event: string) =>
    setTimeout(() => (target as Record<string, (() => void) | undefined>)[event]?.());
  const objectStore = () => ({
    put: (row: { id: string }) => ({ result: rows.set(row.id, structuredClone(row)) }),
    get: (id: string) => ({ result: rows.get(id) }),
    getAll: () => ({ result: [...rows.values()] }),
    delete: (id: string) => ({ result: rows.delete(id) }),
  });
  const db = {
    close: () => undefined,
    transaction: () => {
      const transaction = { objectStore };
      later(transaction, 'oncomplete');
      return transaction;
    },
  };
  return {
    open: () => {
      const request = { result: db };
      later(request, 'onsuccess');
      return request;
    },
  };
}

const storage = new Map<string, string>();
const report: NewIssue = {
  title: 'Garbage',
  description: 'Not collected',
  category: 'garbage',
  priority: 'medium',
  location: { latitude: 23, longitude: 72, address: '' },
  images: [],
};
const session = (userId: number) => saveSession(`x.${btoa(JSON.stringify({ user_id: userId }))}.x`, 'r');
const answer = (status: number, data: unknown = {}) =>
  new AxiosError('', '', undefined, null, { status, data } as AxiosResponse);
const noInternet = new AxiosError('Network Error');
const created = { data: { id: 'i1', title: 'Garbage', tracking_code: 'CP-1', guest_key: 'k' } };

describe('reports written without internet', () => {
  const create = vi.spyOn(issuesAPI, 'createIssue');

  beforeEach(() => {
    storage.clear();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, value),
      removeItem: (key: string) => storage.delete(key),
    });
    vi.stubGlobal('indexedDB', fakeDatabase());
    vi.stubGlobal('navigator', { onLine: true });
    create.mockReset();
  });

  it('keeps the report after a lost answer and sends it again with the same key', async () => {
    create.mockRejectedValueOnce(noInternet).mockResolvedValueOnce(created as never);
    const id = newReportId();
    expect(id).toMatch(/^[0-9a-f]{40}$/);
    expect(await sendOrKeep(id, report)).toBe('kept');
    expect(outboxStore.get().waiting).toHaveLength(1);

    await sendWaiting();
    expect(create.mock.calls.map(([, options]) => options?.submissionKey)).toEqual([id, id]);
    expect(outboxStore.get().waiting).toHaveLength(0);
    expect(outboxStore.get().sent[0].code).toBe('CP-1');
    expect(listGuestReports()[0].key).toBe('k');
  });

  it('does not try without internet', async () => {
    vi.stubGlobal('navigator', { onLine: false });
    expect(await sendOrKeep(newReportId(), report)).toBe('kept');
    await sendWaiting();
    expect(create).not.toHaveBeenCalled();
  });

  it('shows a refusal in the form and keeps nothing', async () => {
    create.mockRejectedValueOnce(answer(400));
    await expect(sendOrKeep(newReportId(), report)).rejects.toThrow();
    await sendWaiting();
    expect(outboxStore.get().waiting).toHaveLength(0);
  });

  it('sends the report of an account only for that account', async () => {
    session(1);
    create.mockRejectedValue(noInternet);
    await sendOrKeep(newReportId(), report);
    create.mockReset();
    for (const change of [clearSession, () => session(2)]) {
      change();
      await sendWaiting();
      expect(create).not.toHaveBeenCalled();
    }
    session(1);
    create.mockResolvedValueOnce({ data: { ...created.data, guest_key: undefined } } as never);
    await sendWaiting();
    expect(create.mock.calls[0][1]?.sendAs).toBe('account');
  });

  it('waits when the server is busy and stops when the server says no', async () => {
    create.mockRejectedValueOnce(noInternet);
    await sendOrKeep(newReportId(), report);
    for (const status of [401, 429, 500, 503]) {
      create.mockRejectedValueOnce(answer(status));
      await sendWaiting();
      expect(outboxStore.get().waiting[0].problem).toBe('');
    }
    create.mockRejectedValueOnce(answer(400, { detail: 'Too far away.' }));
    await sendWaiting();
    expect(outboxStore.get().waiting[0].problem).toBe('Too far away.');
    create.mockReset();
    await sendWaiting();
    expect(create).not.toHaveBeenCalled();
  });
});
