import {
  Badge,
  Button,
  Group,
  Pagination,
  Paper,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
} from '@mantine/core';
import { useDebouncedValue, useDisclosure } from '@mantine/hooks';
import { IconPlus, IconSearch } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import type { UserStatus } from '@/shared/api/types';
import { usePermission } from '@/shared/auth/permissions';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useRoles, useUsers } from '../api';
import { CreateUserModal } from '../components/CreateUserModal';
import { UserStatusBadge } from '../components/UserStatusBadge';
import { USERS_MANAGE } from '../permissions';

const UsersPage = () => {
  const { t } = useTranslation('admin');
  const navigate = useNavigate();
  const canManage = usePermission(USERS_MANAGE);
  const [createOpened, createModal] = useDisclosure();
  const [search, setSearch] = useState('');
  const [debouncedSearch] = useDebouncedValue(search, 300);
  const [status, setStatus] = useState<UserStatus | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const roles = useRoles();
  const users = useUsers({
    page,
    search: debouncedSearch || undefined,
    status: status ?? undefined,
    role: role ?? undefined,
  });
  const totalPages = users.data ? Math.ceil(users.data.total / users.data.page_size) : 0;

  return (
    <Stack>
      <PageHeader
        title={t('users.title')}
        description={t('users.subtitle')}
        actions={
          canManage && (
            <Button leftSection={<IconPlus size={16} />} onClick={createModal.open}>
              {t('users.create')}
            </Button>
          )
        }
      />
      <Group>
        <TextInput
          placeholder={t('users.search')}
          leftSection={<IconSearch size={16} />}
          value={search}
          onChange={(e) => {
            setSearch(e.currentTarget.value);
            setPage(1);
          }}
          w={280}
        />
        <Select
          placeholder={t('fields.status')}
          clearable
          data={[
            { value: 'active', label: t('status.active') },
            { value: 'disabled', label: t('status.disabled') },
          ]}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          w={160}
        />
        <Select
          placeholder={t('fields.role')}
          clearable
          data={(roles.data ?? []).map((r) => ({ value: r.key, label: r.name }))}
          value={role}
          onChange={(value) => {
            setRole(value);
            setPage(1);
          }}
          w={180}
        />
      </Group>
      <ErrorAlert error={users.error} />
      <Paper withBorder radius="lg">
        <Table.ScrollContainer minWidth={720}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('fields.fullName')}</Table.Th>
                <Table.Th>{t('fields.email')}</Table.Th>
                <Table.Th>{t('fields.roles')}</Table.Th>
                <Table.Th>{t('fields.status')}</Table.Th>
                <Table.Th>{t('fields.lastLogin')}</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {users.data?.items.map((user) => (
                <Table.Tr
                  key={user.id}
                  style={{ cursor: 'pointer' }}
                  onClick={() => void navigate(paths.adminUser(user.id))}
                >
                  <Table.Td fw={500}>{user.full_name}</Table.Td>
                  <Table.Td>{user.email}</Table.Td>
                  <Table.Td>
                    <Group gap={4}>
                      {user.roles.map((r) => (
                        <Badge key={r} variant="light">
                          {r}
                        </Badge>
                      ))}
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    <UserStatusBadge status={user.status} />
                  </Table.Td>
                  <Table.Td>{formatDateTime(user.last_login_at)}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {users.data?.items.length === 0 && (
          <Text c="dimmed" ta="center" p="lg">
            {t('users.empty')}
          </Text>
        )}
      </Paper>
      {totalPages > 1 && (
        <Group justify="flex-end">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
      <CreateUserModal opened={createOpened} onClose={createModal.close} />
    </Stack>
  );
};

export default UsersPage;
