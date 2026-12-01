import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type {
  FeatureInfo,
  PlanRequest,
  PlanView,
  SubscriptionView,
} from '@/shared/auth/entitlements';

export type PlanInput = Omit<PlanView, 'key' | 'currency' | 'updated_at'>;
export type RequestFilter = PlanRequest['status'] | 'all';

const KEY = ['admin', 'billing'] as const;

const useInvalidate = () => {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: KEY }),
      queryClient.invalidateQueries({ queryKey: ['billing'] }),
    ]);
};

export const useFeatureCatalog = () =>
  useQuery({
    queryKey: [...KEY, 'features'],
    queryFn: async () => (await http.get<FeatureInfo[]>('/admin/billing/features')).data,
    staleTime: Infinity,
  });

export const useAdminPlans = () =>
  useQuery({
    queryKey: [...KEY, 'plans'],
    queryFn: async () => (await http.get<PlanView[]>('/admin/billing/plans')).data,
  });

export const useSavePlan = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({ key, isNew, plan }: { key: string; isNew: boolean; plan: PlanInput }) =>
      isNew
        ? (await http.post<PlanView>('/admin/billing/plans', { key, ...plan })).data
        : (await http.put<PlanView>(`/admin/billing/plans/${key}`, plan)).data,
    onSuccess: invalidate,
  });
};

export const usePlanRequests = (status: RequestFilter) =>
  useQuery({
    queryKey: [...KEY, 'requests', status],
    queryFn: async () =>
      (
        await http.get<PlanRequest[]>('/admin/billing/requests', {
          params: { status: status === 'all' ? undefined : status },
        })
      ).data,
  });

export const usePendingCount = () =>
  useQuery({
    queryKey: [...KEY, 'pending-count'],
    queryFn: async () =>
      (await http.get<{ pending: number }>('/admin/billing/requests/pending-count')).data.pending,
    refetchInterval: 60_000,
  });

export const useDecide = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      id,
      approve,
      note,
      durationDays,
    }: {
      id: string;
      approve: boolean;
      note: string;
      durationDays?: number;
    }) =>
      (
        await http.post<PlanRequest>(
          `/admin/billing/requests/${id}/${approve ? 'approve' : 'reject'}`,
          { note: note || null, duration_days: durationDays ?? null },
        )
      ).data,
    onSuccess: invalidate,
  });
};

export const useUserSubscription = (userId: string) =>
  useQuery({
    queryKey: [...KEY, 'user', userId],
    queryFn: async () => (await http.get<SubscriptionView>(`/admin/billing/users/${userId}`)).data,
  });

export const useSetUserSubscription = (userId: string) => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: {
      plan_key: string;
      expires_at: string | null;
      feature_overrides: Record<string, boolean>;
    }) => (await http.put<SubscriptionView>(`/admin/billing/users/${userId}`, body)).data,
    onSuccess: invalidate,
  });
};

export interface SettingView {
  key: string;
  value: unknown;
}

export const useBillingSettings = () =>
  useQuery({
    queryKey: [...KEY, 'settings'],
    queryFn: async () =>
      (await http.get<SettingView[]>('/admin/settings')).data.filter((s) =>
        s.key.startsWith('billing.'),
      ),
  });

export const useSaveSetting = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({ key, value }: { key: string; value: unknown }) =>
      (await http.put<SettingView>(`/admin/settings/${key}`, { value })).data,
    onSuccess: invalidate,
  });
};
