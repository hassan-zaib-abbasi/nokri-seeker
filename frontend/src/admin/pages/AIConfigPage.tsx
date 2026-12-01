import { Alert, Button, Group, Paper, Stack, Tabs, Text, TextInput } from '@mantine/core';
import { IconPlugConnected } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatUsd } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useTestAI } from '../ai/api';
import { ApiKeysPanel } from '../ai/ApiKeysPanel';
import { PricingTable } from '../ai/PricingTable';
import { PromptsPanel } from '../ai/PromptsPanel';
import { RoutesTable } from '../ai/RoutesTable';

const ConnectionTest = () => {
  const { t } = useTranslation('admin');
  const test = useTestAI();
  const [message, setMessage] = useState(t('aiConfig.testDefault'));
  return (
    <Stack maw={640}>
      <Text size="sm" c="dimmed">
        {t('aiConfig.testHint')}
      </Text>
      <Group align="flex-end">
        <TextInput
          label={t('aiConfig.testMessage')}
          value={message}
          onChange={(e) => setMessage(e.currentTarget.value)}
          style={{ flex: 1 }}
        />
        <Button
          leftSection={<IconPlugConnected size={16} />}
          loading={test.isPending}
          onClick={() => test.mutate(message)}
        >
          {t('aiConfig.runTest')}
        </Button>
      </Group>
      <ErrorAlert error={test.error} />
      {test.data && (
        <Alert
          color="green"
          variant="light"
          title={`${test.data.model} · ${formatUsd(test.data.cost_usd)}`}
        >
          {test.data.text}
        </Alert>
      )}
    </Stack>
  );
};

const AIConfigPage = () => {
  const { t } = useTranslation('admin');
  return (
    <Stack>
      <PageHeader title={t('aiConfig.title')} description={t('aiConfig.subtitle')} />
      <Paper withBorder p="md">
        <Tabs defaultValue="keys">
          <Tabs.List mb="md">
            <Tabs.Tab value="keys">{t('aiConfig.keys')}</Tabs.Tab>
            <Tabs.Tab value="routes">{t('aiConfig.routes')}</Tabs.Tab>
            <Tabs.Tab value="pricing">{t('aiConfig.pricing')}</Tabs.Tab>
            <Tabs.Tab value="prompts">{t('aiConfig.prompts')}</Tabs.Tab>
            <Tabs.Tab value="test">{t('aiConfig.test')}</Tabs.Tab>
          </Tabs.List>
          <Tabs.Panel value="keys">
            <ApiKeysPanel />
          </Tabs.Panel>
          <Tabs.Panel value="routes">
            <RoutesTable />
          </Tabs.Panel>
          <Tabs.Panel value="pricing">
            <PricingTable />
          </Tabs.Panel>
          <Tabs.Panel value="prompts">
            <PromptsPanel />
          </Tabs.Panel>
          <Tabs.Panel value="test">
            <ConnectionTest />
          </Tabs.Panel>
        </Tabs>
      </Paper>
    </Stack>
  );
};

export default AIConfigPage;
