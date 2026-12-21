import { describe, expect, it, vi, afterEach } from 'vitest';
import {
  HIGH_ACCURACY_GEO_OPTIONS,
  extractIssueCoordinates,
  formatAccuracyLabel,
  formatNominatimResult,
  getGeolocationErrorMessage,
  isCoarseAccuracy,
  isValidCoordinatePair,
  pickInitialMapViewport,
  reverseGeocodeNominatim,
  validateIssueLocationSubmission,
} from './location';

describe('location utilities', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('uses strict high-accuracy geolocation options', () => {
    expect(HIGH_ACCURACY_GEO_OPTIONS).toEqual({
      enableHighAccuracy: true,
      timeout: 10000,
      maximumAge: 0,
    });
  });

  it('formats accuracy and flags coarse fixes above 100m', () => {
    expect(formatAccuracyLabel(12.4)).toBe('Location accurate to ±12m');
    expect(formatAccuracyLabel(null)).toBeNull();
    expect(isCoarseAccuracy(99)).toBe(false);
    expect(isCoarseAccuracy(100)).toBe(false);
    expect(isCoarseAccuracy(150)).toBe(true);
  });

  it('returns distinct human error messages per geolocation error code', () => {
    const denied = getGeolocationErrorMessage({ code: 1 });
    const unavailable = getGeolocationErrorMessage({ code: 2 });
    const timeout = getGeolocationErrorMessage({ code: 3 });

    expect(denied).toContain('denied');
    expect(denied).toContain('retry');
    expect(unavailable).toContain('GPS fix');
    expect(timeout).toContain('timed out');
    expect(new Set([denied, unavailable, timeout]).size).toBe(3);
  });

  it('treats exact (0,0) as invalid while keeping valid single-axis 0 coordinates', () => {
    expect(isValidCoordinatePair(null, null)).toBe(false);
    expect(isValidCoordinatePair(0, 0)).toBe(false);
    expect(isValidCoordinatePair(0, 72.5)).toBe(true);
    expect(isValidCoordinatePair(23.2, 0)).toBe(true);
    expect(isValidCoordinatePair(95, 72.5)).toBe(false);
  });

  it('never drops valid single-axis zero coordinates when extracting issue coordinates', () => {
    expect(
      extractIssueCoordinates({
        coordinates: { latitude: 0, longitude: 72.5 },
      }),
    ).toEqual({ latitude: 0, longitude: 72.5 });
    expect(
      extractIssueCoordinates({
        coordinates: { latitude: 23.2, longitude: 0 },
      }),
    ).toEqual({ latitude: 23.2, longitude: 0 });
    expect(
      extractIssueCoordinates({
        coordinates: { latitude: 0, longitude: 0 },
      }),
    ).toBeNull();
  });

  it('parses Nominatim address and area and never falls back to raw coordinates', () => {
    expect(
      formatNominatimResult({
        address: {
          road: 'CG Road',
          suburb: 'Navrangpura',
          city: 'Ahmedabad',
        },
      }),
    ).toEqual({
      address: 'CG Road, Navrangpura, Ahmedabad',
      area: 'Navrangpura',
    });

    expect(
      formatNominatimResult({
        display_name: '23.0225, 72.5714',
      }),
    ).toBeNull();
  });

  it('reverseGeocodeNominatim returns null non-blockingly when fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Network down')));
    const res = await reverseGeocodeNominatim(23.0225, 72.5714);
    expect(res).toBeNull();
  });

  it('blocks submission with human message when typed address has no confirmed pin', () => {
    expect(
      validateIssueLocationSubmission({
        latitude: null,
        longitude: null,
        address: 'CG Road near Municipal Market',
      }),
    ).toBe('Drop a pin so neighbours and officials can find this spot');

    expect(
      validateIssueLocationSubmission({
        latitude: 23.0225,
        longitude: 72.5714,
        address: '',
      }),
    ).toBeNull();
  });

  it('picks local map viewport from user GPS or first real issue instead of India zoom 5', () => {
    const withUser = pickInitialMapViewport(
      [{ coordinates: { latitude: 23.02, longitude: 72.57 } }],
      { latitude: 19.076, longitude: 72.8777 },
    );
    expect(withUser).toEqual({
      center: [19.076, 72.8777],
      zoom: 15,
      source: 'user',
    });

    const withIssue = pickInitialMapViewport([
      { latitude: null, longitude: null },
      { coordinates: { latitude: 23.0225, longitude: 72.5714 } },
    ]);
    expect(withIssue).toEqual({
      center: [23.0225, 72.5714],
      zoom: 14,
      source: 'issue',
    });
  });
});
