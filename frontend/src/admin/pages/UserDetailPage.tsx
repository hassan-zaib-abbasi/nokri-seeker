import {
  Anchor,
  Breadcrumbs,
  Button,
  Group,
  MultiSelect,
  Paper,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from '@mantine/core';
import { isNotEmpty, useForm } from '@mantine/form';
import { useDisclosure } from '@mantine/hooks';
import { modals } from '@mantine/modals';
import { IconKey, IconTrash, IconUserCheck, IconUserOff } from '@tabler/icons-react';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { UserPlanCard } from '../billing/UserPlanCard';
import { BILLING_MANAGE } from '../permissions';
import { Link, useNavigate, useParams } from 'react-router';
import { usePermission } from '@/shared/auth/permissions';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import {
  useDeleteUser,
  useRoles,
  useSetUserStatus,
  useUpdateUser,
  useUser,
  useUserActivity,
} from '../api';
import { ResetPasswordModal } from '../components/ResetPasswordModal';
import { UserStatusBadge } from '../components/UserStatusBadge';
import { USERS_MANAGE } from '../permissions';

const UserDetailPage = () => {
  const { userId = '' } = useParams();
  const { t } = useTranslation('admin');
  const navigate = useNavigate();
  const errorMessage = useErrorMessage();
  const canManage = usePermission(USERS_MANAGE);
  const isSelf = useSessionStore((s) => s.user?.id === userId);
  const user = useUser(userId);
  const canBilling = usePermission(BILLING_MANAGE);
  const activity = useUserActivity(userId);
  const roles = useRoles();
  const update = useUpdateUser(userId);
  const setStatus = useSetUserStatus(userId);
  const remove = useDeleteUser(userId);
  const [resetOpened, resetModal] = useDisclosure();
  const form = useForm({
    initialValues: { full_name: '', roles: [] as string[] },
    validate: {
      full_name: isNotEmpty(t('validation.required')),
      roles: (value) => (value.length ? null : t('validation.role')),
    },
  });

  const { setValues, resetDirty } = form;
  useEffect(() => {
    if (user.data) {
      setValues({ full_name: user.data.full_name, roles: user.data.roles });
      resetDirty({ full_name: user.data.full_name, roles: user.data.roles });
    }
  }, [user.data, setValues, resetDirty]);

  if (user.isLoading) return <FullPageLoader />;
  if (!user.data) return <ErrorAlert error={user.error} />;
  const current = user.data;

  const submit = form.onSubmit((values) => {
    update.mutate(values, {
      onSuccess: () => {
        notifySuccess(t('userDetail.saved'));
      },
    });
  });

  const toggleStatus = () => {
    const next = current.status === 'active' ? 'disabled' : 'active';
    setStatus.mutate(next, {
      onSuccess: () => {
        notifySuccess(t(`userDetail.${next === 'active' ? 'enabled' : 'disabled'}`));
      },
      onError: (error) => {
        notifyError(errorMessage(error));
      },
    });
  };

  const confirmDelete = () => {
    modals.openConfirmModal({
      title: t('userDetail.deleteTitle'),
      children: <Text size="sm">{t('userDetail.deleteBody', { email: current.email })}</Text>,
      labels: { confirm: t('actions.delete'), cancel: t('actions.cancel') },
      confirmProps: { color: 'red' },
      onConfirm: () => {
        remove.mutate(undefined, {
          onSuccess: () => {
            notifySuccess(t('userDetail.deleted'));
            void navigate(paths.adminUsers, { replace: true });
          },
          onError: (error) => {
            notifyError(errorMessage(error));
          },
        });
      },
    });
  };

  return (
    <Stack>
      <Breadcrumbs>
        <Anchor component={Link} to={paths.adminUsers}>
          {t('users.title')}
        </Anchor>
        <Text>{current.full_name}</Text>
      </Breadcrumbs>
      <Group justify="space-between">
        <Group>
          <Title order={2}>{current.full_name}</Title>
          <UserStatusBadge status={current.status} />
        </Group>
        {canManage && !isSelf && (
          <Group>
            <Button variant="light" leftSection={<IconKey size={16} />} onClick={resetModal.open}>
              {t('resetPassword.title')}
            </Button>
            <Button
              variant="light"
              color={current.status === 'active' ? 'gray' : 'green'}
              leftSection={
                current.status === 'active' ? (
                  <IconUserOff size={16} />
                ) : (
                  <IconUserCheck size={16} />
                )
              }
              loading={setStatus.isPending}
              onClick={toggleStatus}
            >
              {current.status === 'active' ? t('actions.disable') : t('actions.enable')}
            </Button>
            <Button
              variant="light"
              color="red"
              leftSection={<IconTrash size={16} />}
              onClick={confirmDelete}
            >
              {t('actions.delete')}
            </Button>
          </Group>
        )}
      </Group>
      <SimpleGrid cols={{ base: 1, md: 2 }}>
        <Paper withBorder p="lg" radius="lg">
          <form onSubmit={submit}>
            <Stack>
              <Title order={4}>{t('userDetail.profile')}</Title>
              <ErrorAlert error={update.error} />
              <TextInput label={t('fields.email')} value={current.email} readOnly />
              <TextInput
                label={t('fields.fullName')}
                disabled={!canManage}
                {...form.getInputProps('full_name')}
              />
              <MultiSelect
                label={t('fields.roles')}
                disabled={!canManage}
                data={(roles.data ?? []).map((r) => ({ value: r.key, label: r.name }))}
                {...form.getInputProps('roles')}
              />
              {canManage && (
                <Group justify="flex-end">
                  <Button type="submit" loading={update.isPending} disabled={!form.isDirty()}>
                    {t('actions.save')}
                  </Button>
                </Group>
              )}
            </Stack>
          </form>
        </Paper>
        <Paper withBorder p="lg" radius="lg">
          <Stack gap="xs">
            <Title order={4}>{t('userDetail.activity')}</Title>
            <Text size="sm">
              {t('fields.lastLogin')}: {formatDateTime(current.last_login_at)}
            </Text>
            <Text size="sm">
              {t('fields.createdAt')}: {formatDateTime(current.created_at)}
            </Text>
            <Text size="sm">
              {t('fields.mustChangePassword')}:{' '}
              {current.must_change_password ? t('common.yes') : t('common.no')}
            </Text>
            <Title order={5} mt="md">
              {t('userDetail.recentAdminActions')}
            </Title>
            <Table>
              <Table.Tbody>
                {activity.data?.recent_admin_actions.map((entry) => (
                  <Table.Tr key={entry.id}>
                    <Table.Td>{t(`auditActions.${entry.action}`, entry.action)}</Table.Td>
                    <Table.Td c="dimmed">{entry.actor_email}</Table.Td>
                    <Table.Td c="dimmed">{formatDateTime(entry.created_at)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {activity.data?.recent_admin_actions.length === 0 && (
              <Text c="dimmed" size="sm">
                {t('userDetail.noActions')}
              </Text>
            )}
          </Stack>
        </Paper>
      </SimpleGrid>
      {canBilling && <UserPlanCard userId={userId} />}
      <ResetPasswordModal userId={userId} opened={resetOpened} onClose={resetModal.close} />
    </Stack>
  );
};

export default UserDetailPage;
