import { http, refreshSession } from '@/shared/api/client';
import type { Me, TokenResponse } from '@/shared/api/types';
import { useSessionStore } from './sessionStore';

export const fetchMe = async (): Promise<Me> => (await http.get<Me>('/users/me')).data;

export const startSession = async (tokens: TokenResponse): Promise<Me> => {
  useSessionStore.getState().setTokens(tokens);
  const me = await fetchMe();
  useSessionStore.getState().setUser(me);
  return me;
};

export const restoreSession = async (): Promise<void> => {
  try {
    await startSession(await refreshSession());
  } catch {
    useSessionStore.getState().clear();
  }
};

export const endSession = async (): Promise<void> => {
  try {
    await http.post('/auth/logout');
  } finally {
    useSessionStore.getState().clear();
  }
};
