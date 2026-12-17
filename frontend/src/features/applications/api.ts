import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page } from '@/shared/api/types';

export const STATUSES = ['saved', 'applied', 'interviewing', 'offer', 'rejected'] as const;
export type ApplicationStatus = (typeof STATUSES)[number];

export interface JobSnapshot {
  title: string;
  company: string;
  location: string | null;
  url: string | null;
  work_mode: string | null;
  salary: string | null;
  description: string | null;
}

export interface TimelineEvent {
  at: string;
  kind: string;
  status: ApplicationStatus | null;
  note: string | null;
  data: Record<string, unknown>;
}

export interface Application {
  id: string;
  job_id: string | null;
  job: JobSnapshot;
  platform: string;
  channel: 'link' | 'email' | 'other';
  status: ApplicationStatus;
  match_score: number | null;
  cv_document_id: string | null;
  cover_letter_document_id: string | null;
  email_ids: string[];
  notes: { id: string; text: string; created_at: string }[];
  timeline: TimelineEvent[];
  applied_at: string | null;
  last_reply_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Reminder {
  id: string;
  application_id: string | null;
  kind: 'follow_up' | 'interview' | 'custom';
  title: string;
  due_at: string;
  status: 'pending' | 'done' | 'dismissed';
  notified_at: string | null;
  job_title: string | null;
  company: string | null;
}

const KEY = ['applications'] as const;

const useInvalidate = () => {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: KEY }),
      queryClient.invalidateQueries({ queryKey: ['reminders'] }),
      queryClient.invalidateQueries({ queryKey: ['dashboard'] }),
    ]);
};

export const usePlatformCounts = () =>
  useQuery({
    queryKey: [...KEY, 'platforms'],
    queryFn: async () => (await http.get<Record<string, number>>('/applications/platforms')).data,
  });

/** Inclusive applied-date range as YYYY-MM-DD strings; either end may be open. */
export type AppliedRange = [string | null, string | null];

const appliedParams = (applied: AppliedRange) => ({
  applied_from: applied[0] ?? undefined,
  applied_to: applied[1] ?? undefined,
});

export const useBoard = (
  search: string,
  platform: string | null = null,
  applied: AppliedRange = [null, null],
) =>
  useQuery({
    queryKey: [...KEY, 'board', search, platform, applied],
    queryFn: async () =>
      (
        await http.get<Record<ApplicationStatus, Application[]>>('/applications/board', {
          params: {
            search: search || undefined,
            platform: platform ?? undefined,
            ...appliedParams(applied),
          },
        })
      ).data,
    placeholderData: keepPreviousData,
  });

export const useApplicationList = (
  search: string,
  statuses: ApplicationStatus[],
  page: number,
  platform: string | null = null,
  applied: AppliedRange = [null, null],
) =>
  useQuery({
    queryKey: [...KEY, 'list', search, statuses, page, platform, applied],
    queryFn: async () =>
      (
        await http.get<Page<Application>>('/applications', {
          params: {
            search: search || undefined,
            status: statuses.length ? statuses : undefined,
            platform: platform ?? undefined,
            ...appliedParams(applied),
            page,
          },
          paramsSerializer: { indexes: null },
        })
      ).data,
    placeholderData: keepPreviousData,
  });

export const useApplication = (id: string | null) =>
  useQuery({
    queryKey: [...KEY, 'detail', id],
    queryFn: async () => (await http.get<Application>(`/applications/${id ?? ''}`)).data,
    enabled: Boolean(id),
  });

export const useReminders = (
  applicationId?: string,
  status: Reminder['status'] | undefined = 'pending',
) =>
  useQuery({
    queryKey: ['reminders', applicationId ?? 'all', status],
    queryFn: async () =>
      (
        await http.get<Reminder[]>('/reminders', {
          params: { application_id: applicationId, status },
        })
      ).data,
  });

export const useCreateApplication = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: {
      job_id?: string;
      job?: JobSnapshot;
      status?: ApplicationStatus;
      note?: string;
      channel?: string;
      platform?: string;
    }) => (await http.post<Application>('/applications', body)).data,
    onSuccess: invalidate,
  });
};

export const useSetStatus = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      id,
      status,
      note,
    }: {
      id: string;
      status: ApplicationStatus;
      note?: string;
    }) => (await http.post<Application>(`/applications/${id}/status`, { status, note })).data,
    onSuccess: invalidate,
  });
};

export const useAddNote = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({ id, text }: { id: string; text: string }) =>
      (await http.post<Application>(`/applications/${id}/notes`, { text })).data,
    onSuccess: invalidate,
  });
};

export const useSetApplicationCv = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({ id, cvDocumentId }: { id: string; cvDocumentId: string }) =>
      (await http.patch<Application>(`/applications/${id}`, { cv_document_id: cvDocumentId })).data,
    onSuccess: invalidate,
  });
};

export const useDeleteApplication = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/applications/${id}`);
    },
    onSuccess: invalidate,
  });
};

export const useAddReminder = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      applicationId,
      ...body
    }: {
      applicationId: string;
      kind: Reminder['kind'];
      title: string;
      due_at: string;
    }) => (await http.post<Reminder>(`/applications/${applicationId}/reminders`, body)).data,
    onSuccess: invalidate,
  });
};

export const useUpdateReminder = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async ({
      id,
      ...body
    }: {
      id: string;
      status?: Reminder['status'];
      due_at?: string;
    }) => (await http.patch<Reminder>(`/reminders/${id}`, body)).data,
    onSuccess: invalidate,
  });
};
