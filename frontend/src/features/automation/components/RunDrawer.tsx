import {
  Anchor,
  Badge,
  Button,
  Checkbox,
  Code,
  Drawer,
  Group,
  ScrollArea,
  Stack,
  Table,
  Text,
} from '@mantine/core';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { useCancelRun, useDecide, useRun, type ItemDecision, type RunStatus } from '../api';

const STATUS_COLOR: Record<RunStatus, string> = {
  queued: 'gray',
  running: 'blue',
  awaiting_approval: 'yellow',
  completed: 'green',
  failed: 'red',
  cancelled: 'gray',
};

const DECISION_COLOR: Record<ItemDecision, string> = {
  pending: 'yellow',
  approved: 'blue',
  applied: 'green',
  skipped: 'gray',
  rejected: 'gray',
  needs_input: 'orange',
  error: 'red',
};

export const RunStatusBadge = ({ status }: { status: RunStatus }) => {
  const { t } = useTranslation('automation');
  return <Badge color={STATUS_COLOR[status]}>{t(`runs.status.${status}`)}</Badge>;
};

interface Props {
  runId: string | null;
  onClose: () => void;
}

export const RunDrawer = ({ runId, onClose }: Props) => {
  const { t } = useTranslation('automation');
  const errorMessage = useErrorMessage();
  const run = useRun(runId);
  const decide = useDecide();
  const cancel = useCancelRun();
  const [selected, setSelected] = useState<string[]>([]);
  const data = run.data;
  const pending = data?.items.filter((i) => i.decision === 'pending') ?? [];
  const awaiting = data?.status === 'awaiting_approval';

  const submitDecisions = (approve: boolean) => {
    if (!data) return;
    const reject = approve ? [] : selected;
    decide.mutate(
      { id: data.id, approve: approve ? selected : [], reject },
      {
        onSuccess: () => {
          notifySuccess(t('runs.decided'));
          setSelected([]);
        },
        onError: (error) => notifyError(errorMessage(error)),
      },
    );
  };

  return (
    <Drawer opened={!!runId} onClose={onClose} title={t('runs.detail')} size="xl" position="right">
      <ErrorAlert error={run.error} />
      {data && (
        <Stack>
          <Group justify="space-between">
            <Group gap="xs">
              <RunStatusBadge status={data.status} />
              {data.dry_run && <Badge variant="outline">{t('runs.dryRun')}</Badge>}
              <Text size="sm" c="dimmed">
                {formatDateTime(data.created_at)}
              </Text>
            </Group>
            {(data.status === 'queued' ||
              data.status === 'running' ||
              data.status === 'awaiting_approval') && (
              <Button
                variant="subtle"
                color="red"
                size="xs"
                loading={cancel.isPending}
                onClick={() => cancel.mutate(data.id)}
              >
                {t('runs.cancel')}
              </Button>
            )}
          </Group>
          <Text size="sm">
            {t('runs.stats', {
              applied: data.stats.applied ?? 0,
              skipped: data.stats.skipped ?? 0,
              pending: pending.length,
              errors: data.stats.errors ?? 0,
            })}
          </Text>
          {data.error && <ErrorAlert error={new Error(data.error)} />}
          {awaiting && pending.length > 0 && (
            <Group>
              <Button
                size="xs"
                disabled={!selected.length}
                loading={decide.isPending}
                onClick={() => submitDecisions(true)}
              >
                {t('runs.approveSelected')}
              </Button>
              <Button
                size="xs"
                variant="default"
                disabled={!selected.length}
                loading={decide.isPending}
                onClick={() => submitDecisions(false)}
              >
                {t('runs.rejectSelected')}
              </Button>
            </Group>
          )}
          <Text fw={500}>{t('runs.items')}</Text>
          <Table.ScrollContainer minWidth={640}>
            <Table verticalSpacing="xs">
              <Table.Tbody>
                {data.items.map((item) => (
                  <Table.Tr key={item.id}>
                    {awaiting && (
                      <Table.Td w={32}>
                        {item.decision === 'pending' && (
                          <Checkbox
                            checked={selected.includes(item.id)}
                            onChange={(e) => {
                              const checked = e.currentTarget.checked;
                              setSelected((current) =>
                                checked
                                  ? [...current, item.id]
                                  : current.filter((id) => id !== item.id),
                              );
                            }}
                          />
                        )}
                      </Table.Td>
                    )}
                    <Table.Td>
                      <Anchor href={item.url} target="_blank" rel="noreferrer" fw={500} size="sm">
                        {item.title}
                      </Anchor>
                      <Text size="xs" c="dimmed">
                        {item.company}
                        {item.location ? ` · ${item.location}` : ''}
                        {item.salary ? ` · ${item.salary}` : ''} · {item.rule_name}
                      </Text>
                      {item.reason && (
                        <Text size="xs" c="dimmed">
                          {item.reason}
                        </Text>
                      )}
                      {item.questions.length > 0 && (
                        <Text size="xs" c="orange">
                          {t('runs.questions')} {item.questions.join(' · ')}
                        </Text>
                      )}
                    </Table.Td>
                    <Table.Td w={140}>
                      <Badge color={DECISION_COLOR[item.decision]} variant="light">
                        {t(`runs.decision.${item.decision}`)}
                      </Badge>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
          <Text fw={500}>{t('runs.log')}</Text>
          <ScrollArea h={220}>
            <Code block>{data.log.join('\n') || '…'}</Code>
          </ScrollArea>
        </Stack>
      )}
    </Drawer>
  );
};
