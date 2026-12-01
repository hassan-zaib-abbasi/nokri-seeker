import { Code, Group, Pagination, Paper, Stack, Table, Text, TextInput } from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useAuditLog } from '../api';

const AuditLogPage = () => {
  const { t } = useTranslation('admin');
  const [action, setAction] = useState('');
  const [debouncedAction] = useDebouncedValue(action, 300);
  const [page, setPage] = useState(1);
  const audit = useAuditLog({ page, action: debouncedAction || undefined });
  const totalPages = audit.data ? Math.ceil(audit.data.total / audit.data.page_size) : 0;

  return (
    <Stack>
      <PageHeader title={t('audit.title')} description={t('audit.subtitle')} />
      <TextInput
        placeholder={t('audit.filterAction')}
        value={action}
        onChange={(e) => {
          setAction(e.currentTarget.value);
          setPage(1);
        }}
        w={280}
      />
      <ErrorAlert error={audit.error} />
      <Paper withBorder radius="lg">
        <Table.ScrollContainer minWidth={800}>
          <Table verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('audit.when')}</Table.Th>
                <Table.Th>{t('audit.who')}</Table.Th>
                <Table.Th>{t('audit.what')}</Table.Th>
                <Table.Th>{t('audit.target')}</Table.Th>
                <Table.Th>{t('audit.changes')}</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {audit.data?.items.map((entry) => (
                <Table.Tr key={entry.id}>
                  <Table.Td>{formatDateTime(entry.created_at)}</Table.Td>
                  <Table.Td>{entry.actor_email}</Table.Td>
                  <Table.Td>{t(`auditActions.${entry.action}`, entry.action)}</Table.Td>
                  <Table.Td>
                    {entry.target_type}
                    {entry.target_id && (
                      <Text size="xs" c="dimmed">
                        {entry.target_id}
                      </Text>
                    )}
                  </Table.Td>
                  <Table.Td>
                    {Object.keys(entry.changes).length > 0 && (
                      <Code block fz="xs">
                        {JSON.stringify(entry.changes, null, 2)}
                      </Code>
                    )}
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {audit.data?.items.length === 0 && (
          <Text c="dimmed" ta="center" p="lg">
            {t('audit.empty')}
          </Text>
        )}
      </Paper>
      {totalPages > 1 && (
        <Group justify="flex-end">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
    </Stack>
  );
};

export default AuditLogPage;
