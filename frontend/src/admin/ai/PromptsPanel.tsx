import {
  Badge,
  Button,
  Grid,
  Group,
  NavLink,
  Paper,
  Select,
  Stack,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useActivatePrompt, usePrompts, usePromptVersions, useSavePrompt } from './api';

const MONO = { input: { fontFamily: 'monospace', fontSize: 12 } };

export const PromptsPanel = () => {
  const { t } = useTranslation('admin');
  const prompts = usePrompts();
  const [picked, setPicked] = useState<string | null>(null);
  const selected = picked ?? prompts.data?.[0]?.key ?? null;
  const versions = usePromptVersions(selected);
  const save = useSavePrompt();
  const activate = useActivatePrompt();
  const form = useForm({ initialValues: { description: '', system: '', user: '' } });
  const { setValues, resetDirty } = form;
  const active = versions.data?.find((v) => v.active);

  useEffect(() => {
    if (active) {
      const values = { description: active.description, system: active.system, user: active.user };
      setValues(values);
      resetDirty(values);
    }
  }, [active, setValues, resetDirty]);

  return (
    <Grid>
      <Grid.Col span={{ base: 12, md: 3 }}>
        <Paper withBorder p={4}>
          {prompts.data?.map((p) => (
            <NavLink
              key={p.key}
              label={p.key}
              description={`v${p.version}`}
              active={p.key === selected}
              onClick={() => setPicked(p.key)}
              variant="light"
            />
          ))}
        </Paper>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 9 }}>
        {selected && (
          <form
            onSubmit={form.onSubmit((values) => {
              save.mutate(
                { key: selected, body: values },
                { onSuccess: () => notifySuccess(t('aiConfig.promptSaved')) },
              );
            })}
          >
            <Stack>
              <ErrorAlert error={save.error} />
              <Group justify="space-between">
                <Group gap="xs">
                  <Text fw={600}>{selected}</Text>
                  {active && <Badge>v{active.version}</Badge>}
                </Group>
                <Select
                  size="xs"
                  w={260}
                  placeholder={t('aiConfig.versions')}
                  data={(versions.data ?? []).map((v) => ({
                    value: String(v.version),
                    label: `v${v.version} · ${formatDateTime(v.created_at)}${v.active ? ` · ${t('aiConfig.active')}` : ''}`,
                  }))}
                  value={active ? String(active.version) : null}
                  onChange={(value) => {
                    if (value) activate.mutate({ key: selected, version: Number(value) });
                  }}
                />
              </Group>
              <TextInput
                label={t('templates.description')}
                {...form.getInputProps('description')}
              />
              <Textarea
                label={t('aiConfig.systemPrompt')}
                autosize
                minRows={8}
                maxRows={24}
                styles={MONO}
                {...form.getInputProps('system')}
              />
              <Textarea
                label={t('aiConfig.userPrompt')}
                autosize
                minRows={6}
                maxRows={20}
                styles={MONO}
                {...form.getInputProps('user')}
              />
              <Text size="xs" c="dimmed">
                {t('aiConfig.promptHint')}
              </Text>
              <Group justify="flex-end">
                <Button type="submit" loading={save.isPending} disabled={!form.isDirty()}>
                  {t('aiConfig.saveVersion')}
                </Button>
              </Group>
            </Stack>
          </form>
        )}
      </Grid.Col>
    </Grid>
  );
};
