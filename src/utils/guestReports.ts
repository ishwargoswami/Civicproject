/**
 * Reports filed without an account, remembered on this device.
 *
 * The key is the only proof that a guest wrote a report. The server keeps just a
 * hash of it, so a lost key cannot be recovered.
 */
export interface GuestReport {
  id: string;
  key: string;
  code: string;
  title: string;
}

const STORAGE_KEY = 'guestReports';

export function listGuestReports(): GuestReport[] {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
    return Array.isArray(stored) ? stored : [];
  } catch {
    return [];
  }
}

/** Returns false when the browser refuses storage (for example private mode). */
export function saveGuestReport(report: GuestReport): boolean {
  try {
    const others = listGuestReports().filter((item) => item.id !== report.id);
    localStorage.setItem(STORAGE_KEY, JSON.stringify([report, ...others]));
    return true;
  } catch {
    return false;
  }
}

export function removeGuestReport(id: string): void {
  const others = listGuestReports().filter((item) => item.id !== id);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(others));
}

/** The key for a request about one issue, so it is never sent anywhere else. */
export function guestKeyForUrl(url: string | undefined): string | undefined {
  const id = url?.match(/^\/issues\/([0-9a-f-]{36})\//i)?.[1];
  return id ? listGuestReports().find((item) => item.id === id)?.key : undefined;
}
