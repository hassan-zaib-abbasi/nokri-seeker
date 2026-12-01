import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export const WORK_MODES = ['remote', 'hybrid', 'onsite'] as const;
export type WorkMode = (typeof WORK_MODES)[number] | 'unknown';

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string | null;
  work_mode: WorkMode;
  employment_type: string | null;
  description: string;
  url: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  posted_at: string | null;
  first_seen_at: string;
  skills: string[];
  tags: string[];
  sources: { source: string; external_id: string; url: string; fetched_at: string }[];
  private: boolean;
}

export interface Component {
  key: 'semantic' | 'skills' | 'role' | 'experience' | 'preferences';
  value: number | null;
  details: Record<string, unknown>;
}

export interface Match {
  score: number | null;
  components: Component[];
  semantic_method: string;
  analyzed: boolean;
  deal_breakers: string[];
  profile_version: number;
}

export interface JobState {
  saved: boolean;
  hidden: boolean;
  viewed_at: string | null;
}

export interface MatchedJob {
  job: Job;
  match: Match | null;
  state: JobState;
}

export interface FetchReport {
  source: string;
  fetched: number;
  error: string | null;
  cached: boolean;
}

export interface SearchResponse {
  items: MatchedJob[];
  reports: FetchReport[];
  profile_ready: boolean;
  semantic_pending: number;
}

export interface SearchInput {
  keywords: string;
  location: string | null;
  work_modes: WorkMode[];
  days: number;
  min_score: number;
  sort: 'score' | 'date';
  fetch: boolean;
}

export interface RequiredSkill {
  name: string;
  years: number | null;
}

export interface JobAnalysis {
  summary: string;
  seniority: string | null;
  min_years: number | null;
  must_have: RequiredSkill[];
  nice_to_have: RequiredSkill[];
  responsibilities: string[];
  red_flags: string[];
  verdict: 'apply' | 'consider' | 'skip';
  verdict_reasons: string[];
  talking_points: string[];
}

export const useSearch = () =>
  useMutation({
    mutationFn: async (input: SearchInput) =>
      (await http.post<SearchResponse>('/search', input)).data,
  });

export const useSaved = () =>
  useQuery({
    queryKey: ['jobs', 'saved'],
    queryFn: async () => (await http.get<MatchedJob[]>('/matches/saved')).data,
  });

export const useJobDetail = (jobId: string) =>
  useQuery({
    queryKey: ['jobs', 'detail', jobId],
    queryFn: async () =>
      (await http.get<{ item: MatchedJob; analysis: JobAnalysis | null }>(`/matches/${jobId}`))
        .data,
  });

export const useAnalyze = (jobId: string) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () =>
      (
        await http.post<{ analysis: JobAnalysis; match: Match; cached: boolean }>(
          `/matches/${jobId}/analysis`,
        )
      ).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['jobs', 'detail', jobId] }),
  });
};

export const useSetState = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      jobId,
      ...body
    }: {
      jobId: string;
      saved?: boolean;
      hidden?: boolean;
      viewed?: boolean;
    }) => (await http.put<JobState>(`/jobs/${jobId}/state`, body)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['jobs'] }),
  });
};

export const useImportText = () =>
  useMutation({
    mutationFn: async (input: { text: string; url: string | null }) =>
      (await http.post<Job>('/jobs/import/text', input)).data,
  });

export const useImportFile = () =>
  useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append('file', file);
      return (
        await http.post<{
          imported: number;
          job_ids: string[];
          errors: { row: number; error: string }[];
        }>('/jobs/import/file', form)
      ).data;
    },
  });
