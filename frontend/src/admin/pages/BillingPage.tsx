import { Badge, Group, Paper, Stack, Tabs } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { PageHeader } from '@/shared/ui/PageHeader';
import { usePendingCount } from '../billing/api';
import { PaymentSettingsPanel } from '../billing/PaymentSettingsPanel';
import { PlansPanel } from '../billing/PlansPanel';
import { RequestsPanel } from '../billing/RequestsPanel';

const BillingPage = () => {
  const { t } = useTranslation('admin');
  const pending = usePendingCount();
  return (
    <Stack>
      <PageHeader title={t('billing.title')} description={t('billing.subtitle')} />
      <Paper withBorder p="md">
        <Tabs defaultValue="requests" keepMounted={false}>
          <Tabs.List mb="md">
            <Tabs.Tab value="requests">
              <Group gap={6}>
                {t('billing.requests')}
                {(pending.data ?? 0) > 0 && (
                  <Badge size="sm" color="red" circle>
                    {pending.data}
                  </Badge>
                )}
              </Group>
            </Tabs.Tab>
            <Tabs.Tab value="plans">{t('billing.plans')}</Tabs.Tab>
            <Tabs.Tab value="payments">{t('billing.payments')}</Tabs.Tab>
          </Tabs.List>
          <Tabs.Panel value="requests">
            <RequestsPanel />
          </Tabs.Panel>
          <Tabs.Panel value="plans">
            <PlansPanel />
          </Tabs.Panel>
          <Tabs.Panel value="payments">
            <PaymentSettingsPanel />
          </Tabs.Panel>
        </Tabs>
      </Paper>
    </Stack>
  );
};

export default BillingPage;
