import { ActionIcon, Button, Group, Paper, Stack, Text, Textarea, TextInput } from '@mantine/core';
import { IconPlus, IconTrash } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifySuccess } from '@/shared/ui/notify';
import { useBillingSettings, useSaveSetting, type SettingView } from './api';

interface Method {
  name: string;
  details: string;
}

const value = <T,>(settings: SettingView[], key: string, fallback: T): T =>
  (settings.find((s) => s.key === key)?.value as T | undefined) ?? fallback;

const Editor = ({ settings }: { settings: SettingView[] }) => {
  const { t } = useTranslation('admin');
  const save = useSaveSetting();
  const [currency, setCurrency] = useState(value(settings, 'billing.currency', 'PKR'));
  const [instructions, setInstructions] = useState(
    value(settings, 'billing.payment_instructions', ''),
  );
  const [methods, setMethods] = useState<Method[]>(
    value<Method[]>(settings, 'billing.payment_methods', []),
  );
  const update = (index: number, patch: Partial<Method>) =>
    setMethods((m) => m.map((x, i) => (i === index ? { ...x, ...patch } : x)));
  const saveAll = async () => {
    await save.mutateAsync({ key: 'billing.currency', value: currency.trim() });
    await save.mutateAsync({ key: 'billing.payment_instructions', value: instructions });
    await save.mutateAsync({
      key: 'billing.payment_methods',
      value: methods.filter((m) => m.name.trim()),
    });
    notifySuccess(t('billing.settingsSaved'));
  };
  return (
    <Stack maw={760}>
      <TextInput
        label={t('billing.currency')}
        w={160}
        value={currency}
        onChange={(e) => setCurrency(e.currentTarget.value)}
      />
      <Textarea
        label={t('billing.instructions')}
        autosize
        minRows={3}
        value={instructions}
        onChange={(e) => setInstructions(e.currentTarget.value)}
      />
      <Text fw={500} size="sm">
        {t('billing.methods')}
      </Text>
      {methods.map((m, i) => (
        <Paper withBorder p="sm" key={i}>
          <Group align="flex-start" wrap="nowrap">
            <Stack gap="xs" style={{ flex: 1 }}>
              <TextInput
                label={t('billing.methodName')}
                value={m.name}
                onChange={(e) => update(i, { name: e.currentTarget.value })}
              />
              <Textarea
                label={t('billing.methodDetails')}
                autosize
                minRows={2}
                value={m.details}
                onChange={(e) => update(i, { details: e.currentTarget.value })}
              />
            </Stack>
            <ActionIcon
              variant="subtle"
              color="red"
              mt={24}
              aria-label={t('billing.removeMethod')}
              onClick={() => setMethods((all) => all.filter((_, x) => x !== i))}
            >
              <IconTrash size={16} />
            </ActionIcon>
          </Group>
        </Paper>
      ))}
      <Group justify="space-between">
        <Button
          variant="light"
          leftSection={<IconPlus size={16} />}
          onClick={() => setMethods((m) => [...m, { name: '', details: '' }])}
        >
          {t('billing.addMethod')}
        </Button>
        <Button loading={save.isPending} onClick={() => void saveAll()}>
          {t('actions.save')}
        </Button>
      </Group>
      <ErrorAlert error={save.error} />
    </Stack>
  );
};

export const PaymentSettingsPanel = () => {
  const settings = useBillingSettings();
  if (settings.isLoading) return <FullPageLoader />;
  return (
    <>
      <ErrorAlert error={settings.error} />
      {settings.data && <Editor settings={settings.data} />}
    </>
  );
};
