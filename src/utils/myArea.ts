/**
 * The place this person cares about, remembered on this device only.
 *
 * Kept as a point, not a name: there is a Mandvi in Kutch and one in Surat
 * district. Rounded to about a kilometre, so no exact home address is stored.
 */
import { useSyncExternalStore } from 'react';

export interface MyArea {
  name: string;
  latitude: number;
  longitude: number;
}

export interface AreaChoice {
  area: MyArea | null;
  /** "all" shows the whole country, and still remembers the area. */
  scope: 'near' | 'all';
}

const STORAGE_KEY = 'myArea';
const NOTHING: AreaChoice = { area: null, scope: 'near' };

const roundPoint = (value: number) => Math.round(value * 100) / 100;

function read(): AreaChoice {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
    if (!saved || (saved.scope !== 'near' && saved.scope !== 'all')) return NOTHING;
    const { area, scope } = saved as AreaChoice;
    const isUsable = area && Number.isFinite(area.latitude) && Number.isFinite(area.longitude);
    return { area: isUsable ? area : null, scope };
  } catch {
    return NOTHING;
  }
}

let current: AreaChoice | null = null;
const listeners = new Set<() => void>();

export function getAreaChoice(): AreaChoice {
  return (current ??= read());
}

function save(next: AreaChoice): void {
  current = next;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Private mode: the choice lasts until the page is closed.
  }
  listeners.forEach((notify) => notify());
}

/** "Mandvi, Mandvi Taluka, Kachchh, Gujarat" becomes "Mandvi, Kachchh". */
export function shortPlaceName(fullName: string): string {
  const [town, ...rest] = fullName.split(',').map((part) => part.trim());
  const district = rest.find((part) => !part.toLowerCase().includes(town.toLowerCase()));
  return district ? `${town}, ${district}` : town;
}

export function setMyArea(area: MyArea): void {
  save({
    scope: 'near',
    area: {
      name: area.name,
      latitude: roundPoint(area.latitude),
      longitude: roundPoint(area.longitude),
    },
  });
}

export function setAreaScope(scope: AreaChoice['scope']): void {
  save({ ...getAreaChoice(), scope });
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useAreaChoice(): AreaChoice {
  return useSyncExternalStore(subscribe, getAreaChoice, () => NOTHING);
}
