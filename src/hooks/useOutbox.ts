import { useSyncExternalStore } from 'react';
import { sessionUserId } from '../services/apiClient';
import { useAppSelector } from '../store';
import { outboxStore } from '../utils/outbox';

/** What this person has waiting. Reports of somebody else on this phone are not shown. */
export function useOutbox() {
  const { waiting, sent } = useSyncExternalStore(
    outboxStore.subscribe,
    outboxStore.get,
    outboxStore.get,
  );
  // Draws again after signing in or out. The id itself comes from the session on
  // the phone, because without internet the account is not loaded.
  useAppSelector((state) => state.auth.user?.id);
  const userId = sessionUserId();
  return {
    sent,
    mine: waiting.filter((item) => item.ownerId === null || item.ownerId === userId),
    /** Written by somebody who is signed out now. */
    needsSignIn: userId === null && waiting.some((item) => item.ownerId !== null),
  };
}
