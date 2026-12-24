export const HIGH_ACCURACY_GEO_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 10000,
  maximumAge: 0,
};

export const COARSE_ACCURACY_THRESHOLD_M = 100;
export const LOCAL_MAP_ZOOM = 15;
export const ISSUE_CLUSTER_DEFAULT_ZOOM = 14;
export const FALLBACK_DEFAULT_CENTER: [number, number] = [23.0225, 72.5714];

export interface PinCoordinates {
  latitude: number | null;
  longitude: number | null;
}

export interface GeocodedAddressResult {
  address: string;
  area: string;
}

export interface ForwardGeocodeCandidate {
  latitude: number;
  longitude: number;
  displayName: string;
  area: string;
}

interface NominatimAddressParts {
  road?: string;
  pedestrian?: string;
  footway?: string;
  neighbourhood?: string;
  suburb?: string;
  residential?: string;
  quarter?: string;
  city_district?: string;
  town?: string;
  village?: string;
  city?: string;
  state_district?: string;
  state?: string;
}

interface NominatimReversePayload {
  display_name?: string;
  name?: string;
  address?: NominatimAddressParts;
}

interface NominatimSearchItem {
  lat?: string;
  lon?: string;
  display_name?: string;
  address?: NominatimAddressParts;
}

const RAW_COORDS_PATTERN = /^\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*$/;

export function isValidCoordinatePair(
  latitude: number | null | undefined,
  longitude: number | null | undefined,
): boolean {
  if (latitude === null || latitude === undefined || longitude === null || longitude === undefined) {
    return false;
  }
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    return false;
  }
  if (latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) {
    return false;
  }
  // Treat legacy (0, 0) sentinel as unset, while preserving real single-axis 0 coords.
  if (latitude === 0 && longitude === 0) {
    return false;
  }
  return true;
}

export function isCoarseAccuracy(accuracyM: number | null | undefined): boolean {
  return (
    accuracyM !== null &&
    accuracyM !== undefined &&
    Number.isFinite(accuracyM) &&
    accuracyM > COARSE_ACCURACY_THRESHOLD_M
  );
}

export function formatAccuracyLabel(accuracyM: number | null | undefined): string | null {
  if (
    accuracyM === null ||
    accuracyM === undefined ||
    !Number.isFinite(accuracyM) ||
    accuracyM < 0
  ) {
    return null;
  }
  return `Location accurate to ±${Math.round(accuracyM)}m`;
}

export function getGeolocationErrorMessage(
  error: { code?: number; message?: string } | null | undefined,
  context: 'report' | 'map' = 'report',
): string {
  const fallbackAction =
    context === 'map'
      ? 'or use Search above to jump to your area.'
      : 'or tap the map below to drop a pin manually.';

  switch (error?.code) {
    case 1:
      return `Location access was denied. Enable location permission in your browser settings and retry, ${fallbackAction}`;
    case 2:
      return `Your device could not determine a GPS fix right now. Check device location services and retry, ${fallbackAction}`;
    case 3:
      return `Location request timed out after 10 seconds. Retry for a GPS fix ${fallbackAction}`;
    default:
      return `GPS is unavailable in this browser or device. ${
        context === 'map'
          ? 'Use Search above to find an area or issue.'
          : 'Tap the map below to drop a pin manually.'
      }`;
  }
}

export function extractAreaFromAddressParts(parts?: NominatimAddressParts): string {
  if (!parts) return '';
  const areaCandidate =
    parts.neighbourhood ||
    parts.suburb ||
    parts.quarter ||
    parts.residential ||
    parts.city_district ||
    parts.village ||
    parts.town ||
    parts.city ||
    parts.state_district ||
    '';
  return areaCandidate.trim();
}

export function formatNominatimResult(
  payload: NominatimReversePayload | null | undefined,
): GeocodedAddressResult | null {
  if (!payload) return null;
  const parts = payload.address;
  const area = extractAreaFromAddressParts(parts);

  const street = parts?.road || parts?.pedestrian || parts?.footway || payload.name || '';
  const city = parts?.city || parts?.town || parts?.village || parts?.state_district || '';
  const compactParts = [street, area && area !== street ? area : '', city && city !== area ? city : '']
    .map((part) => part.trim())
    .filter(Boolean);

  const candidateAddress = (compactParts.join(', ') || payload.display_name || '').trim();
  if (!candidateAddress || RAW_COORDS_PATTERN.test(candidateAddress)) {
    return null;
  }

  return {
    address: candidateAddress.slice(0, 255),
    area: area.slice(0, 120),
  };
}

export async function reverseGeocodeNominatim(
  latitude: number,
  longitude: number,
  signal?: AbortSignal,
): Promise<GeocodedAddressResult | null> {
  if (!isValidCoordinatePair(latitude, longitude)) {
    return null;
  }
  const url = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(
    String(latitude),
  )}&lon=${encodeURIComponent(String(longitude))}&addressdetails=1`;

  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    });
    if (!response.ok) {
      return null;
    }
    const data = (await response.json()) as NominatimReversePayload;
    return formatNominatimResult(data);
  } catch {
    return null;
  }
}

export async function forwardGeocodeNominatim(
  query: string,
  signal?: AbortSignal,
): Promise<ForwardGeocodeCandidate[]> {
  const trimmed = query.trim();
  if (!trimmed) return [];

  const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=5&addressdetails=1&q=${encodeURIComponent(
    trimmed,
  )}`;

  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    });
    if (!response.ok) {
      return [];
    }
    const items = (await response.json()) as NominatimSearchItem[];
    if (!Array.isArray(items)) return [];

    return items
      .map((item) => {
        const latitude = Number(item.lat);
        const longitude = Number(item.lon);
        const displayName = (item.display_name || '').trim();
        if (!isValidCoordinatePair(latitude, longitude) || !displayName) {
          return null;
        }
        return {
          latitude,
          longitude,
          displayName,
          area: extractAreaFromAddressParts(item.address),
        };
      })
      .filter((entry): entry is ForwardGeocodeCandidate => entry !== null);
  } catch {
    return [];
  }
}

export function validateIssueLocationSubmission(location: {
  latitude: number | null;
  longitude: number | null;
  address?: string;
}): string | null {
  if (!isValidCoordinatePair(location.latitude, location.longitude)) {
    return 'Drop a pin so neighbours and officials can find this spot';
  }
  return null;
}

export function extractIssueCoordinates(issue: {
  coordinates?: { latitude: number; longitude: number } | null;
  latitude?: number | string | null;
  longitude?: number | string | null;
}): { latitude: number; longitude: number } | null {
  const lat = issue.coordinates?.latitude ?? issue.latitude ?? null;
  const lng = issue.coordinates?.longitude ?? issue.longitude ?? null;
  if (lat === null || lng === null) return null;
  // The API sends decimals as text, for example "23.022500".
  const latitude = Number(lat);
  const longitude = Number(lng);
  return isValidCoordinatePair(latitude, longitude) ? { latitude, longitude } : null;
}

export function filterPinnedItems<
  T extends {
    coordinates?: { latitude: number; longitude: number } | null;
    latitude?: number | string | null;
    longitude?: number | string | null;
  },
>(items?: T[] | null): Array<{ issue: T; latitude: number; longitude: number }> {
  if (!items || !Array.isArray(items)) {
    return [];
  }
  return items
    .map((issue) => {
      const coords = extractIssueCoordinates(issue);
      if (!coords) return null;
      return { issue, latitude: coords.latitude, longitude: coords.longitude };
    })
    .filter(
      (entry): entry is { issue: T; latitude: number; longitude: number } =>
        entry !== null,
    );
}

export function pickInitialMapViewport(
  issues: Array<{
    coordinates?: { latitude: number; longitude: number } | null;
    latitude?: number | string | null;
    longitude?: number | string | null;
  }>,
  userCoords?: { latitude: number | null; longitude: number | null } | null,
): { center: [number, number]; zoom: number; source: 'user' | 'issue' | 'fallback' } {
  if (userCoords && isValidCoordinatePair(userCoords.latitude, userCoords.longitude)) {
    return {
      center: [Number(userCoords.latitude), Number(userCoords.longitude)],
      zoom: LOCAL_MAP_ZOOM,
      source: 'user',
    };
  }

  for (const issue of issues) {
    const coords = extractIssueCoordinates(issue);
    if (coords) {
      return {
        center: [coords.latitude, coords.longitude],
        zoom: ISSUE_CLUSTER_DEFAULT_ZOOM,
        source: 'issue',
      };
    }
  }

  return {
    center: FALLBACK_DEFAULT_CENTER,
    zoom: 13,
    source: 'fallback',
  };
}
