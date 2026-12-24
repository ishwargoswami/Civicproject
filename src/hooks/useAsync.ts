import { useCallback, useEffect, useRef, useState } from 'react';
import { getApiErrorMessage } from '../utils/apiError';

/**
 * Load data for a screen. Pass a memoised loader; a new loader reloads. Answers
 * that arrive late, after a newer request, are ignored.
 */
export function useAsync<T>(load: () => Promise<{ data: T }>, fallbackError = 'Could not load this.') {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const request = ++latest.current;
    setIsLoading(true);
    try {
      const response = await load();
      if (request !== latest.current) return;
      setData(response.data);
      setError('');
    } catch (cause) {
      if (request === latest.current) setError(getApiErrorMessage(cause, fallbackError));
    } finally {
      if (request === latest.current) setIsLoading(false);
    }
  }, [load, fallbackError]);

  useEffect(() => {
    void reload();
    const counter = latest;
    return () => {
      counter.current++;
    };
  }, [reload]);

  return { data, setData, error, isLoading, reload };
}
