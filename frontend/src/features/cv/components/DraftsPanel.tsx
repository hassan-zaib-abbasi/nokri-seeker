import { ActionIcon, Badge, Paper, Table, Text } from '@mantine/core';
import { IconTrash } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { useDeleteDraft, useDrafts } from '../api';

export const DraftsPanel = () => {
  const { t } = useTranslation('cv');
  const navigate = useNavigate();
  const drafts = useDrafts();
  const remove = useDeleteDraft();
  const items = drafts.data ?? [];
  return (
    <Paper withBorder>
      <Table.ScrollContainer minWidth={640}>
        <Table highlightOnHover verticalSpacing="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('drafts.job')}</Table.Th>
              <Table.Th>{t('drafts.kind')}</Table.Th>
              <Table.Th>{t('drafts.status')}</Table.Th>
              <Table.Th>{t('drafts.issues')}</Table.Th>
              <Table.Th>{t('drafts.updated')}</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {items.map((d) => (
              <Table.Tr
                key={d.id}
                style={{ cursor: 'pointer' }}
                onClick={() => void navigate(paths.cvDraft(d.id))}
              >
                <Table.Td>
                  <Text size="sm" fw={500}>
                    {d.job?.title}
                  </Text>
                  <Text size="xs" c="dimmed">
                    {d.job?.company}
                  </Text>
                </Table.Td>
                <Table.Td>{t(`kinds.${d.kind}`)}</Table.Td>
                <Table.Td>
                  <Badge variant="light" color={d.status === 'saved' ? 'green' : 'blue'}>
                    {t(`drafts.statuses.${d.status}`)}
                  </Badge>
                  {(d.round ?? 1) > 1 && (
                    <Badge variant="light" color="grape" ml={4}>
                      {t('refine.round', { n: d.round })}
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td>
                  {d.issues.length ? (
                    <Badge
                      color={d.issues.some((i) => i.severity === 'error') ? 'red' : 'yellow'}
                      variant="light"
                    >
                      {d.issues.length}
                    </Badge>
                  ) : (
                    '—'
                  )}
                </Table.Td>
                <Table.Td>{formatDateTime(d.updated_at)}</Table.Td>
                <Table.Td>
                  <ActionIcon
                    variant="subtle"
                    color="red"
                    aria-label={t('drafts.delete')}
                    onClick={(e) => {
                      e.stopPropagation();
                      remove.mutate(d.id);
                    }}
                  >
                    <IconTrash size={16} />
                  </ActionIcon>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      {items.length === 0 && (
        <Text c="dimmed" ta="center" p="lg" size="sm">
          {t('drafts.empty')}
        </Text>
      )}
    </Paper>
  );
};
