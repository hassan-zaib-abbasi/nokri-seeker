import { useQuery } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { QuotaStatus } from '@/shared/ai/useMyAIUsage';
import type { ApplicationStatus, Reminder } from '@/features/applications';

export interface ActivityItem {
  application_id: string;
  job_title: string;
  company: string;
  at: string;
  kind: string;
  status: ApplicationStatus | null;
  note: string | null;
}

export interface TopMatch {
  job_id: string;
  score: number;
  title: string;
  company: string;
  location: string | null;
  missing_skills: string[];
}

export interface DashboardData {
  applications_by_status: Partial<Record<ApplicationStatus, number>>;
  recent_activity: ActivityItem[];
  upcoming_reminders: Reminder[];
  new_matches: number;
  top_matches: TopMatch[];
  match_threshold: number;
  profile_completeness: number;
  skill_gaps: { skill: string; jobs: number }[];
  documents: number;
  ai_usage: QuotaStatus;
}

export const useDashboard = () =>
  useQuery({
    queryKey: ['dashboard'],
    queryFn: async () => (await http.get<DashboardData>('/dashboard')).data,
  });
