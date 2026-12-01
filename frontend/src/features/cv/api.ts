import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export type DraftKind = 'cv' | 'cover_letter';
export type FileFormat = 'pdf' | 'docx';

export interface Person {
  full_name: string;
  headline: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  links: { label: string; url: string }[];
}

export interface CVRole {
  id: string;
  title: string;
  company: string;
  location: string | null;
  start: string | null;
  end: string | null;
  bullets: string[];
}

export interface CVContent {
  person: Person;
  summary: string | null;
  experience: CVRole[];
  projects: { id: string; name: string; description: string | null; tech: string[] }[];
  skills: { category: string; items: string[] }[];
  education: {
    degree: string;
    institution: string;
    start: string | null;
    end: string | null;
    details: string | null;
  }[];
  certifications: Record<string, string | null>[];
  languages: Record<string, string | null>[];
}

export interface CoverLetterContent {
  person: Person;
  recipient: { name: string | null; company: string | null };
  date: string;
  greeting: string;
  paragraphs: string[];
  closing: string;
}

export interface GroundingIssue {
  severity: 'error' | 'warning';
  code: string;
  message: string;
  text: string | null;
  where: string | null;
}

export interface Draft<C = CVContent | CoverLetterContent> {
  id: string;
  kind: DraftKind;
  status: 'draft' | 'saved';
  job: { id: string | null; title: string; company: string } | null;
  application_id: string | null;
  base: Partial<CVContent>;
  content: C;
  issues: GroundingIssue[];
  notes: string[];
  keywords_used: string[];
  profile_version: number;
  document_id: string | null;
  fact_checked: boolean;
  round?: number;
  parent_id?: string | null;
  feedback?: string[];
  trusted_facts?: string[];
  created_at: string;
  updated_at: string;
}

export interface Template {
  id: string;
  key: string;
  name: string;
  kind: 'cv' | 'cover_letter';
  description: string;
  is_default: boolean;
}

export interface ATSCheck {
  key: string;
  passed: boolean;
  score: number;
  weight: number;
  detail: string;
}

export interface ATSReport {
  score: number;
  checks: ATSCheck[];
  matched_keywords: string[];
  missing_keywords: string[];
  word_count: number;
  source: 'profile' | 'document' | 'draft';
}

export interface ATSSuggestions {
  suggestions: { section: string; suggestion: string; reason: string }[];
  honest_gaps: string[];
}

export interface JobTarget {
  job_id?: string;
  application_id?: string;
  job_text?: string;
}

export interface ATSRequest extends JobTarget {
  document_id?: string;
  draft_id?: string;
}

export interface GenerateRequest extends JobTarget {
  instructions?: string;
  tone?: string;
  regenerate?: boolean;
}

const KEY = ['cv'] as const;

export const useTemplates = () =>
  useQuery({
    queryKey: [...KEY, 'templates'],
    queryFn: async () => (await http.get<Template[]>('/cv/templates')).data,
    staleTime: 5 * 60_000,
  });

export const useDrafts = (kind?: DraftKind) =>
  useQuery({
    queryKey: [...KEY, 'drafts', kind ?? 'all'],
    queryFn: async () => (await http.get<Draft[]>('/cv/drafts', { params: { kind } })).data,
  });

export const useDraft = (id: string) =>
  useQuery({
    queryKey: [...KEY, 'draft', id],
    queryFn: async () => (await http.get<Draft>(`/cv/drafts/${id}`)).data,
  });

export const fetchPreview = async (
  kind: DraftKind,
  templateKey: string | null,
  content?: unknown,
) =>
  (
    await http.post<Blob>(
      '/cv/preview',
      { kind, template_key: templateKey, content: content ?? null },
      { responseType: 'blob' },
    )
  ).data;

const useInvalidate = () => {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: KEY }),
      queryClient.invalidateQueries({ queryKey: ['documents'] }),
      queryClient.invalidateQueries({ queryKey: ['applications'] }),
      queryClient.invalidateQueries({ queryKey: ['ai-usage'] }),
    ]);
};

export const useBuild = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: { template_key: string | null; format: FileFormat; name?: string }) =>
      (await http.post<{ id: string; name: string }>('/cv/build', body)).data,
    onSuccess: invalidate,
  });
};

export const useAts = () =>
  useMutation({
    mutationFn: async (body: ATSRequest) => (await http.post<ATSReport>('/cv/ats', body)).data,
  });

export const useAtsSuggestions = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: ATSRequest) =>
      (await http.post<ATSSuggestions>('/cv/ats/suggestions', body)).data,
    onSuccess: invalidate,
  });
};

export const useGenerate = (kind: DraftKind) => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: GenerateRequest) =>
      (await http.post<Draft>(kind === 'cv' ? '/cv/tailor' : '/cv/cover-letter', body)).data,
    onSuccess: invalidate,
  });
};

export const useUpdateDraft = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, content }: { id: string; content: unknown }) =>
      (await http.patch<Draft>(`/cv/drafts/${id}`, { content })).data,
    onSuccess: (draft) => queryClient.setQueryData([...KEY, 'draft', draft.id], draft),
  });
};

export const useRefineDraft = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: {
      id: string;
      feedback: string;
      trust_feedback: boolean;
    }) => (await http.post<Draft>(`/cv/drafts/${id}/refine`, body)).data,
    onSuccess: invalidate,
  });
};

export const useSaveDraft = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: {
      id: string;
      template_key: string | null;
      format: FileFormat;
      name?: string;
    }) =>
      (
        await http.post<{ draft: Draft; document: { id: string; name: string } }>(
          `/cv/drafts/${id}/save`,
          body,
        )
      ).data,
    onSuccess: invalidate,
  });
};

export const useDeleteDraft = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/cv/drafts/${id}`);
    },
    onSuccess: invalidate,
  });
};
