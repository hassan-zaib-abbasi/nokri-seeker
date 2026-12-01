import { useMutation } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Me } from '@/shared/api/types';
import { useSessionStore } from '@/shared/auth/sessionStore';

export const useUpdateProfile = () =>
  useMutation({
    mutationFn: async (fullName: string) =>
      (await http.patch<Me>('/users/me', { full_name: fullName })).data,
    onSuccess: (me) => {
      useSessionStore.getState().setUser(me);
    },
  });
