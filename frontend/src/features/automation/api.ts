import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page, PageQuery } from '@/shared/api/types';

export type ApplyMode = 'approve_first' | 'auto_submit';
export type RunStatus =
  'queued' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'cancelled';
export type ItemDecision =
  'pending' | 'approved' | 'applied' | 'skipped' | 'rejected' | 'needs_input' | 'error';
export type Relocation = 'based_here' | 'open' | 'not_open';

export interface ScreenerAnswers {
  years_experience: number | null;
  current_salary: string | null;
  expected_salary: string | null;
  notice_period: string | null;
  phone: string | null;
  night_shift_ok: boolean;
  onsite_ok: boolean;
  relocation: Relocation;
  cover_letter: string | null;
  extra: Record<string, string>;
}

export interface RuleInput {
  name: string;
  enabled: boolean;
  priority: number;
  keywords: string[];
  skip_keywords: string[];
  location: string;
  radius_km: number;
  cv_document_id: string | null;
  salary_floor: number | null;
  max_per_day: number;
  apply_mode: ApplyMode;
  answers: ScreenerAnswers;
}

export interface Rule extends RuleInput {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface RunItem {
  id: string;
  rule_id: string;
  rule_name: string;
  external_id: string;
  title: string;
  company: string;
  location: string | null;
  url: string;
  salary: string | null;
  easy_apply: boolean;
  decision: ItemDecision;
  reason: string | null;
  questions: string[];
  cv_document_id: string | null;
  application_id: string | null;
  updated_at: string;
}

export interface Run {
  id: string;
  status: RunStatus;
  trigger: string;
  dry_run: boolean;
  rule_ids: string[];
  stats: Record<string, number>;
  items: RunItem[];
  log: string[];
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface AutomationSettings {
  cdp_url: string;
  daily_cap: number;
  applied_today: number;
  updated_at: string | null;
}

export const ACTIVE_STATUSES: RunStatus[] = ['queued', 'running'];

export const defaultAnswers = (): ScreenerAnswers => ({
  years_experience: null,
  current_salary: null,
  expected_salary: null,
  notice_period: null,
  phone: null,
  night_shift_ok: true,
  onsite_ok: true,
  relocation: 'based_here',
  cover_letter: null,
  extra: {},
});

const keys = {
  all: ['automation'] as const,
  rules: ['automation', 'rules'] as const,
  settings: ['automation', 'settings'] as const,
  runs: (query: PageQuery) => ['automation', 'runs', query] as const,
  run: (id: string) => ['automation', 'run', id] as const,
};

const useAutomationMutation = <TInput, TResult>(fn: (input: TInput) => Promise<TResult>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: keys.all });
      void queryClient.invalidateQueries({ queryKey: ['applications'] });
    },
  });
};

export const useRules = () =>
  useQuery({
    queryKey: keys.rules,
    queryFn: async () => (await http.get<Rule[]>('/automation/rules')).data,
  });

export const useSaveRule = () =>
  useAutomationMutation(async ({ id, input }: { id?: string; input: RuleInput }) =>
    id
      ? (await http.put<Rule>(`/automation/rules/${id}`, input)).data
      : (await http.post<Rule>('/automation/rules', input)).data,
  );

export const useDeleteRule = () =>
  useAutomationMutation(async (id: string) => {
    await http.delete(`/automation/rules/${id}`);
  });

export const useAutomationSettings = () =>
  useQuery({
    queryKey: keys.settings,
    queryFn: async () => (await http.get<AutomationSettings>('/automation/settings')).data,
  });

export const useSaveSettings = () =>
  useAutomationMutation(
    async (input: { cdp_url: string; daily_cap: number }) =>
      (await http.put<AutomationSettings>('/automation/settings', input)).data,
  );

export const useRuns = (query: PageQuery) =>
  useQuery({
    queryKey: keys.runs(query),
    queryFn: async () => (await http.get<Page<Run>>('/automation/runs', { params: query })).data,
    refetchInterval: (q) =>
      q.state.data?.items.some((r) => ACTIVE_STATUSES.includes(r.status)) ? 3000 : false,
  });

export const useRun = (id: string | null) =>
  useQuery({
    queryKey: keys.run(id ?? ''),
    queryFn: async () => (await http.get<Run>(`/automation/runs/${id}`)).data,
    enabled: !!id,
    refetchInterval: (q) =>
      q.state.data && ACTIVE_STATUSES.includes(q.state.data.status) ? 2000 : false,
  });

export const useStartRun = () =>
  useAutomationMutation(
    async (input: { rule_ids?: string[]; dry_run: boolean }) =>
      (await http.post<Run>('/automation/runs', input)).data,
  );

export const useDecide = () =>
  useAutomationMutation(
    async ({ id, approve, reject }: { id: string; approve: string[]; reject: string[] }) =>
      (await http.post<Run>(`/automation/runs/${id}/decisions`, { approve, reject })).data,
  );

export const useCancelRun = () =>
  useAutomationMutation(
    async (id: string) => (await http.post<Run>(`/automation/runs/${id}/cancel`)).data,
  );
