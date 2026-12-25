import { afterEach, describe, expect, it, vi } from 'vitest';
import { toFormData } from '../services/realApi';
import { cameraErrorMessage, formatSpot, spotErrorMessage, type SpotPhoto, watchSpot } from './spotPhoto';

const photo: SpotPhoto = {
  file: new File(['x'], 'photo.jpg', { type: 'image/jpeg' }),
  spot: { latitude: 23.21561234, longitude: 72.6369, accuracy: 12.3 },
};

const named = (name: string) => Object.assign(new Error('x'), { name });

afterEach(() => vi.unstubAllGlobals());

describe('photos taken at the place', () => {
  it('are always sent with the position of the phone', () => {
    const form = toFormData({ note: '', photo });
    expect((form.get('photo') as File).name).toBe('photo.jpg');
    expect(form.get('photo_spot')).toBe('23.215612,72.636900,13');
    expect(form.has('note')).toBe(false);
    expect(toFormData({ photo: null }).has('photo_spot')).toBe(false);
  });

  it('never sound more exact than the phone is', () => {
    expect(formatSpot({ latitude: 1, longitude: 2, accuracy: 0.2 })).toBe('1.000000,2.000000,1');
  });

  it('explain what to do when the camera or location is blocked', () => {
    expect(cameraErrorMessage(named('NotAllowedError'))).toContain('Allow the camera');
    expect(cameraErrorMessage(named('NotFoundError'))).toContain('use your phone');
    expect(cameraErrorMessage(named('Other'))).toContain('Chrome or Safari');
    expect(spotErrorMessage({ code: 1 })).toContain('Allow location');
    expect(spotErrorMessage({ code: 3 })).toContain('GPS');
  });

  it('stop following the phone when the camera closes', () => {
    const clearWatch = vi.fn();
    vi.stubGlobal('navigator', { geolocation: { watchPosition: () => 7, clearWatch } });
    watchSpot(vi.fn(), vi.fn())();
    expect(clearWatch).toHaveBeenCalledWith(7);
  });
});
