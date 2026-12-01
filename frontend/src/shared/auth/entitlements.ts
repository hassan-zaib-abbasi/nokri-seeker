import { useQuery } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { QuotaStatus } from '@/shared/ai/useMyAIUsage';
import { useSessionStore } from './sessionStore';

export interface PlanView {
  key: string;
  name: string;
  description: string;
  price: number;
  currency: string;
  duration_days: number;
  features: string[];
  daily_tokens: number | null;
  monthly_tokens: number | null;
  daily_cost_usd: number | null;
  monthly_cost_usd: number | null;
  highlights: string[];
  is_default: boolean;
  active: boolean;
  sort_order: number;
  updated_at: string;
}

export interface SubscriptionView {
  user_id: string;
  plan: PlanView;
  started_at: string | null;
  expires_at: string | null;
  expired: boolean;
  source: 'default' | 'request' | 'admin';
  feature_overrides: Record<string, boolean>;
  features: string[];
  unrestricted: boolean;
}

export interface FeatureInfo {
  key: string;
  name: string;
  description: string;
}

export interface PlanRequest {
  id: string;
  user_id: string;
  user_email: string | null;
  plan_key: string;
  plan_name: string;
  amount: number;
  currency: string;
  duration_days: number;
  payment_method: string;
  transaction_ref: string;
  note: string | null;
  proof_name: string;
  proof_mime: string;
  status: 'pending' | 'approved' | 'rejected' | 'cancelled';
  admin_note: string | null;
  decided_by: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface MyPlan {
  enforced: boolean;
  subscription: SubscriptionView;
  usage: QuotaStatus & { ai_enabled: boolean; plan_name: string | null };
  pending_request: PlanRequest | null;
  catalog: FeatureInfo[];
}

export const MY_PLAN_KEY = ['billing', 'me'] as const;

export const useMyPlan = () => {
  const authenticated = useSessionStore((s) => s.status === 'authenticated');
  const userId = useSessionStore((s) => s.user?.id ?? null);
  return useQuery({
    queryKey: [...MY_PLAN_KEY, userId],
    queryFn: async () => (await http.get<MyPlan>('/billing/me')).data,
    enabled: authenticated,
    staleTime: 60_000,
  });
};

export const grants = (
  plan: MyPlan | undefined,
  required?: string | readonly string[],
): boolean => {
  if (!required || (Array.isArray(required) && required.length === 0)) return true;
  if (!plan) return false;
  const { features, unrestricted } = plan.subscription;
  if (unrestricted) return true;
  const list: readonly string[] = typeof required === 'string' ? [required] : required;
  return list.some((f) => features.includes(f));
};

/** True when the user's plan (or an admin override) includes any of the given features. */
export const useFeature = (required?: string | readonly string[]): boolean =>
  grants(useMyPlan().data, required);
