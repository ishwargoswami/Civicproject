import { useCallback } from 'react';
import { issuesAPI } from '../services/realApi';
import type { AreaParams } from '../types/issue';
import { useAreaChoice } from '../utils/myArea';
import { useAsync } from './useAsync';

const NOWHERE = { data: null };

/**
 * What the screens should be limited to. `params` is empty for the whole
 * country. Wait for `isReady`, or the country flashes up before the area.
 */
export function useLocalArea() {
  const { area, scope } = useAreaChoice();
  const isNear = scope === 'near' && area !== null;
  const latitude = area?.latitude;
  const longitude = area?.longitude;
  const load = useCallback(
    async () =>
      isNear && latitude !== undefined && longitude !== undefined
        ? await issuesAPI.getAround({ lat: latitude, lng: longitude })
        : NOWHERE,
    [isNear, latitude, longitude],
  );
  const { data, error, isLoading } = useAsync(load);

  const isReady = !isNear || (!isLoading && (data !== null || Boolean(error)));
  const radius = data?.radius ?? 25;
  const params: AreaParams =
    isNear && isReady ? { lat: latitude, lng: longitude, radius } : {};
  return { area, scope, isNear, isReady, radius, params, paramsKey: JSON.stringify(params) };
}
