import {
  Alert,
  Badge,
  Button,
  Checkbox,
  Group,
  NumberInput,
  Paper,
  PasswordInput,
  Select,
  SimpleGrid,
  Stack,
  Switch,
  Text,
  Textarea,
  TextInput,
  Title,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { modals } from '@mantine/modals';
import { IconCheck, IconInfoCircle, IconLock, IconX } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifySuccess } from '@/shared/ui/notify';
import {
  useAccount,
  useDeleteAccount,
  usePresets,
  useSaveAccount,
  useTestAccount,
  type AccountInput,
  type AccountView,
  type Preset,
  type Security,
} from '../api';

const SECURITY: Security[] = ['ssl', 'starttls', 'none'];

const initialValues = (
  account: AccountView | null | undefined,
  preset: Preset | undefined,
): AccountInput => ({
  preset: account?.preset ?? preset?.key ?? 'gmail',
  from_name: account?.from_name ?? '',
  from_address: account?.from_address ?? '',
  username: account?.username ?? '',
  password: '',
  smtp_host: account?.smtp_host ?? preset?.smtp_host ?? '',
  smtp_port: account?.smtp_port ?? preset?.smtp_port ?? 587,
  smtp_security: account?.smtp_security ?? preset?.smtp_security ?? 'starttls',
  imap_enabled: account?.imap_enabled ?? true,
  imap_host: account?.imap_host ?? preset?.imap_host ?? '',
  imap_port: account?.imap_port ?? preset?.imap_port ?? 993,
  signature: account?.signature ?? '',
});

const AccountForm = ({ account, presets }: { account: AccountView | null; presets: Preset[] }) => {
  const { t } = useTranslation('email');
  const save = useSaveAccount();
  const test = useTestAccount();
  const remove = useDeleteAccount();
  const [sendTest, setSendTest] = useState(true);
  const form = useForm<AccountInput>({
    initialValues: initialValues(account, presets[0]),
    validate: {
      from_name: (v) => (v.trim() ? null : t('validation.required')),
      from_address: (v) => (/^\S+@\S+\.\S+$/.test(v) ? null : t('validation.email')),
      username: (v) => (v.trim() ? null : t('validation.required')),
      password: (v) => (account?.has_password || v ? null : t('validation.password')),
      smtp_host: (v) => (v.trim() ? null : t('validation.required')),
    },
  });
  const preset = presets.find((p) => p.key === form.values.preset);

  const choosePreset = (key: string | null) => {
    const next = presets.find((p) => p.key === key);
    if (!next) return;
    form.setValues({
      preset: next.key,
      smtp_host: next.smtp_host,
      smtp_port: next.smtp_port,
      smtp_security: next.smtp_security,
      imap_host: next.imap_host,
      imap_port: next.imap_port,
    });
  };

  const confirmRemove = () =>
    modals.openConfirmModal({
      title: t('account.removeTitle'),
      children: t('account.removeBody'),
      labels: { confirm: t('account.remove'), cancel: t('actions.cancel') },
      confirmProps: { color: 'red' },
      onConfirm: () => remove.mutate(),
    });

  return (
    <form
      onSubmit={form.onSubmit((values) =>
        save.mutate(
          {
            ...values,
            password: values.password || null,
            imap_host: values.imap_enabled ? values.imap_host : null,
            imap_port: values.imap_enabled ? values.imap_port : null,
            signature: values.signature || null,
          },
          {
            onSuccess: () => {
              form.setFieldValue('password', '');
              notifySuccess(t('account.saved'));
            },
          },
        ),
      )}
    >
      <Stack>
        <Group justify="space-between">
          <div>
            <Title order={4}>{t('account.title')}</Title>
            <Text size="sm" c="dimmed">
              {t('account.subtitle')}
            </Text>
          </div>
          {account &&
            (account.verified_at ? (
              <Badge color="green" variant="light" leftSection={<IconCheck size={12} />}>
                {t('account.verified', { when: formatDateTime(account.verified_at) })}
              </Badge>
            ) : (
              <Badge color="yellow" variant="light">
                {t('account.notVerified')}
              </Badge>
            ))}
        </Group>
        <Select
          label={t('account.provider')}
          data={presets.map((p) => ({ value: p.key, label: p.name }))}
          value={form.values.preset}
          onChange={choosePreset}
          allowDeselect={false}
        />
        {preset?.help && (
          <Alert variant="light" icon={<IconInfoCircle size={18} />}>
            {preset.help}
          </Alert>
        )}
        <SimpleGrid cols={{ base: 1, sm: 2 }}>
          <TextInput
            label={t('account.fromName')}
            withAsterisk
            {...form.getInputProps('from_name')}
          />
          <TextInput
            label={t('account.fromAddress')}
            withAsterisk
            {...form.getInputProps('from_address')}
            onBlur={() => {
              if (!form.values.username) form.setFieldValue('username', form.values.from_address);
            }}
          />
          <TextInput
            label={t('account.username')}
            withAsterisk
            {...form.getInputProps('username')}
          />
          <PasswordInput
            label={t('account.password')}
            leftSection={<IconLock size={16} />}
            placeholder={
              account?.has_password ? t('account.passwordSaved') : t('account.passwordPlaceholder')
            }
            description={t('account.passwordNote')}
            {...form.getInputProps('password')}
          />
        </SimpleGrid>
        <SimpleGrid cols={{ base: 1, sm: 3 }}>
          <TextInput
            label={t('account.smtpHost')}
            withAsterisk
            {...form.getInputProps('smtp_host')}
          />
          <NumberInput
            label={t('account.smtpPort')}
            min={1}
            max={65535}
            {...form.getInputProps('smtp_port')}
          />
          <Select
            label={t('account.security')}
            data={SECURITY.map((s) => ({ value: s, label: t(`account.securityOptions.${s}`) }))}
            allowDeselect={false}
            {...form.getInputProps('smtp_security')}
          />
        </SimpleGrid>
        <Switch
          label={t('account.imapEnabled')}
          description={t('account.imapNote')}
          {...form.getInputProps('imap_enabled', { type: 'checkbox' })}
        />
        {form.values.imap_enabled && (
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <TextInput label={t('account.imapHost')} {...form.getInputProps('imap_host')} />
            <NumberInput
              label={t('account.imapPort')}
              min={1}
              max={65535}
              {...form.getInputProps('imap_port')}
            />
          </SimpleGrid>
        )}
        <Textarea
          label={t('account.signature')}
          autosize
          minRows={2}
          placeholder={t('account.signaturePlaceholder')}
          {...form.getInputProps('signature')}
        />
        <ErrorAlert error={save.error ?? test.error ?? remove.error} />
        {test.data && (
          <Alert
            variant="light"
            color={test.data.smtp === 'ok' && test.data.imap !== 'failed' ? 'green' : 'red'}
            icon={test.data.smtp === 'ok' ? <IconCheck size={18} /> : <IconX size={18} />}
          >
            <Text size="sm">
              SMTP: {t(`account.checks.${test.data.smtp}`)}{' '}
              {test.data.smtp_error ? `- ${test.data.smtp_error}` : ''}
            </Text>
            <Text size="sm">
              IMAP: {t(`account.checks.${test.data.imap}`)}{' '}
              {test.data.imap_error ? `- ${test.data.imap_error}` : ''}
            </Text>
            {test.data.test_email_sent && <Text size="sm">{t('account.testSent')}</Text>}
          </Alert>
        )}
        <Group justify="space-between">
          <Group>
            <Button type="submit" loading={save.isPending}>
              {t('actions.save')}
            </Button>
            {account && (
              <>
                <Button
                  variant="light"
                  loading={test.isPending}
                  onClick={() => test.mutate(sendTest)}
                >
                  {t('account.test')}
                </Button>
                <Checkbox
                  label={t('account.sendTest')}
                  checked={sendTest}
                  onChange={(e) => setSendTest(e.currentTarget.checked)}
                />
              </>
            )}
          </Group>
          {account && (
            <Button variant="subtle" color="red" onClick={confirmRemove}>
              {t('account.remove')}
            </Button>
          )}
        </Group>
      </Stack>
    </form>
  );
};

export const EmailAccountPanel = () => {
  const account = useAccount();
  const presets = usePresets();
  if (account.isLoading || presets.isLoading) return <FullPageLoader />;
  return (
    <Paper withBorder p="lg" maw={860}>
      <ErrorAlert error={account.error ?? presets.error} />
      <AccountForm
        key={account.data?.updated_at ?? 'new'}
        account={account.data ?? null}
        presets={presets.data ?? []}
      />
    </Paper>
  );
};
