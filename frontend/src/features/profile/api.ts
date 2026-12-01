import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export const PROFICIENCIES = ['beginner', 'intermediate', 'advanced', 'expert'] as const;
export const SENIORITIES = [
  'intern',
  'junior',
  'mid',
  'senior',
  'lead',
  'principal',
  'manager',
  'executive',
] as const;
export const SKILL_CATEGORIES = [
  'language',
  'framework',
  'database',
  'cloud',
  'tool',
  'practice',
  'domain',
  'soft',
  'other',
] as const;
export const WORK_MODES = ['remote', 'hybrid', 'onsite'] as const;
export const COMPANY_SIZES = ['startup', 'small', 'medium', 'large', 'enterprise'] as const;

export type Proficiency = (typeof PROFICIENCIES)[number];
export type Seniority = (typeof SENIORITIES)[number];
export type SkillCategory = (typeof SKILL_CATEGORIES)[number];

export interface Skill {
  name: string;
  category: SkillCategory;
  proficiency: Proficiency | null;
  years: number | null;
  evidence: string | null;
}

export interface Experience {
  id: string;
  title: string;
  company: string;
  location: string | null;
  employment_type: string | null;
  start: string | null;
  end: string | null;
  current: boolean;
  summary: string | null;
  achievements: string[];
  technologies: string[];
}

export interface Education {
  id: string;
  degree: string;
  field: string | null;
  institution: string;
  start: string | null;
  end: string | null;
  grade: string | null;
}

export interface Certification {
  id: string;
  name: string;
  issuer: string | null;
  year: string | null;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  role: string | null;
  technologies: string[];
  url: string | null;
  highlights: string[];
}

export interface ProfileContent {
  full_name: string;
  headline: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  links: { label: string; url: string }[];
  summary: string | null;
  seniority: Seniority | null;
  total_experience_years: number | null;
  relevant_experience_years: number | null;
  roles: string[];
  domains: string[];
  tech_stack: string[];
  skills: Skill[];
  experience: Experience[];
  education: Education[];
  certifications: Certification[];
  projects: Project[];
  achievements: string[];
  languages: { name: string; level: string | null }[];
}

export interface Preferences {
  target_roles: string[];
  seniority: Seniority[];
  work_modes: (typeof WORK_MODES)[number][];
  locations: string[];
  open_to_relocation: boolean;
  salary_min_pkr: number | null;
  salary_max_pkr: number | null;
  salary_min_usd: number | null;
  salary_max_usd: number | null;
  preferred_timezone: string | null;
  timezone_overlap_hours: number | null;
  notice_period_weeks: number | null;
  company_sizes: (typeof COMPANY_SIZES)[number][];
  industries: string[];
  deal_breakers: string[];
}

export interface ProfileVersion {
  id: string;
  version: number;
  is_current: boolean;
  source: string;
  source_document_id: string | null;
  content: ProfileContent;
  created_at: string;
}

export interface VersionSummary {
  version: number;
  is_current: boolean;
  source: string | null;
  created_at: string;
}

export interface ProfileDraft {
  content: ProfileContent;
  source_document_id: string;
}

export interface Completeness {
  score: number;
  missing: string[];
}

export const emptyProfile = (): ProfileContent => ({
  full_name: '',
  headline: null,
  email: null,
  phone: null,
  location: null,
  links: [],
  summary: null,
  seniority: null,
  total_experience_years: null,
  relevant_experience_years: null,
  roles: [],
  domains: [],
  tech_stack: [],
  skills: [],
  experience: [],
  education: [],
  certifications: [],
  projects: [],
  achievements: [],
  languages: [],
});

export const emptyPreferences = (): Preferences => ({
  target_roles: [],
  seniority: [],
  work_modes: [],
  locations: [],
  open_to_relocation: false,
  salary_min_pkr: null,
  salary_max_pkr: null,
  salary_min_usd: null,
  salary_max_usd: null,
  preferred_timezone: null,
  timezone_overlap_hours: null,
  notice_period_weeks: null,
  company_sizes: [],
  industries: [],
  deal_breakers: [],
});

const get = async <T>(url: string) => (await http.get<T>(url)).data;
const KEY = ['candidate'] as const;

export const useProfile = () =>
  useQuery({
    queryKey: [...KEY, 'profile'],
    queryFn: () => get<ProfileVersion | null>('/candidate/profile'),
  });

export const useDraft = () =>
  useQuery({
    queryKey: [...KEY, 'draft'],
    queryFn: () => get<ProfileDraft | null>('/candidate/profile/draft'),
  });

export const usePreferences = () =>
  useQuery({
    queryKey: [...KEY, 'preferences'],
    queryFn: async () =>
      (await get<{ content: Preferences } | null>('/candidate/preferences'))?.content ?? null,
  });

export const useCompleteness = () =>
  useQuery({
    queryKey: [...KEY, 'completeness'],
    queryFn: () => get<Completeness>('/candidate/completeness'),
  });

export const useVersions = () =>
  useQuery({
    queryKey: [...KEY, 'versions'],
    queryFn: () => get<VersionSummary[]>('/candidate/profile/versions'),
  });

export const useVersion = (version: number | null) =>
  useQuery({
    queryKey: [...KEY, 'version', version],
    queryFn: () => get<ProfileVersion>(`/candidate/profile/versions/${version ?? 0}`),
    enabled: version !== null,
  });

const useCandidateMutation = <TInput, TResult>(fn: (input: TInput) => Promise<TResult>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
};

export const useExtract = () =>
  useCandidateMutation(
    async (documentId: string | null) =>
      (await http.post<ProfileDraft>('/candidate/profile/extract', { document_id: documentId }))
        .data,
  );

export const useDiscardDraft = () =>
  useCandidateMutation(async () => {
    await http.delete('/candidate/profile/draft');
  });

export const useSaveProfile = () =>
  useCandidateMutation(
    async (input: { content: ProfileContent; source_document_id: string | null }) =>
      (await http.put<ProfileVersion>('/candidate/profile', input)).data,
  );

export const useRestoreVersion = () =>
  useCandidateMutation(
    async (version: number) =>
      (await http.post<ProfileVersion>(`/candidate/profile/versions/${version}/restore`)).data,
  );

export const useSavePreferences = () =>
  useCandidateMutation(
    async (prefs: Preferences) =>
      (await http.put<{ content: Preferences }>('/candidate/preferences', prefs)).data,
  );
