import {
  Anchor,
  Badge,
  Code,
  Collapse,
  Group,
  Pagination,
  Paper,
  SegmentedControl,
  Select,
  Stack,
  Table,
  Tabs,
  Text,
} from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import {
  IconAlertTriangle,
  IconArrowDownLeft,
  IconArrowUpRight,
  IconChevronDown,
  IconChevronRight,
} from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router';
import type { EmailMessage } from '@/features/email/api';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import {
  PAGE_SIZE,
  useActivity,
  useAllEmails,
  type ActivityEntry,
  type Category,
  type Source,
} from '../api';

const CATEGORIES: Category[] = [
  'application',
  'email',
  'auto_apply',
  'agent',
  'access',
  'settings',
];
const SOURCES: Source[] = ['app', 'assistant', 'mcp', 'auto-apply'];
const SOURCE_COLOR: Record<Source, string> = {
  app: 'gray',
  assistant: 'violet',
  mcp: 'blue',
  'auto-apply': 'teal',
};

const text = (value: unknown): string => {
  if (value === null || value === undefined) return '';
  if (Array.isArray(value)) return value.map(text).join(', ');
  return typeof value === 'string' ? value : JSON.stringify(value);
};

const ActivityRow = ({ entry }: { entry: ActivityEntry }) => {
  const { t } = useTranslation('activity');
  const [open, { toggle }] = useDisclosure(false);
  const values = Object.fromEntries(
    Object.entries(entry.changes).map(([key, value]) => [key, text(value)]),
  );
  const failed = entry.action === 'email.failed' || entry.changes.ok === false;
  const summary = t(`actions.${entry.action}`, {
    ...values,
    defaultValue: entry.action,
    interpolation: { escapeValue: false },
  });
  const source = entry.changes.source ?? 'app';
  const details = Object.fromEntries(
    Object.entries(entry.changes).filter(([key]) => key !== 'source'),
  );
  return (
    <>
      <Table.Tr style={{ cursor: 'pointer' }} onClick={toggle}>
        <Table.Td w={28}>
          {open ? <IconChevronDown size={14} /> : <IconChevronRight size={14} />}
        </Table.Td>
        <Table.Td w={170}>
          <Text size="xs" c="dimmed">
            {formatDateTime(entry.created_at)}
          </Text>
        </Table.Td>
        <Table.Td>
          <Group gap={6} wrap="nowrap">
            {failed && <IconAlertTriangle size={14} color="var(--mantine-color-red-6)" />}
            <Text size="sm" c={failed ? 'red' : undefined}>
              {summary}
            </Text>
          </Group>
        </Table.Td>
        <Table.Td w={120}>
          <Badge variant="light" color={SOURCE_COLOR[source]}>
            {t(`sources.${source}`, { defaultValue: source })}
          </Badge>
        </Table.Td>
      </Table.Tr>
      {open && (
        <Table.Tr>
          <Table.Td />
          <Table.Td colSpan={3}>
            <Collapse expanded={open}>
              <Code block fz="xs">
                {JSON.stringify({ action: entry.action, ...details }, null, 2)}
              </Code>
            </Collapse>
          </Table.Td>
        </Table.Tr>
      )}
    </>
  );
};

const ActivityTab = () => {
  const { t } = useTranslation('activity');
  const [page, setPage] = useState(1);
  const [category, setCategory] = useState<Category | null>(null);
  const [source, setSource] = useState<Source | null>(null);
  const activity = useActivity({ page, category, source });
  const totalPages = activity.data ? Math.ceil(activity.data.total / PAGE_SIZE) : 0;

  return (
    <Stack>
      <Group>
        <Select
          w={220}
          placeholder={t('filters.allCategories')}
          clearable
          value={category}
          onChange={(value) => {
            setCategory(value);
            setPage(1);
          }}
          data={CATEGORIES.map((value) => ({ value, label: t(`categories.${value}`) }))}
        />
        <Select
          w={200}
          placeholder={t('filters.allSources')}
          clearable
          value={source}
          onChange={(value) => {
            setSource(value);
            setPage(1);
          }}
          data={SOURCES.map((value) => ({ value, label: t(`sources.${value}`) }))}
        />
        {activity.data && (
          <Text size="sm" c="dimmed">
            {t('total', { count: activity.data.total })}
          </Text>
        )}
      </Group>
      <ErrorAlert error={activity.error} />
      <Paper withBorder>
        <Table verticalSpacing="xs" highlightOnHover>
          <Table.Tbody>
            {activity.data?.items.map((entry) => (
              <ActivityRow key={entry.id} entry={entry} />
            ))}
          </Table.Tbody>
        </Table>
        {activity.data?.items.length === 0 && (
          <Text c="dimmed" size="sm" p="md" ta="center">
            {t('empty')}
          </Text>
        )}
      </Paper>
      {totalPages > 1 && (
        <Group justify="center">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
    </Stack>
  );
};

type EmailFilter = 'all' | 'sent' | 'received' | 'failed' | 'draft';
const STATUS_COLOR: Record<EmailMessage['status'], string> = {
  sent: 'green',
  received: 'blue',
  failed: 'red',
  draft: 'gray',
};

const EmailRow = ({ message }: { message: EmailMessage }) => {
  const { t } = useTranslation('activity');
  const [open, { toggle }] = useDisclosure(false);
  const incoming = message.direction === 'in';
  const who = incoming
    ? message.from_address
    : message.to.map((r) => r.email).join(', ') || t('emails.noRecipient');
  const when = message.sent_at ?? message.received_at ?? message.created_at;
  return (
    <>
      <Table.Tr style={{ cursor: 'pointer' }} onClick={toggle}>
        <Table.Td w={28}>
          {incoming ? (
            <IconArrowDownLeft size={16} color="var(--mantine-color-blue-6)" />
          ) : (
            <IconArrowUpRight size={16} color="var(--mantine-color-green-6)" />
          )}
        </Table.Td>
        <Table.Td w={170}>
          <Text size="xs" c="dimmed">
            {formatDateTime(when)}
          </Text>
        </Table.Td>
        <Table.Td>
          <Text size="sm" fw={500} lineClamp={1}>
            {message.subject || t('emails.noSubject')}
          </Text>
          <Text size="xs" c="dimmed" lineClamp={1}>
            {incoming ? t('emails.from', { who }) : t('emails.to', { who })}
          </Text>
        </Table.Td>
        <Table.Td w={140}>
          {message.application_id && (
            <Anchor
              component={Link}
              to={paths.applications}
              size="xs"
              onClick={(e) => e.stopPropagation()}
            >
              {t('emails.linked')}
            </Anchor>
          )}
        </Table.Td>
        <Table.Td w={100}>
          <Badge variant="light" color={STATUS_COLOR[message.status]}>
            {t(`emails.status.${message.status}`)}
          </Badge>
        </Table.Td>
      </Table.Tr>
      {open && (
        <Table.Tr>
          <Table.Td />
          <Table.Td colSpan={4}>
            <Stack gap={4}>
              {message.error && (
                <Text size="xs" c="red">
                  {message.error}
                </Text>
              )}
              <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
                {message.body}
              </Text>
              {message.attachment_ids.length > 0 && (
                <Text size="xs" c="dimmed">
                  {t('emails.attachments', { count: message.attachment_ids.length })}
                </Text>
              )}
            </Stack>
          </Table.Td>
        </Table.Tr>
      )}
    </>
  );
};

const EmailsTab = () => {
  const { t } = useTranslation('activity');
  const emails = useAllEmails();
  const [filter, setFilter] = useState<EmailFilter>('all');
  const items = (emails.data ?? []).filter((m) => filter === 'all' || m.status === filter);
  const count = (status: EmailFilter) =>
    (emails.data ?? []).filter((m) => status === 'all' || m.status === status).length;

  return (
    <Stack>
      <SegmentedControl
        w="fit-content"
        value={filter}
        onChange={(value) => setFilter(value)}
        data={(['all', 'sent', 'received', 'failed', 'draft'] as EmailFilter[]).map((value) => ({
          value,
          label: `${t(`emails.filter.${value}`)} (${count(value)})`,
        }))}
      />
      <ErrorAlert error={emails.error} />
      <Paper withBorder>
        <Table verticalSpacing="xs" highlightOnHover>
          <Table.Tbody>
            {items.map((message) => (
              <EmailRow key={message.id} message={message} />
            ))}
          </Table.Tbody>
        </Table>
        {emails.data && items.length === 0 && (
          <Text c="dimmed" size="sm" p="md" ta="center">
            {t('emails.empty')}
          </Text>
        )}
      </Paper>
    </Stack>
  );
};

const ActivityPage = () => {
  const { t } = useTranslation('activity');
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'emails' ? 'emails' : 'log';
  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Tabs
        value={tab}
        onChange={(value) =>
          setParams(value === 'emails' ? { tab: 'emails' } : {}, { replace: true })
        }
        keepMounted={false}
      >
        <Tabs.List mb="md">
          <Tabs.Tab value="log">{t('tabs.log')}</Tabs.Tab>
          <Tabs.Tab value="emails">{t('tabs.emails')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="log">
          <ActivityTab />
        </Tabs.Panel>
        <Tabs.Panel value="emails">
          <EmailsTab />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
};

export default ActivityPage;
