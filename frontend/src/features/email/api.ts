import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export type Security = 'ssl' | 'starttls' | 'none';
export type EmailKind = 'application' | 'follow_up' | 'reply' | 'test' | 'other';

export interface Preset {
  key: string;
  name: string;
  smtp_host: string;
  smtp_port: number;
  smtp_security: Security;
  imap_host: string;
  imap_port: number;
  help: string;
}

export interface AccountInput {
  preset: string;
  from_name: string;
  from_address: string;
  username: string;
  password: string | null;
  smtp_host: string;
  smtp_port: number;
  smtp_security: Security;
  imap_enabled: boolean;
  imap_host: string | null;
  imap_port: number | null;
  signature: string | null;
}

export interface AccountView extends Omit<AccountInput, 'password'> {
  has_password: boolean;
  verified_at: string | null;
  updated_at: string;
}

export interface ConnectionCheck {
  smtp: 'ok' | 'failed';
  imap: 'ok' | 'failed' | 'skipped';
  smtp_error: string | null;
  imap_error: string | null;
  test_email_sent: boolean;
}

export interface Recipient {
  name: string;
  email: string;
}

export interface EmailMessage {
  id: string;
  application_id: string | null;
  kind: EmailKind;
  direction: 'out' | 'in';
  status: 'draft' | 'sent' | 'failed' | 'received';
  from_name: string;
  from_address: string;
  to: Recipient[];
  cc: Recipient[];
  subject: string;
  body: string;
  attachment_ids: string[];
  message_id: string | null;
  issues: { severity: string; code: string; message: string; text: string | null }[];
  error: string | null;
  sent_at: string | null;
  received_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MessageDraft {
  to: Recipient[];
  subject: string;
  body: string;
  attachment_ids: string[];
}

const ACCOUNT = ['email', 'account'] as const;
const MESSAGES = ['email', 'messages'] as const;

export const usePresets = () =>
  useQuery({
    queryKey: ['email', 'presets'],
    queryFn: async () => (await http.get<Preset[]>('/email/presets')).data,
    staleTime: Infinity,
  });

export const useAccount = () =>
  useQuery({
    queryKey: ACCOUNT,
    queryFn: async () => (await http.get<AccountView | null>('/email/account')).data,
  });

export const useSaveAccount = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: AccountInput) =>
      (await http.put<AccountView>('/email/account', body)).data,
    onSuccess: (data) => queryClient.setQueryData(ACCOUNT, data),
  });
};

export const useDeleteAccount = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await http.delete('/email/account');
    },
    onSuccess: () => queryClient.setQueryData(ACCOUNT, null),
  });
};

export const useTestAccount = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (sendTestEmail: boolean) =>
      (await http.post<ConnectionCheck>('/email/account/test', { send_test_email: sendTestEmail }))
        .data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ACCOUNT }),
  });
};

export const useMessages = (applicationId: string | null) =>
  useQuery({
    queryKey: [...MESSAGES, applicationId],
    queryFn: async () =>
      (
        await http.get<EmailMessage[]>('/email/messages', {
          params: { application_id: applicationId },
        })
      ).data,
    enabled: Boolean(applicationId),
  });

const useInvalidateMessages = () => {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: MESSAGES }),
      queryClient.invalidateQueries({ queryKey: ['applications'] }),
      queryClient.invalidateQueries({ queryKey: ['reminders'] }),
      queryClient.invalidateQueries({ queryKey: ['dashboard'] }),
      queryClient.invalidateQueries({ queryKey: ['ai-usage'] }),
    ]);
};

export const useCreateMessage = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async (body: MessageDraft & { application_id: string; kind: EmailKind }) =>
      (await http.post<EmailMessage>('/email/messages', body)).data,
    onSuccess: invalidate,
  });
};

export const useDraftWithAI = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async (body: {
      application_id: string;
      kind: 'application' | 'follow_up';
      recipient?: Recipient;
      instructions?: string;
    }) => (await http.post<EmailMessage>('/email/messages/draft', body)).data,
    onSuccess: invalidate,
  });
};

export const useUpdateMessage = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async ({ id, ...body }: Partial<MessageDraft> & { id: string }) =>
      (await http.patch<EmailMessage>(`/email/messages/${id}`, body)).data,
    onSuccess: invalidate,
  });
};

export const useDeleteMessage = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/email/messages/${id}`);
    },
    onSuccess: invalidate,
  });
};

export const useSendMessage = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async (id: string) =>
      (await http.post<EmailMessage>(`/email/messages/${id}/send`, { confirm: true })).data,
    onSuccess: invalidate,
  });
};

export const useCheckReplies = () => {
  const invalidate = useInvalidateMessages();
  return useMutation({
    mutationFn: async (applicationId?: string) =>
      (
        await http.post<{ checked: number; new_replies: number; applications: string[] }>(
          '/email/replies/check',
          null,
          { params: { application_id: applicationId } },
        )
      ).data,
    onSuccess: invalidate,
  });
};
