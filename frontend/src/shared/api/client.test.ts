import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from 'axios';
import { AxiosError } from 'axios';
import { beforeEach, describe, expect, it } from 'vitest';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { http } from './client';
import { ApiError } from './errors';

const respond = (config: InternalAxiosRequestConfig, status: number, data: unknown) => {
  const response = { config, status, data, statusText: '', headers: {} } as AxiosResponse;
  if (status >= 400) {
    throw new AxiosError('failed', String(status), config, null, response);
  }
  return Promise.resolve(response);
};

const installBackend = (refreshSucceeds: boolean) => {
  const calls = { refresh: 0 };
  const adapter: AxiosAdapter = (config) => {
    if (config.url === '/auth/refresh') {
      calls.refresh += 1;
      return refreshSucceeds
        ? respond(config, 200, {
            access_token: 'fresh',
            expires_in: 900,
            must_change_password: false,
          })
        : respond(config, 401, { error: { code: 'invalid_refresh_token', message: 'x' } });
    }
    const authorized = config.headers.Authorization === 'Bearer fresh';
    return authorized ? respond(config, 200, { ok: true }) : respond(config, 401, {});
  };
  http.defaults.adapter = adapter;
  return calls;
};

describe('api client token refresh', () => {
  beforeEach(() => {
    useSessionStore.setState({ accessToken: 'stale', status: 'authenticated' });
  });

  it('shares one refresh across concurrent 401s and retries both requests', async () => {
    const calls = installBackend(true);
    const [a, b] = await Promise.all([http.get('/a'), http.get('/b')]);
    expect(a.data).toEqual({ ok: true });
    expect(b.data).toEqual({ ok: true });
    expect(calls.refresh).toBe(1);
    expect(useSessionStore.getState().accessToken).toBe('fresh');
  });

  it('clears the session when refresh fails', async () => {
    installBackend(false);
    await expect(http.get('/a')).rejects.toBeInstanceOf(ApiError);
    expect(useSessionStore.getState().status).toBe('anonymous');
  });
});
