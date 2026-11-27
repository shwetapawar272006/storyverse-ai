import { useCallback, useEffect, useState } from 'react';
import { ApiError, api } from '../services/api';

/** Small helper hook: async loader with error + loading state. */
export function useAsync<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);

  const run = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await loader());
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 500));
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    void run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, loading, error, reload: run, setData };
}

/** App-wide AI health (demo banner). */
export function useAIHealth() {
  const [health, setHealth] = useState<Awaited<ReturnType<typeof api.aiHealth>> | null>(null);
  useEffect(() => {
    api
      .aiHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);
  return health;
}
