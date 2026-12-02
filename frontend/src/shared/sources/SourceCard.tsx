import {
  Anchor,
  Badge,
  Button,
  Group,
  NumberInput,
  Paper,
  PasswordInput,
  Stack,
  Switch,
  TagsInput,
  Text,
  TextInput,
} from '@mantine/core';
import { IconPlugConnected } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import type { Health, SourceView } from './types';

const asText = (value: unknown): string =>
  typeof value === 'string' || typeof value === 'number' ? String(value) : '';

const HEALTH_COLOR = {
  ok: 'green',
  error: 'red',
  not_configured: 'gray',
  unknown: 'gray',
} as const;

interface SourceCardProps {
  source: SourceView;
  mode: 'user' | 'admin';
  saving: boolean;
  testing: boolean;
  lastTest?: Health;
  onSave: (enabled: boolean | undefined, values: Record<string, unknown>) => void;
  onToggle: (enabled: boolean) => void;
  onTest: () => void;
}

export const SourceCard = ({
  source,
  mode,
  saving,
  testing,
  lastTest,
  onSave,
  onToggle,
  onTest,
}: SourceCardProps) => {
  const { t } = useTranslation('connections');
  const editable = source.descriptor.fields.filter((f) => mode === 'admin' || f.user_overridable);
  const initial: Record<string, unknown> = Object.fromEntries(
    editable.map((field): [string, unknown] => {
      const raw = source.values.find((v) => v.key === field.key)?.value;
      if (field.kind === 'list') return [field.key, Array.isArray(raw) ? (raw as string[]) : []];
      if (field.kind === 'number') return [field.key, typeof raw === 'number' ? raw : null];
      return [field.key, typeof raw === 'string' ? raw : ''];
    }),
  );
  const [values, setValues] = useState<Record<string, unknown>>(initial);
  const dirty = JSON.stringify(values) !== JSON.stringify(initial);
  const health = lastTest ?? source.health;
  const enabled = mode === 'admin' ? source.enabled : (source.user_enabled ?? true);

  return (
    <Paper withBorder p="md">
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start">
          <div style={{ flex: 1 }}>
            <Group gap="xs">
              <Text fw={600}>{source.descriptor.name}</Text>
              {source.configured ? (
                <Badge size="sm" color="green" variant="light">
                  {t('status.configured')}
                </Badge>
              ) : (
                <Badge size="sm" color="gray" variant="light">
                  {t('status.needsSetup')}
                </Badge>
              )}
              {health && (
                <Badge size="sm" color={HEALTH_COLOR[health.status]} variant="dot">
                  {t(`health.${health.status}`)}
                  {health.latency_ms ? ` · ${Math.round(health.latency_ms)} ms` : ''}
                </Badge>
              )}
              {source.uses_own_key && (
                <Badge size="sm" variant="outline">
                  {t('status.ownKey')}
                </Badge>
              )}
            </Group>
            <Text size="sm" c="dimmed" mt={4}>
              {source.descriptor.description}
            </Text>
            {source.descriptor.website && (
              <Anchor
                size="xs"
                href={source.descriptor.website}
                target="_blank"
                rel="noopener noreferrer"
              >
                {source.descriptor.website}
              </Anchor>
            )}
          </div>
          <Switch
            checked={enabled && (mode === 'admin' || source.enabled)}
            disabled={mode === 'user' && !source.enabled}
            label={
              mode === 'user' && !source.enabled ? t('status.disabledByAdmin') : t('status.enabled')
            }
            onChange={(e) => onToggle(e.currentTarget.checked)}
          />
        </Group>
        {editable.map((field) => {
          const common = {
            key: field.key,
            label: field.label,
            description: field.help ?? undefined,
            withAsterisk: field.required,
          };
          if (field.kind === 'secret') {
            return (
              <PasswordInput
                {...common}
                placeholder={
                  source.values.find((v) => v.key === field.key)?.has_value
                    ? asText(initial[field.key])
                    : ''
                }
                value={
                  asText(values[field.key]).startsWith('••••') ? '' : asText(values[field.key])
                }
                onChange={(e) => {
                  const value = e.currentTarget.value;
                  setValues((v) => ({ ...v, [field.key]: value }));
                }}
              />
            );
          }
          if (field.kind === 'list') {
            return (
              <TagsInput
                {...common}
                value={(values[field.key] as string[] | undefined) ?? []}
                onChange={(next) => setValues((v) => ({ ...v, [field.key]: next }))}
              />
            );
          }
          if (field.kind === 'number') {
            return (
              <NumberInput
                {...common}
                value={typeof values[field.key] === 'number' ? (values[field.key] as number) : ''}
                onChange={(next) =>
                  setValues((v) => ({ ...v, [field.key]: next === '' ? null : Number(next) }))
                }
              />
            );
          }
          return (
            <TextInput
              {...common}
              value={asText(values[field.key])}
              onChange={(e) => {
                const value = e.currentTarget.value;
                setValues((v) => ({ ...v, [field.key]: value }));
              }}
            />
          );
        })}
        {source.descriptor.attribution && (
          <Text size="xs" c="dimmed">
            {source.descriptor.attribution}
          </Text>
        )}
        <Group justify="space-between">
          <Text size="xs" c="dimmed">
            {source.last_sync_at
              ? t('lastSync', {
                  when: formatDateTime(source.last_sync_at),
                  count: source.last_sync_count,
                })
              : t('neverSynced')}
            {health?.status === 'error' && health.message ? ` · ${health.message}` : ''}
          </Text>
          <Group gap="xs">
            {source.descriptor.capabilities.searchable && (
              <Button
                size="xs"
                variant="subtle"
                leftSection={<IconPlugConnected size={14} />}
                loading={testing}
                onClick={onTest}
              >
                {t('actions.test')}
              </Button>
            )}
            {editable.length > 0 && (
              <Button
                size="xs"
                disabled={!dirty}
                loading={saving}
                onClick={() => onSave(undefined, values)}
              >
                {t('actions.save')}
              </Button>
            )}
          </Group>
        </Group>
      </Stack>
    </Paper>
  );
};
