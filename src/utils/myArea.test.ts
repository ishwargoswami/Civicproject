import { beforeEach, describe, expect, it, vi } from 'vitest';

const stored = new Map<string, string>();

describe('my area', () => {
  beforeEach(() => {
    stored.clear();
    vi.resetModules();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => stored.get(key) ?? null,
      setItem: (key: string, value: string) => void stored.set(key, value),
    });
  });

  it('remembers a rounded point, never the exact spot', async () => {
    const { getAreaChoice, setMyArea } = await import('./myArea');
    setMyArea({ name: 'Mandvi, Kutch', latitude: 22.833456, longitude: 69.354321 });
    expect(getAreaChoice()).toEqual({
      scope: 'near',
      area: { name: 'Mandvi, Kutch', latitude: 22.83, longitude: 69.35 },
    });
    expect(stored.get('myArea')).not.toContain('22.8334');
  });

  it('keeps the area while the whole country is shown, also after a reload', async () => {
    const first = await import('./myArea');
    first.setMyArea({ name: 'Mandvi', latitude: 22.83, longitude: 69.35 });
    first.setAreaScope('all');
    vi.resetModules();
    const second = await import('./myArea');
    expect(second.getAreaChoice().scope).toBe('all');
    expect(second.getAreaChoice().area?.name).toBe('Mandvi');
  });

  it('tells towns with the same name apart', async () => {
    const { shortPlaceName } = await import('./myArea');
    expect(shortPlaceName('Mandvi, Mandvi Taluka, Kachchh, Gujarat')).toBe('Mandvi, Kachchh');
    expect(shortPlaceName('Mandvi, Mandvi Taluka, Surat, Gujarat')).toBe('Mandvi, Surat');
    expect(shortPlaceName('Bhuj')).toBe('Bhuj');
  });

  it('ignores damaged storage', async () => {
    stored.set('myArea', '{"scope":"near","area":{"latitude":"x"}}');
    const { getAreaChoice } = await import('./myArea');
    expect(getAreaChoice().area).toBeNull();
  });
});
