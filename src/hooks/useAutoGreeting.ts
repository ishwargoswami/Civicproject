import { useEffect } from 'react';

const GREETED_KEY = 'chatGreeted';
const DELAY_MS = 5000;

function wasGreeted(): boolean {
  try {
    return sessionStorage.getItem(GREETED_KEY) === 'yes';
  } catch {
    return false;
  }
}

/** One greeting per visit, whether the assistant or the visitor began. */
export function rememberGreeting(): void {
  try {
    sessionStorage.setItem(GREETED_KEY, 'yes');
  } catch {
    // Private mode: they may be greeted again after a reload.
  }
}

export function isBusy(element: Element | null): boolean {
  return !!element?.matches('input, textarea, select, [contenteditable="true"]');
}

/** Calls ``greet`` a few seconds after the page opens, never while someone types. */
export function useAutoGreeting(isAllowed: boolean, greet: () => void): void {
  useEffect(() => {
    if (!isAllowed || wasGreeted()) return;
    const timer = setInterval(() => {
      if (document.hidden || isBusy(document.activeElement)) return;
      clearInterval(timer);
      if (wasGreeted()) return;
      rememberGreeting();
      greet();
    }, DELAY_MS);
    return () => clearInterval(timer);
  }, [isAllowed, greet]);
}
