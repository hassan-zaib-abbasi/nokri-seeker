import { Badge, Button, Group, JsonInput, Paper, Stack, Text, Title } from '@mantine/core';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { http } from '@/shared/api/client';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';

interface Setting {
  key: string;
  group: string;
  description: string;
  value: unknown;
  default: unknown;
  updated_at: string | null;
}

const SettingEditor = ({ setting }: { setting: Setting }) => {
  const { t } = useTranslation('admin');
  const errorMessage = useErrorMessage();
  const queryClient = useQueryClient();
  const initial = JSON.stringify(setting.value, null, 2);
  const [text, setText] = useState(initial);
  const save = useMutation({
    mutationFn: async (value: unknown) =>
      (await http.put<Setting>(`/admin/settings/${setting.key}`, { value })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'settings'] }),
  });
  const reset = useMutation({
    mutationFn: async () => (await http.post<Setting>(`/admin/settings/${setting.key}/reset`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'settings'] }),
  });
  const isDefault = JSON.stringify(setting.value) === JSON.stringify(setting.default);

  const submit = () => {
    let value: unknown;
    try {
      value = JSON.parse(text);
    } catch {
      notifyError(t('settings.invalidJson'));
      return;
    }
    save.mutate(value, {
      onSuccess: () => notifySuccess(t('settings.saved')),
      onError: (error) => notifyError(errorMessage(error)),
    });
  };

  return (
    <Paper withBorder p="md">
      <Stack gap="xs">
        <Group justify="space-between">
          <Group gap="xs">
            <Text fw={600} ff="monospace" size="sm">
              {setting.key}
            </Text>
            {!isDefault && <Badge size="xs">{t('settings.customised')}</Badge>}
          </Group>
          <Text size="xs" c="dimmed">
            {formatDateTime(setting.updated_at)}
          </Text>
        </Group>
        <Text size="sm" c="dimmed">
          {setting.description}
        </Text>
        <JsonInput
          value={text}
          onChange={setText}
          autosize
          minRows={1}
          maxRows={10}
          validationError={t('settings.invalidJson')}
        />
        <Group justify="flex-end" gap="xs">
          {!isDefault && (
            <Button
              size="xs"
              variant="subtle"
              color="gray"
              loading={reset.isPending}
              onClick={() => reset.mutate()}
            >
              {t('settings.reset')}
            </Button>
          )}
          <Button size="xs" disabled={text === initial} loading={save.isPending} onClick={submit}>
            {t('actions.save')}
          </Button>
        </Group>
      </Stack>
    </Paper>
  );
};

const SettingsPage = () => {
  const { t } = useTranslation('admin');
  const settings = useQuery({
    queryKey: ['admin', 'settings'],
    queryFn: async () => (await http.get<Setting[]>('/admin/settings')).data,
  });
  if (settings.isLoading) return <FullPageLoader />;
  const groups = [...new Set((settings.data ?? []).map((s) => s.group))];

  return (
    <Stack>
      <PageHeader title={t('settings.title')} description={t('settings.subtitle')} />
      <ErrorAlert error={settings.error} />
      {groups.map((group) => (
        <Stack key={group} gap="sm">
          <Title order={4}>{t(`settings.groups.${group}`, group)}</Title>
          {settings.data
            ?.filter((s) => s.group === group)
            .map((s) => (
              <SettingEditor key={`${s.key}-${String(s.updated_at)}`} setting={s} />
            ))}
        </Stack>
      ))}
    </Stack>
  );
};

export default SettingsPage;
