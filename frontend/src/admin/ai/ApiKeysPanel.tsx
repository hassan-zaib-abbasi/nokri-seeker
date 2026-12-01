import {
  Alert,
  Badge,
  Button,
  Group,
  Paper,
  PasswordInput,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { modals } from '@mantine/modals';
import { IconCheck, IconKey, IconShieldLock, IconX } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import {
  useCredentials,
  useDeleteCredential,
  useSaveCredential,
  useTestCredential,
  type Credential,
} from './api';

const SOURCE_COLORS: Record<Credential['source'], string> = {
  database: 'green',
  env: 'blue',
  none: 'red',
};

const ProviderKey = ({ credential }: { credential: Credential }) => {
  const { t } = useTranslation('admin');
  const save = useSaveCredential();
  const remove = useDeleteCredential();
  const test = useTestCredential();
  const [key, setKey] = useState('');

  const confirmRemove = () =>
    modals.openConfirmModal({
      title: t('apiKeys.removeTitle'),
      children: credential.env_setting
        ? t('apiKeys.removeBodyEnv', { setting: credential.env_setting })
        : t('apiKeys.removeBody'),
      labels: { confirm: t('apiKeys.remove'), cancel: t('actions.cancel') },
      confirmProps: { color: 'red' },
      onConfirm: () => {
        test.reset();
        remove.mutate(credential.provider);
      },
    });

  return (
    <Paper withBorder p="md">
      <Stack gap="sm">
        <Group justify="space-between">
          <Group gap="xs">
            <IconKey size={18} />
            <Title order={5} tt="capitalize">
              {credential.provider}
            </Title>
          </Group>
          <Badge color={SOURCE_COLORS[credential.source]} variant="light">
            {t(`apiKeys.sources.${credential.source}`)}
          </Badge>
        </Group>
        <Text size="sm" c="dimmed">
          {credential.masked_key
            ? t('apiKeys.current', { key: credential.masked_key })
            : t('apiKeys.missing')}
          {credential.source === 'database' && credential.updated_at
            ? ` · ${t('apiKeys.updated', {
                when: formatDateTime(credential.updated_at),
                by: credential.updated_by ?? '',
              })}`
            : ''}
        </Text>
        <Group align="flex-end">
          <PasswordInput
            style={{ flex: 1 }}
            label={credential.source === 'none' ? t('apiKeys.add') : t('apiKeys.replace')}
            placeholder={t('apiKeys.placeholder')}
            value={key}
            onChange={(e) => setKey(e.currentTarget.value)}
            autoComplete="off"
          />
          <Button
            disabled={key.trim().length < 8}
            loading={save.isPending}
            onClick={() =>
              save.mutate(
                { provider: credential.provider, apiKey: key },
                {
                  onSuccess: () => {
                    setKey('');
                    test.reset();
                    notifySuccess(t('apiKeys.saved'));
                  },
                },
              )
            }
          >
            {t('actions.save')}
          </Button>
        </Group>
        <ErrorAlert error={save.error ?? remove.error ?? test.error} />
        {test.data && (
          <Alert
            variant="light"
            color={test.data.ok ? 'green' : 'red'}
            icon={test.data.ok ? <IconCheck size={18} /> : <IconX size={18} />}
          >
            {test.data.ok ? t('apiKeys.testOk', { count: test.data.models }) : test.data.error}
          </Alert>
        )}
        <Group justify="space-between">
          <Button
            variant="light"
            disabled={credential.source === 'none'}
            loading={test.isPending}
            onClick={() => test.mutate(credential.provider)}
          >
            {t('apiKeys.test')}
          </Button>
          {credential.source === 'database' && (
            <Button variant="subtle" color="red" onClick={confirmRemove}>
              {t('apiKeys.remove')}
            </Button>
          )}
        </Group>
      </Stack>
    </Paper>
  );
};

export const ApiKeysPanel = () => {
  const { t } = useTranslation('admin');
  const credentials = useCredentials();
  return (
    <Stack maw={760}>
      <Alert variant="light" icon={<IconShieldLock size={18} />}>
        {t('apiKeys.hint')}
      </Alert>
      <ErrorAlert error={credentials.error} />
      {credentials.data?.map((c) => (
        <ProviderKey key={c.provider} credential={c} />
      ))}
    </Stack>
  );
};
