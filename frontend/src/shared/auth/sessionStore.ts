import { create } from 'zustand';
import type { Me, TokenResponse } from '@/shared/api/types';

type SessionStatus = 'unknown' | 'authenticated' | 'anonymous';

interface SessionState {
  status: SessionStatus;
  accessToken: string | null;
  expiresAt: number | null;
  mustChangePassword: boolean;
  user: Me | null;
  setTokens: (tokens: TokenResponse) => void;
  setUser: (user: Me) => void;
  clear: () => void;
}

export const useSessionStore = create<SessionState>()((set) => ({
  status: 'unknown',
  accessToken: null,
  expiresAt: null,
  mustChangePassword: false,
  user: null,
  setTokens: (tokens) => {
    set({
      accessToken: tokens.access_token,
      expiresAt: Date.now() + tokens.expires_in * 1000,
      mustChangePassword: tokens.must_change_password,
    });
  },
  setUser: (user) => {
    set({ user, status: 'authenticated', mustChangePassword: user.must_change_password });
  },
  clear: () => {
    set({
      status: 'anonymous',
      accessToken: null,
      expiresAt: null,
      mustChangePassword: false,
      user: null,
    });
  },
}));
