import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  Code,
  Collapse,
  Grid,
  Group,
  Loader,
  NavLink,
  Paper,
  ScrollArea,
  SegmentedControl,
  Select,
  Stack,
  Tabs,
  Text,
  Textarea,
  ThemeIcon,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useDisclosure } from '@mantine/hooks';
import {
  IconAlertTriangle,
  IconPlus,
  IconSend,
  IconTool,
  IconTrash,
  IconUser,
  IconRobot,
} from '@tabler/icons-react';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  useCreateThread,
  useDeleteThread,
  usePrefs,
  useSavePrefs,
  useSendMessage,
  useThread,
  useThreads,
  type ChatEvent,
  type Effort,
  type PrefsInput,
} from '../api';

const EventRow = ({ event }: { event: ChatEvent }) => {
  const { t } = useTranslation('assistant');
  const [open, { toggle }] = useDisclosure(false);
  if (event.kind === 'user' || event.kind === 'assistant') {
    const mine = event.kind === 'user';
    return (
      <Group justify={mine ? 'flex-end' : 'flex-start'} align="flex-start" wrap="nowrap">
        {!mine && (
          <ThemeIcon variant="light" radius="xl">
            <IconRobot size={16} />
          </ThemeIcon>
        )}
        <Paper
          p="sm"
          radius="md"
          maw="80%"
          bg={mine ? 'var(--mantine-color-blue-light)' : 'var(--mantine-color-default-hover)'}
        >
          <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
            {event.text}
          </Text>
        </Paper>
        {mine && (
          <ThemeIcon variant="light" radius="xl" color="gray">
            <IconUser size={16} />
          </ThemeIcon>
        )}
      </Group>
    );
  }
  if (event.kind === 'tool_result') {
    return null;
  }
  const failed = event.kind === 'tool_error' || event.kind === 'error';
  return (
    <Stack gap={2} pl={40}>
      <Group gap={6} style={{ cursor: 'pointer' }} onClick={toggle}>
        {failed ? (
          <IconAlertTriangle size={14} color="var(--mantine-color-red-6)" />
        ) : (
          <IconTool size={14} color="var(--mantine-color-dimmed)" />
        )}
        <Text size="xs" c={failed ? 'red' : 'dimmed'}>
          {event.kind === 'tool_call'
            ? t('chat.toolCall', { tool: event.tool })
            : event.kind === 'tool_error'
              ? t('chat.toolError', { tool: event.tool })
              : event.text}
        </Text>
      </Group>
      {event.kind !== 'error' && (
        <Collapse expanded={open}>
          <Code block fz="xs">
            {event.text}
          </Code>
        </Collapse>
      )}
    </Stack>
  );
};

const ChatTab = () => {
  const { t } = useTranslation('assistant');
  const errorMessage = useErrorMessage();
  const threads = useThreads();
  const create = useCreateThread();
  const remove = useDeleteThread();
  const send = useSendMessage();
  const [selectedId, setActiveId] = useState<string | null>(null);
  const activeId = selectedId ?? threads.data?.[0]?.id ?? null;
  const [text, setText] = useState('');
  const thread = useThread(activeId);
  const viewport = useRef<HTMLDivElement>(null);
  const working = thread.data?.status === 'working';

  useEffect(() => {
    viewport.current?.scrollTo({ top: viewport.current.scrollHeight, behavior: 'smooth' });
  }, [thread.data?.events.length]);

  const submit = async (message: string) => {
    const body = message.trim();
    if (!body) return;
    let id = activeId;
    if (!id) {
      const created = await create.mutateAsync();
      id = created.id;
      setActiveId(id);
    }
    send.mutate(
      { id, text: body },
      { onSuccess: () => setText(''), onError: (error) => notifyError(errorMessage(error)) },
    );
  };

  const examples = [t('chat.example1'), t('chat.example2'), t('chat.example3'), t('chat.example4')];

  return (
    <Grid>
      <Grid.Col span={{ base: 12, md: 3 }}>
        <Stack gap="xs">
          <Button
            leftSection={<IconPlus size={16} />}
            variant="light"
            loading={create.isPending}
            onClick={() =>
              create.mutate(undefined, { onSuccess: (created) => setActiveId(created.id) })
            }
          >
            {t('threads.new')}
          </Button>
          <ScrollArea.Autosize mah="calc(100dvh - 300px)">
            {threads.data?.map((item) => (
              <NavLink
                key={item.id}
                active={item.id === activeId}
                label={item.title}
                description={formatDateTime(item.updated_at)}
                onClick={() => setActiveId(item.id)}
                rightSection={
                  item.status === 'working' ? (
                    <Loader size="xs" />
                  ) : (
                    <ActionIcon
                      size="sm"
                      variant="subtle"
                      color="red"
                      aria-label={t('threads.delete')}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (window.confirm(t('threads.confirmDelete'))) {
                          remove.mutate(item.id);
                          if (item.id === activeId) setActiveId(null);
                        }
                      }}
                    >
                      <IconTrash size={14} />
                    </ActionIcon>
                  )
                }
              />
            ))}
            {threads.data?.length === 0 && (
              <Text size="sm" c="dimmed" p="sm">
                {t('threads.empty')}
              </Text>
            )}
          </ScrollArea.Autosize>
        </Stack>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 9 }}>
        <Paper withBorder p="md" h="calc(100dvh - 240px)" mih={360}>
          <Stack h="100%" gap="sm">
            <ScrollArea style={{ flex: 1, minHeight: 0 }} viewportRef={viewport}>
              <Stack gap="sm" pr="sm">
                <ErrorAlert error={thread.error} />
                {!thread.data?.events.length && (
                  <Stack gap="xs" align="flex-start" p="md">
                    <Text c="dimmed">{t('chat.start')}</Text>
                    <Text size="sm" fw={500}>
                      {t('chat.examples')}
                    </Text>
                    {examples.map((example) => (
                      <Button
                        key={example}
                        variant="default"
                        size="xs"
                        onClick={() => void submit(example)}
                        disabled={working || send.isPending}
                      >
                        {example}
                      </Button>
                    ))}
                  </Stack>
                )}
                {thread.data?.events.map((event, index) => (
                  <EventRow key={`${event.at}-${index}`} event={event} />
                ))}
                {working && (
                  <Group gap="xs" pl={40}>
                    <Loader size="xs" />
                    <Text size="sm" c="dimmed">
                      {t('chat.working')}
                    </Text>
                  </Group>
                )}
                {thread.data?.status === 'error' && thread.data.error && (
                  <Alert color="red" icon={<IconAlertTriangle size={16} />} title={t('chat.error')}>
                    {thread.data.error}
                  </Alert>
                )}
              </Stack>
            </ScrollArea>
            <Group align="flex-end" wrap="nowrap">
              <Textarea
                style={{ flex: 1 }}
                autosize
                minRows={2}
                maxRows={8}
                placeholder={t('chat.placeholder')}
                value={text}
                disabled={working}
                onChange={(e) => setText(e.currentTarget.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void submit(text);
                  }
                }}
              />
              <Button
                leftSection={<IconSend size={16} />}
                loading={send.isPending || working}
                onClick={() => void submit(text)}
              >
                {t('chat.send')}
              </Button>
            </Group>
            {thread.data && thread.data.cost_usd > 0 && (
              <Text size="xs" c="dimmed" ta="right">
                {t('chat.cost', { cost: thread.data.cost_usd.toFixed(3) })}
              </Text>
            )}
          </Stack>
        </Paper>
      </Grid.Col>
    </Grid>
  );
};

const SettingsTab = () => {
  const { t } = useTranslation('assistant');
  const errorMessage = useErrorMessage();
  const prefs = usePrefs();
  const save = useSavePrefs();
  const [showBase, { toggle }] = useDisclosure(false);
  const form = useForm<PrefsInput>({
    initialValues: { instructions: '', model_tier: 'writing', effort: null },
  });

  useEffect(() => {
    if (prefs.data) {
      form.setValues({
        instructions: prefs.data.instructions,
        model_tier: prefs.data.model_tier,
        effort: prefs.data.effort,
      });
      form.resetDirty();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefs.data]);

  return (
    <form
      onSubmit={form.onSubmit((values) =>
        save.mutate(values, {
          onSuccess: () => notifySuccess(t('settings.saved')),
          onError: (error) => notifyError(errorMessage(error)),
        }),
      )}
    >
      <Stack maw={760}>
        <ErrorAlert error={prefs.error} />
        <Textarea
          label={t('settings.instructions')}
          description={t('settings.instructionsHint')}
          placeholder={t('settings.instructionsPlaceholder')}
          autosize
          minRows={6}
          maxRows={20}
          maxLength={6000}
          {...form.getInputProps('instructions')}
        />
        <div>
          <Text size="sm" fw={500} mb={4}>
            {t('settings.model')}
          </Text>
          <SegmentedControl
            value={form.values.model_tier}
            onChange={(value) => form.setFieldValue('model_tier', value)}
            data={[
              { value: 'writing', label: t('settings.quality') },
              { value: 'bulk', label: t('settings.fast') },
            ]}
          />
          {prefs.data && form.values.model_tier === prefs.data.model_tier && (
            <Text size="xs" c="dimmed" mt={4}>
              {t('settings.usingModel', { model: prefs.data.model })}
            </Text>
          )}
        </div>
        <Select
          label={t('settings.effort')}
          data={[
            {
              value: 'default',
              label: t('settings.effortDefault', {
                effort: prefs.data?.default_effort ?? 'medium',
              }),
            },
            ...(['low', 'medium', 'high'] as Effort[]).map((value) => ({
              value,
              label: t(`settings.effortOptions.${value}`),
            })),
          ]}
          value={form.values.effort ?? 'default'}
          onChange={(value) =>
            form.setFieldValue('effort', !value || value === 'default' ? null : value)
          }
          maw={320}
        />
        <div>
          <Button variant="subtle" size="xs" px={0} onClick={toggle}>
            {t('settings.basePrompt')}
          </Button>
          <Collapse expanded={showBase}>
            <Code block fz="xs">
              {prefs.data?.base_prompt}
            </Code>
          </Collapse>
        </div>
        <Group justify="flex-end">
          <Badge variant="light" color={form.isDirty() ? 'yellow' : 'gray'}>
            {form.isDirty() ? '•' : ''}
          </Badge>
          <Button type="submit" loading={save.isPending}>
            {t('settings.save')}
          </Button>
        </Group>
      </Stack>
    </form>
  );
};

const AssistantPage = () => {
  const { t } = useTranslation('assistant');
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'settings' ? 'settings' : 'chat';
  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Tabs
        value={tab}
        onChange={(value) =>
          setParams(value === 'settings' ? { tab: 'settings' } : {}, { replace: true })
        }
        keepMounted={false}
      >
        <Tabs.List mb="md">
          <Tabs.Tab value="chat">{t('tabs.chat')}</Tabs.Tab>
          <Tabs.Tab value="settings">{t('tabs.settings')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="chat">
          <ChatTab />
        </Tabs.Panel>
        <Tabs.Panel value="settings">
          <SettingsTab />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
};

export default AssistantPage;
