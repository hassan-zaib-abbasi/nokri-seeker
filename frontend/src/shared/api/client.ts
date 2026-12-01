import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { env } from '@/shared/config/env';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { toApiError } from './errors';
import type { TokenResponse } from './types';

const AUTH_ENDPOINTS_WITHOUT_RETRY = ['/auth/login', '/auth/refresh', '/auth/logout'];

export const http = axios.create({ baseURL: env.apiBaseUrl, withCredentials: true });

let refreshInFlight: Promise<TokenResponse> | null = null;

/** Single-flight refresh: concurrent 401s share one refresh request. */
export const refreshSession = (): Promise<TokenResponse> => {
  refreshInFlight ??= http
    .post<TokenResponse>('/auth/refresh')
    .then(({ data }) => {
      useSessionStore.getState().setTokens(data);
      return data;
    })
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
};

http.interceptors.request.use((config) => {
  const token = useSessionStore.getState().accessToken;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

http.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as RetriableConfig | undefined;
  const isAuthCall = AUTH_ENDPOINTS_WITHOUT_RETRY.some((path) => config?.url?.endsWith(path));
  if (error.response?.status === 401 && config && !config._retried && !isAuthCall) {
    config._retried = true;
    try {
      await refreshSession();
      return await http(config);
    } catch (refreshError) {
      useSessionStore.getState().clear();
      throw toApiError(refreshError);
    }
  }
  if (error.response?.data instanceof Blob && error.response.data.type.includes('json')) {
    try {
      error.response.data = JSON.parse(await error.response.data.text()) as unknown;
    } catch {
      // keep the original body when it is not valid JSON
    }
  }
  throw toApiError(error);
});
