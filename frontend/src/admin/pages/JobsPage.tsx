import {
  Badge,
  Button,
  Code,
  Group,
  Pagination,
  Paper,
  SegmentedControl,
  Stack,
  Table,
  Text,
  Title,
} from '@mantine/core';
import { IconPlayerPlay } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime, formatMs } from '@/shared/lib/format';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { useJobRuns, useJobs, useRunJob } from '../ai/api';

const STATUS_COLOR = { succeeded: 'green', failed: 'red', running: 'blue' } as const;

const JobsPage = () => {
  const { t } = useTranslation('admin');
  const errorMessage = useErrorMessage();
  const jobs = useJobs();
  const [status, setStatus] = useState('all');
  const [page, setPage] = useState(1);
  const runs = useJobRuns(status === 'all' ? null : status, page);
  const run = useRunJob();
  const totalPages = runs.data ? Math.ceil(runs.data.total / runs.data.page_size) : 0;

  return (
    <Stack>
      <PageHeader title={t('jobs.title')} description={t('jobs.subtitle')} />
      <Paper withBorder p="md">
        <Title order={5} mb="sm">
          {t('jobs.registered')}
        </Title>
        <Table verticalSpacing="sm">
          <Table.Tbody>
            {jobs.data?.map((job) => (
              <Table.Tr key={job.name}>
                <Table.Td fw={500}>{job.name}</Table.Td>
                <Table.Td>
                  {job.last_status ? (
                    <Badge color={STATUS_COLOR[job.last_status]} variant="light">
                      {t(`jobs.status.${job.last_status}`)}
                    </Badge>
                  ) : (
                    <Text size="sm" c="dimmed">
                      {t('jobs.neverRun')}
                    </Text>
                  )}
                </Table.Td>
                <Table.Td>{formatDateTime(job.last_started_at)}</Table.Td>
                <Table.Td>
                  <Button
                    size="xs"
                    variant="light"
                    leftSection={<IconPlayerPlay size={14} />}
                    loading={run.isPending && run.variables === job.name}
                    onClick={() => {
                      run.mutate(job.name, {
                        onSuccess: (r) =>
                          r.succeeded
                            ? notifySuccess(t('jobs.ran'))
                            : notifyError(t('jobs.failedRun')),
                        onError: (error) => notifyError(errorMessage(error)),
                      });
                    }}
                  >
                    {t('jobs.runNow')}
                  </Button>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        <Text size="xs" c="dimmed" mt="xs">
          {t('jobs.workerHint')}
        </Text>
      </Paper>
      <Group justify="space-between">
        <Title order={5}>{t('jobs.history')}</Title>
        <SegmentedControl
          size="xs"
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          data={['all', 'failed', 'succeeded', 'running'].map((s) => ({
            value: s,
            label: t(`jobs.status.${s}`),
          }))}
        />
      </Group>
      <Paper withBorder>
        <Table verticalSpacing="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('jobs.job')}</Table.Th>
              <Table.Th>{t('jobs.trigger')}</Table.Th>
              <Table.Th>{t('jobs.started')}</Table.Th>
              <Table.Th>{t('jobs.duration')}</Table.Th>
              <Table.Th>{t('fields.status')}</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {runs.data?.items.map((r) => (
              <Table.Tr key={r.id}>
                <Table.Td>{r.name}</Table.Td>
                <Table.Td>{r.trigger}</Table.Td>
                <Table.Td>{formatDateTime(r.started_at)}</Table.Td>
                <Table.Td>{r.duration_ms !== null ? formatMs(r.duration_ms) : '—'}</Table.Td>
                <Table.Td>
                  <Badge color={STATUS_COLOR[r.status]} variant="light">
                    {t(`jobs.status.${r.status}`)}
                  </Badge>
                  {r.error && (
                    <Code block mt={4} fz="xs">
                      {r.error}
                    </Code>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Paper>
      {totalPages > 1 && (
        <Group justify="flex-end">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
    </Stack>
  );
};

export default JobsPage;
