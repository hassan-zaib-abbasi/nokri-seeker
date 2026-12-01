import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import type { Page, PageQuery, User, UserStatus } from '@/shared/api/types';

export interface Role {
  key: string;
  name: string;
  description: string;
  permissions: string[];
  is_system: boolean;
}

export interface AuditEntry {
  id: string;
  actor_id: string;
  actor_email: string;
  action: string;
  target_type: string;
  target_id: string | null;
  changes: Record<string, unknown>;
  ip: string | null;
  created_at: string;
}

export interface UserActivity {
  user: User;
  recent_admin_actions: AuditEntry[];
  sections: Record<string, Record<string, unknown>>;
}

export interface AdminOverview {
  total_users: number;
  active_users: number;
  disabled_users: number;
}

export interface UserQuery extends PageQuery {
  search?: string;
  status?: UserStatus;
  role?: string;
}

export interface AuditQuery extends PageQuery {
  action?: string;
  actor_id?: string;
  target_id?: string;
  date_from?: string;
  date_to?: string;
}

export interface NewUserInput {
  email: string;
  full_name: string;
  roles: string[];
  password?: string;
  must_change_password: boolean;
}

export interface UserChangesInput {
  full_name?: string;
  roles?: string[];
  feature_flags?: Record<string, boolean>;
}

interface CreatedUser {
  user: User;
  temporary_password: string | null;
}

const keys = {
  overview: ['admin', 'overview'] as const,
  roles: ['admin', 'roles'] as const,
  users: (query: UserQuery) => ['admin', 'users', query] as const,
  user: (id: string) => ['admin', 'user', id] as const,
  activity: (id: string) => ['admin', 'user', id, 'activity'] as const,
  audit: (query: AuditQuery) => ['admin', 'audit', query] as const,
};

const get = async <T>(url: string, params?: object): Promise<T> =>
  (await http.get<T>(url, { params })).data;

export const useOverview = () =>
  useQuery({ queryKey: keys.overview, queryFn: () => get<AdminOverview>('/admin/overview') });

export const useRoles = () =>
  useQuery({ queryKey: keys.roles, queryFn: () => get<Role[]>('/admin/roles') });

export const useUsers = (query: UserQuery) =>
  useQuery({
    queryKey: keys.users(query),
    queryFn: () => get<Page<User>>('/admin/users', query),
    placeholderData: keepPreviousData,
  });

export const useUser = (id: string) =>
  useQuery({ queryKey: keys.user(id), queryFn: () => get<User>(`/admin/users/${id}`) });

export const useUserActivity = (id: string) =>
  useQuery({
    queryKey: keys.activity(id),
    queryFn: () => get<UserActivity>(`/admin/users/${id}/activity`),
  });

export const useAuditLog = (query: AuditQuery) =>
  useQuery({
    queryKey: keys.audit(query),
    queryFn: () => get<Page<AuditEntry>>('/admin/audit-logs', query),
    placeholderData: keepPreviousData,
  });

const useAdminMutation = <TInput, TResult>(fn: (input: TInput) => Promise<TResult>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin'] }),
  });
};

export const useCreateUser = () =>
  useAdminMutation(
    async (input: NewUserInput) => (await http.post<CreatedUser>('/admin/users', input)).data,
  );

export const useUpdateUser = (id: string) =>
  useAdminMutation(
    async (input: UserChangesInput) => (await http.patch<User>(`/admin/users/${id}`, input)).data,
  );

export const useSetUserStatus = (id: string) =>
  useAdminMutation(async (status: UserStatus) => {
    const action = status === 'active' ? 'enable' : 'disable';
    return (await http.post<User>(`/admin/users/${id}/${action}`)).data;
  });

export const useResetPassword = (id: string) =>
  useAdminMutation(
    async (input: { new_password?: string; must_change_password: boolean }) =>
      (
        await http.post<{ temporary_password: string | null }>(
          `/admin/users/${id}/reset-password`,
          input,
        )
      ).data,
  );

export const useDeleteUser = (id: string) =>
  useAdminMutation(async () => {
    await http.delete(`/admin/users/${id}`);
  });
