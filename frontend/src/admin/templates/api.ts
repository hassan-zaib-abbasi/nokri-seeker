import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export type TemplateKind = 'cv' | 'cover_letter' | 'application_report' | 'usage_report' | 'email';
export const TEMPLATE_KINDS: TemplateKind[] = [
  'cv',
  'cover_letter',
  'application_report',
  'usage_report',
  'email',
];

export interface DocumentTemplate {
  id: string;
  key: string;
  name: string;
  kind: TemplateKind;
  engine: 'html' | 'docx';
  description: string;
  is_default: boolean;
  active: boolean;
  version: number;
  updated_at: string;
}

export interface TemplateDetail extends DocumentTemplate {
  body: string | null;
  sample_context: Record<string, unknown>;
}

export interface TemplateInput {
  key: string;
  name: string;
  kind: TemplateKind;
  description: string;
  body: string;
  sample_context: Record<string, unknown>;
  is_default: boolean;
}

export type TemplateChanges = Partial<Omit<TemplateInput, 'key' | 'kind'>> & { active?: boolean };

const BASE = '/admin/document-templates';
export const templatePreviewUrl = (id: string) => `${BASE}/${id}/preview`;

export const useTemplates = () =>
  useQuery({
    queryKey: ['admin', 'templates'],
    queryFn: async () => (await http.get<DocumentTemplate[]>(BASE)).data,
  });

export const useTemplate = (id: string | null) =>
  useQuery({
    queryKey: ['admin', 'templates', id],
    queryFn: async () => (await http.get<TemplateDetail>(`${BASE}/${id ?? ''}`)).data,
    enabled: Boolean(id),
  });

const useTemplateMutation = <TInput, TResult>(fn: (input: TInput) => Promise<TResult>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'templates'] }),
  });
};

export const useCreateTemplate = () =>
  useTemplateMutation(
    async (input: TemplateInput) => (await http.post<DocumentTemplate>(BASE, input)).data,
  );

export const useUpdateTemplate = () =>
  useTemplateMutation(
    async ({ id, changes }: { id: string; changes: TemplateChanges }) =>
      (await http.patch<DocumentTemplate>(`${BASE}/${id}`, changes)).data,
  );

export const useUploadDocxTemplate = () =>
  useTemplateMutation(
    async (input: {
      file: File;
      key: string;
      name: string;
      kind: TemplateKind;
      description: string;
    }) => {
      const form = new FormData();
      Object.entries(input).forEach(([field, value]) => {
        form.append(field, value);
      });
      return (await http.post<DocumentTemplate>(`${BASE}/docx`, form)).data;
    },
  );
