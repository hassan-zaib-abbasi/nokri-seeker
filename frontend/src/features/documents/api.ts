import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page, PageQuery } from '@/shared/api/types';

export type DocumentKind = 'cv' | 'cover_letter' | 'report' | 'other';
export const DOCUMENT_KINDS: DocumentKind[] = ['cv', 'cover_letter', 'report', 'other'];

export interface DocumentItem {
  id: string;
  name: string;
  kind: DocumentKind;
  extension: string;
  mime: string;
  size: number;
  group_id: string;
  version: number;
  is_latest: boolean;
  source: 'upload' | 'generated' | 'converted';
  pages: number | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentItem {
  conversion_targets: string[];
}

export interface ParsedDocument {
  text: string;
  pages: number;
  sections: { heading: string | null; content: string }[];
  tables: string[][][];
  ocr_used: boolean;
}

export type DocumentSort = 'name' | 'kind' | 'version' | 'size' | 'updated';

export interface DocumentQuery extends PageQuery {
  kind?: DocumentKind;
  search?: string;
  sort?: DocumentSort;
  order?: 'asc' | 'desc';
}

export const documentContentUrl = (id: string) => `/documents/${id}/content`;

const keys = {
  all: ['documents'] as const,
  list: (query: DocumentQuery) => ['documents', 'list', query] as const,
  detail: (id: string) => ['documents', 'detail', id] as const,
  versions: (id: string) => ['documents', 'versions', id] as const,
  parsed: (id: string) => ['documents', 'parsed', id] as const,
};

export const useDocuments = (query: DocumentQuery) =>
  useQuery({
    queryKey: keys.list(query),
    queryFn: async () => (await http.get<Page<DocumentItem>>('/documents', { params: query })).data,
    placeholderData: keepPreviousData,
  });

export const useDocument = (id: string) =>
  useQuery({
    queryKey: keys.detail(id),
    queryFn: async () => (await http.get<DocumentDetail>(`/documents/${id}`)).data,
  });

export const useVersions = (id: string, enabled: boolean) =>
  useQuery({
    queryKey: keys.versions(id),
    queryFn: async () => (await http.get<DocumentItem[]>(`/documents/${id}/versions`)).data,
    enabled,
  });

export const useParsed = (id: string, enabled: boolean) =>
  useQuery({
    queryKey: keys.parsed(id),
    queryFn: async () => (await http.get<ParsedDocument>(`/documents/${id}/parsed`)).data,
    enabled,
    retry: false,
  });

const useDocumentsMutation = <TInput, TResult>(fn: (input: TInput) => Promise<TResult>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.all }),
  });
};

export interface UploadInput {
  file: File;
  kind: DocumentKind;
  groupId?: string;
}

export const useUpload = () =>
  useDocumentsMutation(async ({ file, kind, groupId }: UploadInput) => {
    const form = new FormData();
    form.append('file', file);
    form.append('kind', kind);
    if (groupId) form.append('group_id', groupId);
    return (await http.post<DocumentItem>('/documents', form)).data;
  });

export const useRename = () =>
  useDocumentsMutation(
    async ({ id, name }: { id: string; name: string }) =>
      (await http.patch<DocumentItem>(`/documents/${id}`, { name })).data,
  );

export const useConvert = () =>
  useDocumentsMutation(
    async ({ id, target }: { id: string; target: string }) =>
      (await http.post<DocumentItem>(`/documents/${id}/convert`, { target })).data,
  );

export const useDeleteDocument = () =>
  useDocumentsMutation(async ({ id, allVersions }: { id: string; allVersions: boolean }) => {
    await http.delete(`/documents/${id}`, { params: { all_versions: allVersions } });
  });
