import { useQuery } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export interface PeriodUsage {
  period: 'day' | 'month';
  period_key: string;
  tokens: number;
  cost_usd: number;
  requests: number;
  token_limit: number | null;
  cost_limit_usd: number | null;
}

export interface QuotaStatus {
  allowed: boolean;
  warning: boolean;
  warn_ratio: number;
  periods: PeriodUsage[];
  disabled_features: string[];
}

export const usageRatio = (period: PeriodUsage): number =>
  Math.max(
    period.token_limit ? period.tokens / period.token_limit : 0,
    period.cost_limit_usd ? period.cost_usd / period.cost_limit_usd : 0,
  );

export const useMyAIUsage = () =>
  useQuery({
    queryKey: ['ai-usage', 'me'],
    queryFn: async () => (await http.get<QuotaStatus>('/ai-usage/me')).data,
  });
