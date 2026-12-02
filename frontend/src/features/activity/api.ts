import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page } from '@/shared/api/types';
import type { EmailMessage } from '@/features/email/api';

export type Category = 'application' | 'email' | 'auto_apply' | 'agent' | 'access' | 'settings';
export type Source = 'app' | 'assistant' | 'mcp' | 'auto-apply';

export interface ActivityEntry {
  id: string;
  action: string;
  target_type: string;
  target_id: string | null;
  changes: Record<string, unknown> & { source?: Source };
  created_at: string;
}

export interface ActivityQuery {
  page: number;
  category: Category | null;
  source: Source | null;
}

export const PAGE_SIZE = 25;

export const useActivity = ({ page, category, source }: ActivityQuery) =>
  useQuery({
    queryKey: ['activity', page, category, source],
    queryFn: async () =>
      (
        await http.get<Page<ActivityEntry>>('/activity', {
          params: {
            page,
            page_size: PAGE_SIZE,
            category: category ?? undefined,
            source: source ?? undefined,
          },
        })
      ).data,
    placeholderData: keepPreviousData,
    refetchInterval: 30_000,
  });

export const useAllEmails = () =>
  useQuery({
    queryKey: ['email', 'messages', 'all'],
    queryFn: async () => (await http.get<EmailMessage[]>('/email/messages')).data,
    refetchInterval: 60_000,
  });
