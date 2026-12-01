import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page } from '@/shared/api/types';

export type GroupKey = 'date' | 'user_id' | 'feature' | 'model' | 'provider';

export interface UsageRow {
  keys: Partial<Record<GroupKey, string>>;
  requests: number;
  errors: number;
  cache_hits: number;
  input_tokens: number;
  output_tokens: number;
  cache_write_tokens: number;
  cache_read_tokens: number;
  cost_usd: number;
  avg_latency_ms: number;
  error_rate: number;
  user_email: string | null;
}

export interface UsageTotals {
  requests: number;
  errors: number;
  cache_hits: number;
  input_tokens: number;
  output_tokens: number;
  cache_write_tokens: number;
  cache_read_tokens: number;
  cost_usd: number;
  avg_latency_ms: number;
  error_rate: number;
}

export interface UsageReport {
  date_from: string;
  date_to: string;
  group_by: GroupKey[];
  rows: UsageRow[];
  totals: UsageTotals;
}

export interface UsageQuery {
  date_from: string;
  date_to: string;
  user_id?: string;
  feature?: string;
  model?: string;
}

export interface QuotaLimits {
  daily_tokens: number | null;
  monthly_tokens: number | null;
  daily_cost_usd: number | null;
  monthly_cost_usd: number | null;
  warn_ratio: number;
  disabled_features: string[];
}

export interface QuotaOverride {
  user_id: string;
  user_email: string | null;
  limits: QuotaLimits;
}

export interface RouteSettings {
  provider: string;
  model: string;
  max_tokens: number;
  effort: 'low' | 'medium' | 'high' | 'xhigh' | 'max' | null;
  fallbacks: boolean;
  enabled: boolean;
}

export interface ModelRoute {
  feature: string;
  description: string;
  tier: string;
  settings: RouteSettings;
  updated_at: string;
}

export interface Pricing {
  id: string;
  provider: string;
  model: string;
  input_per_mtok: number;
  output_per_mtok: number;
  cache_write_per_mtok: number;
  cache_read_per_mtok: number;
  effective_from: string;
}

export type PricingInput = Omit<Pricing, 'id' | 'effective_from'>;

export interface PromptTemplate {
  key: string;
  version: number;
  active: boolean;
  description: string;
  system: string;
  user: string;
  created_at: string;
}

export interface JobInfo {
  name: string;
  interval_setting: string;
  last_status: 'running' | 'succeeded' | 'failed' | null;
  last_started_at: string | null;
  last_error: string | null;
}

export interface JobRun {
  id: string;
  name: string;
  trigger: string;
  status: 'running' | 'succeeded' | 'failed';
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  error: string | null;
}

const get = async <T>(url: string, params?: object) => (await http.get<T>(url, { params })).data;

export const useUsageReport = (query: UsageQuery, groupBy: GroupKey[]) =>
  useQuery({
    queryKey: ['admin', 'ai-usage', 'summary', query, groupBy],
    queryFn: () =>
      get<UsageReport>('/admin/ai-usage/summary', { ...query, group_by: groupBy.join(',') }),
    placeholderData: keepPreviousData,
  });

export const useTopConsumers = (query: UsageQuery) =>
  useQuery({
    queryKey: ['admin', 'ai-usage', 'top', query],
    queryFn: () => get<UsageReport>('/admin/ai-usage/top-consumers', query),
    placeholderData: keepPreviousData,
  });

export const usageExportParams = (
  query: UsageQuery,
  groupBy: GroupKey[],
  format: 'csv' | 'pdf',
) => ({
  ...query,
  group_by: groupBy.join(','),
  format,
});

const useInvalidating = <TInput, TResult>(
  fn: (input: TInput) => Promise<TResult>,
  scope: string,
) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', scope] }),
  });
};

export const useDefaultQuota = () =>
  useQuery({
    queryKey: ['admin', 'quotas', 'default'],
    queryFn: () => get<QuotaLimits>('/admin/ai-quotas/default'),
  });

export const useQuotaOverrides = () =>
  useQuery({
    queryKey: ['admin', 'quotas', 'users'],
    queryFn: () => get<QuotaOverride[]>('/admin/ai-quotas/users'),
  });

export const useSaveDefaultQuota = () =>
  useInvalidating(
    async (limits: QuotaLimits) =>
      (await http.put<QuotaLimits>('/admin/ai-quotas/default', limits)).data,
    'quotas',
  );

export const useSaveUserQuota = () =>
  useInvalidating(
    async ({ userId, limits }: { userId: string; limits: QuotaLimits }) =>
      (await http.put<QuotaLimits>(`/admin/ai-quotas/users/${userId}`, limits)).data,
    'quotas',
  );

export const useClearUserQuota = () =>
  useInvalidating(async (userId: string) => {
    await http.delete(`/admin/ai-quotas/users/${userId}`);
  }, 'quotas');

export const useRoutes = () =>
  useQuery({
    queryKey: ['admin', 'ai', 'routes'],
    queryFn: () => get<ModelRoute[]>('/admin/ai/routes'),
  });

export const useProviders = () =>
  useQuery({
    queryKey: ['admin', 'ai', 'providers'],
    queryFn: () => get<string[]>('/admin/ai/providers'),
  });

export const useSaveRoute = () =>
  useInvalidating(
    async ({ feature, settings }: { feature: string; settings: RouteSettings }) =>
      (await http.put<ModelRoute>(`/admin/ai/routes/${feature}`, settings)).data,
    'ai',
  );

export const usePricing = () =>
  useQuery({
    queryKey: ['admin', 'ai', 'pricing'],
    queryFn: () => get<Pricing[]>('/admin/ai-pricing'),
  });

export const useSavePricing = () =>
  useInvalidating(
    async (input: PricingInput) => (await http.post<Pricing>('/admin/ai-pricing', input)).data,
    'ai',
  );

export const usePrompts = () =>
  useQuery({
    queryKey: ['admin', 'ai', 'prompts'],
    queryFn: () => get<PromptTemplate[]>('/admin/ai/prompts'),
  });

export const usePromptVersions = (key: string | null) =>
  useQuery({
    queryKey: ['admin', 'ai', 'prompts', key],
    queryFn: () => get<PromptTemplate[]>(`/admin/ai/prompts/${key ?? ''}/versions`),
    enabled: Boolean(key),
  });

export const useSavePrompt = () =>
  useInvalidating(
    async ({
      key,
      body,
    }: {
      key: string;
      body: Pick<PromptTemplate, 'description' | 'system' | 'user'>;
    }) => (await http.post<PromptTemplate>(`/admin/ai/prompts/${key}`, body)).data,
    'ai',
  );

export const useActivatePrompt = () =>
  useInvalidating(
    async ({ key, version }: { key: string; version: number }) =>
      (await http.post<PromptTemplate>(`/admin/ai/prompts/${key}/versions/${version}/activate`))
        .data,
    'ai',
  );

export const useTestAI = () =>
  useMutation({
    mutationFn: async (message: string) =>
      (
        await http.post<{ model: string; text: string; cost_usd: number }>('/admin/ai/test', {
          message,
        })
      ).data,
  });

export const useJobs = () =>
  useQuery({ queryKey: ['admin', 'jobs', 'list'], queryFn: () => get<JobInfo[]>('/admin/jobs') });

export const useJobRuns = (status: string | null, page: number) =>
  useQuery({
    queryKey: ['admin', 'jobs', 'runs', status, page],
    queryFn: () => get<Page<JobRun>>('/admin/jobs/runs', { status: status ?? undefined, page }),
    placeholderData: keepPreviousData,
  });

export const useRunJob = () =>
  useInvalidating(
    async (name: string) =>
      (await http.post<{ succeeded: boolean }>(`/admin/jobs/${name}/run`)).data,
    'jobs',
  );

export interface Credential {
  provider: string;
  source: 'database' | 'env' | 'none';
  masked_key: string | null;
  env_setting: string | null;
  updated_at: string | null;
  updated_by: string | null;
}

export interface ProviderModel {
  id: string;
  display_name: string;
}

export const useCredentials = () =>
  useQuery({
    queryKey: ['admin', 'ai-keys', 'list'],
    queryFn: () => get<Credential[]>('/admin/ai/credentials'),
  });

export const useProviderModels = (provider: string) =>
  useQuery({
    queryKey: ['admin', 'ai-keys', 'models', provider],
    queryFn: () => get<ProviderModel[]>(`/admin/ai/providers/${provider}/models`),
    staleTime: 10 * 60_000,
  });

export const useSaveCredential = () =>
  useInvalidating(
    async ({ provider, apiKey }: { provider: string; apiKey: string }) =>
      (await http.put<Credential>(`/admin/ai/credentials/${provider}`, { api_key: apiKey })).data,
    'ai-keys',
  );

export const useDeleteCredential = () =>
  useInvalidating(
    async (provider: string) =>
      (await http.delete<Credential>(`/admin/ai/credentials/${provider}`)).data,
    'ai-keys',
  );

export const useTestCredential = () =>
  useMutation({
    mutationFn: async (provider: string) =>
      (
        await http.post<{ ok: boolean; models: number; error: string | null }>(
          `/admin/ai/credentials/${provider}/test`,
        )
      ).data,
  });
