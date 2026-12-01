import { useMutation } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { TokenResponse } from '@/shared/api/types';
import { startSession } from '@/shared/auth/sessionApi';

interface Credentials {
  email: string;
  password: string;
}

interface PasswordChange {
  current_password: string;
  new_password: string;
}

export const useLogin = () =>
  useMutation({
    mutationFn: async (credentials: Credentials) =>
      startSession((await http.post<TokenResponse>('/auth/login', credentials)).data),
  });

export const useChangePassword = () =>
  useMutation({
    mutationFn: async (change: PasswordChange) =>
      startSession((await http.post<TokenResponse>('/auth/change-password', change)).data),
  });
