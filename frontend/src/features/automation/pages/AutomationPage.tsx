import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  Checkbox,
  Code,
  Group,
  NumberInput,
  Paper,
  Stack,
  Switch,
  Table,
  Tabs,
  Text,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useDisclosure } from '@mantine/hooks';
import {
  IconInfoCircle,
  IconPencil,
  IconPlayerPlay,
  IconPlus,
  IconTrash,
} from '@tabler/icons-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { useDocuments } from '@/features/documents/api';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  useAutomationSettings,
  useDeleteRule,
  useRules,
  useRuns,
  useSaveRule,
  useSaveSettings,
  useStartRun,
  type Rule,
} from '../api';
import { RuleModal } from '../components/RuleModal';
import { RunDrawer, RunStatusBadge } from '../components/RunDrawer';

const TABS = ['rules', 'runs', 'settings'] as const;
type Tab = (typeof TABS)[number];

const RulesTab = () => {
  const { t } = useTranslation('automation');
  const errorMessage = useErrorMessage();
  const rules = useRules();
  const cvs = useDocuments({ kind: 'cv', page_size: 50 });
  const save = useSaveRule();
  const remove = useDeleteRule();
  const [opened, modal] = useDisclosure();
  const [editing, setEditing] = useState<Rule | undefined>();
  const cvName = (id: string | null) =>
    id ? (cvs.data?.items.find((d) => d.id === id)?.name ?? '…') : t('rules.fields.cvNone');

  const open = (rule?: Rule) => {
    setEditing(rule);
    modal.open();
  };

  return (
    <Stack>
      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={16} />} onClick={() => open()}>
          {t('rules.new')}
        </Button>
      </Group>
      <ErrorAlert error={rules.error} />
      <Paper withBorder>
        <Table.ScrollContainer minWidth={760}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('rules.columns.name')}</Table.Th>
                <Table.Th>{t('rules.columns.keywords')}</Table.Th>
                <Table.Th>{t('rules.columns.location')}</Table.Th>
                <Table.Th>{t('rules.columns.cv')}</Table.Th>
                <Table.Th>{t('rules.columns.mode')}</Table.Th>
                <Table.Th>{t('rules.columns.perDay')}</Table.Th>
                <Table.Th w={110} />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {rules.data?.map((rule) => (
                <Table.Tr key={rule.id}>
                  <Table.Td>
                    <Text fw={500} size="sm">
                      {rule.name}
                    </Text>
                  </Table.Td>
                  <Table.Td>
                    <Group gap={4}>
                      {rule.keywords.map((k) => (
                        <Badge key={k} variant="light">
                          {k}
                        </Badge>
                      ))}
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    {rule.location} · {rule.radius_km} km
                  </Table.Td>
                  <Table.Td>{cvName(rule.cv_document_id)}</Table.Td>
                  <Table.Td>
                    {rule.apply_mode === 'auto_submit'
                      ? t('rules.fields.autoSubmit')
                      : t('rules.fields.approveFirst')}
                  </Table.Td>
                  <Table.Td>{rule.max_per_day}</Table.Td>
                  <Table.Td>
                    <Group gap={4} wrap="nowrap">
                      <Switch
                        size="xs"
                        checked={rule.enabled}
                        onChange={(e) =>
                          save.mutate({
                            id: rule.id,
                            input: { ...rule, enabled: e.currentTarget.checked },
                          })
                        }
                      />
                      <ActionIcon variant="subtle" onClick={() => open(rule)}>
                        <IconPencil size={16} />
                      </ActionIcon>
                      <ActionIcon
                        variant="subtle"
                        color="red"
                        onClick={() => {
                          if (window.confirm(t('rules.confirmDelete')))
                            remove.mutate(rule.id, {
                              onSuccess: () => notifySuccess(t('rules.deleted')),
                              onError: (error) => notifyError(errorMessage(error)),
                            });
                        }}
                      >
                        <IconTrash size={16} />
                      </ActionIcon>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {rules.data?.length === 0 && (
          <Text c="dimmed" size="sm" p="xl" ta="center">
            {t('rules.empty')}
          </Text>
        )}
      </Paper>
      <RuleModal key={editing?.id ?? 'new'} opened={opened} onClose={modal.close} rule={editing} />
    </Stack>
  );
};

const RunsTab = () => {
  const { t } = useTranslation('automation');
  const errorMessage = useErrorMessage();
  const [dryRun, setDryRun] = useState(false);
  const [openRun, setOpenRun] = useState<string | null>(null);
  const runs = useRuns({ page: 1, page_size: 20 });
  const start = useStartRun();

  return (
    <Stack>
      <Group justify="space-between">
        <Checkbox
          label={t('runs.dryRun')}
          checked={dryRun}
          onChange={(e) => setDryRun(e.currentTarget.checked)}
        />
        <Button
          leftSection={<IconPlayerPlay size={16} />}
          loading={start.isPending}
          onClick={() =>
            start.mutate(
              { dry_run: dryRun },
              {
                onSuccess: (run) => {
                  notifySuccess(t('runs.started'));
                  setOpenRun(run.id);
                },
                onError: (error) => notifyError(errorMessage(error)),
              },
            )
          }
        >
          {t('runs.start')}
        </Button>
      </Group>
      <ErrorAlert error={runs.error} />
      <Paper withBorder>
        <Table highlightOnHover verticalSpacing="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('runs.columns.started')}</Table.Th>
              <Table.Th>{t('runs.columns.status')}</Table.Th>
              <Table.Th>{t('runs.columns.trigger')}</Table.Th>
              <Table.Th>{t('runs.columns.results')}</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {runs.data?.items.map((run) => (
              <Table.Tr
                key={run.id}
                style={{ cursor: 'pointer' }}
                onClick={() => setOpenRun(run.id)}
              >
                <Table.Td>{formatDateTime(run.created_at)}</Table.Td>
                <Table.Td>
                  <RunStatusBadge status={run.status} />
                </Table.Td>
                <Table.Td>
                  {run.trigger}
                  {run.dry_run ? ' · dry run' : ''}
                </Table.Td>
                <Table.Td>
                  {t('runs.stats', {
                    applied: run.stats.applied ?? 0,
                    skipped: run.stats.skipped ?? 0,
                    pending: run.stats.pending ?? 0,
                    errors: run.stats.errors ?? 0,
                  })}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {runs.data?.items.length === 0 && (
          <Text c="dimmed" size="sm" p="xl" ta="center">
            {t('runs.empty')}
          </Text>
        )}
      </Paper>
      <RunDrawer runId={openRun} onClose={() => setOpenRun(null)} />
    </Stack>
  );
};

const SettingsTab = () => {
  const { t } = useTranslation('automation');
  const errorMessage = useErrorMessage();
  const settings = useAutomationSettings();
  const save = useSaveSettings();
  const form = useForm({ initialValues: { cdp_url: '', daily_cap: 10 } });
  useEffect(() => {
    if (settings.data) {
      form.setValues({ cdp_url: settings.data.cdp_url, daily_cap: settings.data.daily_cap });
      form.resetDirty();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settings.data]);

  return (
    <form
      onSubmit={form.onSubmit((values) =>
        save.mutate(values, {
          onSuccess: () => notifySuccess(t('settings.saved')),
          onError: (error) => notifyError(errorMessage(error)),
        }),
      )}
    >
      <Stack maw={640}>
        <Text fw={500}>{t('settings.title')}</Text>
        <Text size="sm" c="dimmed">
          {t('settings.help')}
        </Text>
        <Code block>{t('settings.command')}</Code>
        <ErrorAlert error={settings.error} />
        <TextInput label={t('settings.cdpUrl')} {...form.getInputProps('cdp_url')} />
        <NumberInput
          label={t('settings.dailyCap')}
          min={1}
          max={100}
          {...form.getInputProps('daily_cap')}
        />
        <Text size="sm">
          {t('settings.appliedToday', { count: settings.data?.applied_today ?? 0 })}
        </Text>
        <Group justify="flex-end">
          <Button type="submit" loading={save.isPending}>
            {t('settings.save')}
          </Button>
        </Group>
      </Stack>
    </form>
  );
};

const AutomationPage = () => {
  const { t } = useTranslation('automation');
  const [params, setParams] = useSearchParams();
  const requested = params.get('tab');
  const tab: Tab = TABS.includes(requested as Tab) ? (requested as Tab) : 'rules';

  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Alert variant="light" icon={<IconInfoCircle size={18} />}>
        {t('legalNote')}
      </Alert>
      <Tabs
        value={tab}
        onChange={(value) =>
          setParams(value && value !== 'rules' ? { tab: value } : {}, { replace: true })
        }
        keepMounted={false}
      >
        <Tabs.List mb="md">
          {TABS.map((key) => (
            <Tabs.Tab key={key} value={key}>
              {t(`tabs.${key}`)}
            </Tabs.Tab>
          ))}
        </Tabs.List>
        <Tabs.Panel value="rules">
          <RulesTab />
        </Tabs.Panel>
        <Tabs.Panel value="runs">
          <RunsTab />
        </Tabs.Panel>
        <Tabs.Panel value="settings">
          <SettingsTab />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
};

export default AutomationPage;
