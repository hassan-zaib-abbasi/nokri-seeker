import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';

export type ThreadStatus = 'idle' | 'working' | 'error';
export type EventKind = 'user' | 'assistant' | 'tool_call' | 'tool_result' | 'tool_error' | 'error';

export interface ChatEvent {
  at: string;
  kind: EventKind;
  text: string;
  tool?: string;
}

export interface ThreadSummary {
  id: string;
  title: string;
  status: ThreadStatus;
  updated_at: string;
}

export interface Thread extends ThreadSummary {
  events: ChatEvent[];
  error: string | null;
  cost_usd: number;
  created_at: string;
}

export type ModelTier = 'writing' | 'bulk';
export type Effort = 'low' | 'medium' | 'high';

export interface PrefsInput {
  instructions: string;
  model_tier: ModelTier;
  effort: Effort | null;
}

export interface Prefs extends PrefsInput {
  model: string;
  default_effort: string | null;
  base_prompt: string;
  updated_at: string | null;
}

export type Scope = 'read' | 'write';

export interface McpKey {
  id: string;
  name: string;
  prefix: string;
  scope: Scope;
  created_at: string;
  last_used_at: string | null;
  revoked: boolean;
}

export interface McpTool {
  name: string;
  description: string;
  write: boolean;
  destructive: boolean;
  feature: string | null;
  available: boolean;
}

export interface McpInfo {
  endpoint: string;
  server_name: string;
  tools: McpTool[];
}

const keys = {
  threads: ['assistant', 'threads'] as const,
  thread: (id: string) => ['assistant', 'thread', id] as const,
  prefs: ['assistant', 'prefs'] as const,
  mcpKeys: ['mcp', 'keys'] as const,
  mcpInfo: ['mcp', 'info'] as const,
};

export const useThreads = () =>
  useQuery({
    queryKey: keys.threads,
    queryFn: async () => (await http.get<ThreadSummary[]>('/assistant/threads')).data,
  });

export const useThread = (id: string | null) =>
  useQuery({
    queryKey: keys.thread(id ?? ''),
    queryFn: async () => (await http.get<Thread>(`/assistant/threads/${id}`)).data,
    enabled: !!id,
    refetchInterval: (q) => (q.state.data?.status === 'working' ? 1500 : false),
  });

export const useCreateThread = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await http.post<Thread>('/assistant/threads')).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.threads }),
  });
};

export const useDeleteThread = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/assistant/threads/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.threads }),
  });
};

export const useSendMessage = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, text }: { id: string; text: string }) =>
      (await http.post<Thread>(`/assistant/threads/${id}/messages`, { text })).data,
    onSuccess: (thread) => {
      queryClient.setQueryData(keys.thread(thread.id), thread);
      void queryClient.invalidateQueries({ queryKey: keys.threads });
      void queryClient.invalidateQueries({ queryKey: ['applications'] });
      void queryClient.invalidateQueries({ queryKey: ['automation'] });
    },
  });
};

export const usePrefs = () =>
  useQuery({
    queryKey: keys.prefs,
    queryFn: async () => (await http.get<Prefs>('/assistant/settings')).data,
  });

export const useSavePrefs = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: PrefsInput) =>
      (await http.put<Prefs>('/assistant/settings', input)).data,
    onSuccess: (prefs) => queryClient.setQueryData(keys.prefs, prefs),
  });
};

export const useMcpInfo = () =>
  useQuery({
    queryKey: keys.mcpInfo,
    queryFn: async () => (await http.get<McpInfo>('/mcp/info')).data,
  });

export const useMcpKeys = () =>
  useQuery({
    queryKey: keys.mcpKeys,
    queryFn: async () => (await http.get<McpKey[]>('/mcp/keys')).data,
  });

export const useCreateKey = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { name: string; scope: Scope }) =>
      (await http.post<{ key: McpKey; token: string }>('/mcp/keys', input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.mcpKeys }),
  });
};

export const useRevokeKey = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await http.delete(`/mcp/keys/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.mcpKeys }),
  });
};
