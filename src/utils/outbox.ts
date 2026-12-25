import { isAxiosError } from 'axios';
import { sessionUserId } from '../services/apiClient';
import { issuesAPI, type NewIssue } from '../services/realApi';
import type { CreatedIssue } from '../types/issue';
import { getApiErrorMessage } from './apiError';
import { saveGuestReport } from './guestReports';

/**
 * Reports written without internet. They stay on this phone, with their photos,
 * until the server has them. The id doubles as a one-time key: when an answer gets
 * lost and the phone sends again, the server recognises the report.
 */
export interface WaitingReport {
  id: string;
  /** Who wrote it. Null is a guest. Never sent in somebody else's name. */
  ownerId: number | null;
  savedAt: number;
  report: NewIssue;
  /** Why the server refused it. Then it waits for the person, not for internet. */
  problem: string;
}

export interface SentReport {
  id: string;
  /** What it was called while it waited. */
  waitingId: string;
  title: string;
  code: string;
}

interface Outbox {
  waiting: WaitingReport[];
  /** Sent since the app was opened, so the person learns about it. */
  sent: SentReport[];
}

const FORM_TIMEOUT_MS = 45_000;
const BACKGROUND_TIMEOUT_MS = 5 * 60_000;
const STORE = 'reports';

export function newReportId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(20));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

async function inStore<T>(
  mode: IDBTransactionMode,
  act: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const db = await new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open('theek-hua', 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: 'id' });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = db.transaction(STORE, mode);
      const request = act(transaction.objectStore(STORE));
      transaction.oncomplete = () => resolve(request.result);
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    db.close();
  }
}

let state: Outbox = { waiting: [], sent: [] };
const listeners = new Set<() => void>();

function update(change: Partial<Outbox>) {
  state = { ...state, ...change };
  listeners.forEach((listener) => listener());
}

/** For useSyncExternalStore. */
export const outboxStore = {
  get: () => state,
  subscribe: (listener: () => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};

export async function loadWaiting(): Promise<WaitingReport[]> {
  try {
    const waiting = await inStore<WaitingReport[]>('readonly', (store) => store.getAll());
    update({ waiting: waiting.sort((a, b) => a.savedAt - b.savedAt) });
  } catch {
    // This browser stores nothing (private mode), so nothing can be waiting.
  }
  return state.waiting;
}

export const getWaiting = (id: string) =>
  inStore<WaitingReport | undefined>('readonly', (store) => store.get(id));

async function put(item: WaitingReport) {
  await inStore('readwrite', (store) => store.put(item));
  await loadWaiting();
}

export async function removeWaiting(id: string) {
  await inStore('readwrite', (store) => store.delete(id));
  await loadWaiting();
}

export function dismissSent(id: string) {
  update({ sent: state.sent.filter((report) => report.id !== id) });
}

/** The report did not arrive, or we cannot know. Trying again is safe and may help. */
export function isUnreachable(error: unknown): boolean {
  if (!isAxiosError(error)) return false;
  return !error.response || [502, 503, 504].includes(error.response.status);
}

/** Not about this report: too many at once, a fault, or the session has ended. */
const isForLater = (error: unknown) => {
  const status = isAxiosError(error) ? (error.response?.status ?? 0) : 0;
  return status === 401 || status === 429 || status >= 500;
};

export const maySend = (item: WaitingReport, userId: number | null) =>
  !item.problem && (item.ownerId === null || item.ownerId === userId);

async function send(
  { id, report }: Pick<WaitingReport, 'id' | 'report'>,
  sendAs: 'guest' | 'account' | undefined,
  timeout: number,
): Promise<{ issue: CreatedIssue; isSaved: boolean }> {
  const { data } = await issuesAPI.createIssue(report, {
    submissionKey: id,
    sendAs,
    timeout,
  });
  const isSaved =
    !data.guest_key ||
    saveGuestReport({
      id: data.id,
      key: data.guest_key,
      code: data.tracking_code,
      title: data.title,
    });
  return { issue: data, isSaved };
}

/** Sends a report from the form, or keeps it on the phone when there is no internet. */
export async function sendOrKeep(
  id: string,
  report: NewIssue,
): Promise<{ issue: CreatedIssue; isSaved: boolean } | 'kept'> {
  const item = { id, ownerId: sessionUserId(), report };
  try {
    if (navigator.onLine) {
      const result = await send(item, undefined, FORM_TIMEOUT_MS);
      await removeWaiting(id).catch(() => undefined);
      return result;
    }
  } catch (error) {
    if (!isUnreachable(error)) throw error;
  }
  await put({ ...item, savedAt: Date.now(), problem: '' });
  // Ask the browser not to clear it when the phone runs low on space.
  void navigator.storage?.persist?.().catch(() => undefined);
  return 'kept';
}

async function sendAll() {
  for (const item of await loadWaiting()) {
    if (!maySend(item, sessionUserId())) continue;
    try {
      const { issue } = await send(
        item,
        item.ownerId === null ? 'guest' : 'account',
        BACKGROUND_TIMEOUT_MS,
      );
      await removeWaiting(item.id);
      update({
        sent: [
          ...state.sent,
          { id: issue.id, waitingId: item.id, title: issue.title, code: issue.tracking_code },
        ],
      });
    } catch (error) {
      if (isUnreachable(error) || isForLater(error)) return;
      await put({ ...item, problem: getApiErrorMessage(error, 'The report was not accepted.') });
    }
  }
}

let isSending = false;

/** Safe to call at any time and from several tabs: only one of them sends. */
export async function sendWaiting(): Promise<void> {
  if (isSending || !navigator.onLine) return;
  isSending = true;
  try {
    if (navigator.locks) {
      await navigator.locks.request('send-reports', { ifAvailable: true }, async (lock) => {
        if (lock) await sendAll();
      });
    } else {
      await sendAll();
    }
  } finally {
    isSending = false;
  }
}
