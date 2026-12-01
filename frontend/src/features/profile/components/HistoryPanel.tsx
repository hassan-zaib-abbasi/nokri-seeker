import { Badge, Button, Code, Group, Modal, Paper, Table, Text } from '@mantine/core';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { notifySuccess } from '@/shared/ui/notify';
import { useRestoreVersion, useVersion, useVersions } from '../api';

export const HistoryPanel = () => {
  const { t } = useTranslation('profile');
  const versions = useVersions();
  const restore = useRestoreVersion();
  const [viewing, setViewing] = useState<number | null>(null);
  const detail = useVersion(viewing);

  return (
    <Paper withBorder>
      <Table verticalSpacing="sm">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>{t('history.version')}</Table.Th>
            <Table.Th>{t('history.source')}</Table.Th>
            <Table.Th>{t('history.saved')}</Table.Th>
            <Table.Th />
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {versions.data?.map((v) => (
            <Table.Tr key={v.version}>
              <Table.Td>
                <Group gap="xs">
                  v{v.version}
                  {v.is_current && <Badge size="xs">{t('history.current')}</Badge>}
                </Group>
              </Table.Td>
              <Table.Td>{t(`history.sources.${v.source ?? 'user'}`)}</Table.Td>
              <Table.Td>{formatDateTime(v.created_at)}</Table.Td>
              <Table.Td>
                <Group gap="xs" justify="flex-end">
                  <Button size="xs" variant="subtle" onClick={() => setViewing(v.version)}>
                    {t('history.view')}
                  </Button>
                  {!v.is_current && (
                    <Button
                      size="xs"
                      variant="light"
                      loading={restore.isPending && restore.variables === v.version}
                      onClick={() =>
                        restore.mutate(v.version, {
                          onSuccess: () => notifySuccess(t('history.restored')),
                        })
                      }
                    >
                      {t('history.restore')}
                    </Button>
                  )}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {versions.data?.length === 0 && (
        <Text c="dimmed" ta="center" p="md" size="sm">
          {t('history.empty')}
        </Text>
      )}
      <Modal
        opened={viewing !== null}
        onClose={() => setViewing(null)}
        title={`v${viewing ?? ''}`}
        size="xl"
      >
        <Code block>{detail.data ? JSON.stringify(detail.data.content, null, 2) : '…'}</Code>
      </Modal>
    </Paper>
  );
};
