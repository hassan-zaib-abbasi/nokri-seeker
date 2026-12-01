import { useEffect } from 'react';
import { refreshSession } from '@/shared/api/client';
import { env } from '@/shared/config/env';
import { useSessionStore } from './sessionStore';

/** Refreshes the access token shortly before it expires so requests rarely see a 401. */
export const useSessionKeepAlive = (): void => {
  const expiresAt = useSessionStore((state) => state.expiresAt);
  const clear = useSessionStore((state) => state.clear);

  useEffect(() => {
    if (!expiresAt) return;
    const delay = Math.max(expiresAt - Date.now() - env.tokenRefreshLeewaySeconds * 1000, 0);
    const timer = window.setTimeout(() => {
      refreshSession().catch(clear);
    }, delay);
    return () => {
      window.clearTimeout(timer);
    };
  }, [expiresAt, clear]);
};
