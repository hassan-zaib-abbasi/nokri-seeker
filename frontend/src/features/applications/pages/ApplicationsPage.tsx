import {
  Badge,
  Button,
  Chip,
  Group,
  MultiSelect,
  Pagination,
  Paper,
  SegmentedControl,
  Stack,
  Table,
  Text,
  TextInput,
} from '@mantine/core';
import { DatePickerInput } from '@mantine/dates';
import { useDebouncedValue, useDisclosure } from '@mantine/hooks';
import {
  IconCalendar,
  IconFileTypeDocx,
  IconFileTypePdf,
  IconPlus,
  IconSearch,
} from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { downloadFile } from '@/shared/files/download';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  STATUSES,
  useApplicationList,
  useBoard,
  usePlatformCounts,
  type AppliedRange,
  type ApplicationStatus,
} from '../api';
import { ApplicationDrawer } from '../components/ApplicationDrawer';
import { KanbanBoard } from '../components/KanbanBoard';
import { NewApplicationModal } from '../components/NewApplicationModal';
import { useCvOptions } from '../components/useCvNames';

const ApplicationsPage = () => {
  const { t } = useTranslation('applications');
  const errorMessage = useErrorMessage();
  const [view, setView] = useState('board');
  const [search, setSearch] = useState('');
  const [debounced] = useDebouncedValue(search, 300);
  const [statuses, setStatuses] = useState<ApplicationStatus[]>([]);
  const [applied, setApplied] = useState<AppliedRange>([null, null]);
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);
  const [newOpened, newModal] = useDisclosure();
  const [params, setParams] = useSearchParams();
  const platform = params.get('platform');
  const setPlatform = (value: string | null) => {
    const next = new URLSearchParams(params);
    if (value) next.set('platform', value);
    else next.delete('platform');
    setParams(next, { replace: true });
    setPage(1);
  };
  const platforms = usePlatformCounts();
  const platformEntries = Object.entries(platforms.data ?? {}).sort((a, b) => b[1] - a[1]);
  const allCount = platformEntries.reduce((sum, [, n]) => sum + n, 0);
  const board = useBoard(debounced, platform, applied);
  const cvs = useCvOptions();
  const list = useApplicationList(debounced, statuses, page, platform, applied);
  const totalPages = list.data ? Math.ceil(list.data.total / list.data.page_size) : 0;

  const exportAs = (format: 'pdf' | 'docx') => {
    downloadFile('/applications/export', `applications.${format}`, { format }).catch(
      (error: unknown) => notifyError(errorMessage(error)),
    );
  };

  return (
    <Stack>
      <PageHeader
        title={t('title')}
        description={t('subtitle')}
        actions={
          <>
            <Button
              variant="light"
              leftSection={<IconFileTypePdf size={16} />}
              onClick={() => exportAs('pdf')}
            >
              PDF
            </Button>
            <Button
              variant="light"
              leftSection={<IconFileTypeDocx size={16} />}
              onClick={() => exportAs('docx')}
            >
              DOCX
            </Button>
            <Button leftSection={<IconPlus size={16} />} onClick={newModal.open}>
              {t('new.button')}
            </Button>
          </>
        }
      />
      <Group>
        <SegmentedControl
          value={view}
          onChange={setView}
          data={[
            { value: 'board', label: t('views.board') },
            { value: 'list', label: t('views.list') },
          ]}
        />
        <TextInput
          placeholder={t('search')}
          leftSection={<IconSearch size={16} />}
          value={search}
          onChange={(e) => setSearch(e.currentTarget.value)}
          w={280}
        />
        <DatePickerInput
          type="range"
          allowSingleDateInRange
          clearable
          placeholder={t('filterApplied')}
          leftSection={<IconCalendar size={16} />}
          value={applied}
          onChange={(value) => {
            setApplied([value[0] ?? null, value[1] ?? null]);
            setPage(1);
          }}
          w={260}
        />
        {view === 'list' && (
          <MultiSelect
            placeholder={t('filterStatus')}
            data={STATUSES.map((s) => ({ value: s, label: t(`statuses.${s}`) }))}
            value={statuses}
            onChange={(v) => {
              setStatuses(v);
              setPage(1);
            }}
            w={300}
          />
        )}
      </Group>
      {platformEntries.length > 1 && (
        <Group gap="xs">
          <Text size="sm" c="dimmed">
            {t('platformFilter')}
          </Text>
          <Chip.Group
            value={platform ?? 'all'}
            onChange={(value) => setPlatform(value === 'all' ? null : value)}
          >
            <Chip value="all" size="sm">
              {t('allPlatforms', { count: allCount })}
            </Chip>
            {platformEntries.map(([name, count]) => (
              <Chip key={name} value={name} size="sm">
                {t('platformCount', {
                  name: t(`platforms.${name}`, { defaultValue: name }),
                  count,
                })}
              </Chip>
            ))}
          </Chip.Group>
        </Group>
      )}
      <ErrorAlert error={board.error ?? list.error} />
      {view === 'board' ? (
        board.data ? (
          <KanbanBoard board={board.data} onOpen={setOpenId} />
        ) : (
          <FullPageLoader />
        )
      ) : (
        <Paper withBorder>
          <Table.ScrollContainer minWidth={760}>
            <Table highlightOnHover verticalSpacing="sm">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>{t('table.job')}</Table.Th>
                  <Table.Th>{t('table.platform')}</Table.Th>
                  <Table.Th>{t('table.cv')}</Table.Th>
                  <Table.Th>{t('table.status')}</Table.Th>
                  <Table.Th>{t('table.match')}</Table.Th>
                  <Table.Th>{t('table.applied')}</Table.Th>
                  <Table.Th>{t('table.updated')}</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {list.data?.items.map((a) => (
                  <Table.Tr
                    key={a.id}
                    style={{ cursor: 'pointer' }}
                    onClick={() => setOpenId(a.id)}
                  >
                    <Table.Td>
                      <Text size="sm" fw={500}>
                        {a.job.title}
                      </Text>
                      <Text size="xs" c="dimmed">
                        {a.job.company}
                      </Text>
                    </Table.Td>
                    <Table.Td tt="capitalize">{a.platform}</Table.Td>
                    <Table.Td>
                      <Text size="xs" lineClamp={1}>
                        {(a.cv_document_id && cvs.names.get(a.cv_document_id)) ?? '—'}
                      </Text>
                    </Table.Td>
                    <Table.Td>
                      <Badge variant="light">{t(`statuses.${a.status}`)}</Badge>
                    </Table.Td>
                    <Table.Td>{a.match_score ?? '—'}</Table.Td>
                    <Table.Td>{formatDateTime(a.applied_at)}</Table.Td>
                    <Table.Td>{formatDateTime(a.updated_at)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
          {list.data?.items.length === 0 && (
            <Text c="dimmed" ta="center" p="lg" size="sm">
              {t('empty')}
            </Text>
          )}
        </Paper>
      )}
      {view === 'list' && totalPages > 1 && (
        <Group justify="flex-end">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
      <ApplicationDrawer applicationId={openId} onClose={() => setOpenId(null)} />
      <NewApplicationModal opened={newOpened} onClose={newModal.close} />
    </Stack>
  );
};

export default ApplicationsPage;
