import {
  Alert,
  Badge,
  Button,
  Group,
  Paper,
  SimpleGrid,
  Stack,
  Table,
  Text,
  Title,
} from '@mantine/core';
import { IconClockHour4, IconCrown } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AIUsageCard } from '@/shared/ai/AIUsageCard';
import { useMyPlan, type PlanRequest, type PlanView } from '@/shared/auth/entitlements';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useCancelRequest, useMyRequests, usePlans } from '../api';
import { PlanCard } from '../components/PlanCard';
import { UpgradeModal } from '../components/UpgradeModal';

const STATUS_COLORS: Record<PlanRequest['status'], string> = {
  pending: 'yellow',
  approved: 'green',
  rejected: 'red',
  cancelled: 'gray',
};

const PlanPage = () => {
  const { t } = useTranslation('billing');
  const me = useMyPlan();
  const plans = usePlans();
  const requests = useMyRequests();
  const cancel = useCancelRequest();
  const [choosing, setChoosing] = useState<PlanView | null>(null);

  if (me.isLoading || plans.isLoading) return <FullPageLoader />;
  if (!me.data) return <ErrorAlert error={me.error} />;
  const { subscription, pending_request: pending, catalog } = me.data;
  const enabled = new Set(subscription.features);

  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Paper withBorder p="lg">
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="xs">
              <IconCrown size={20} />
              <Title order={4}>
                {subscription.unrestricted ? t('unrestricted') : subscription.plan.name}
              </Title>
            </Group>
            <Text size="sm" c="dimmed" mt={4}>
              {subscription.expires_at
                ? t('expires', { when: formatDateTime(subscription.expires_at) })
                : t('noExpiry')}
            </Text>
            {subscription.expired && (
              <Text size="sm" c="red">
                {t('expired')}
              </Text>
            )}
          </div>
          <Group gap={6} maw={520} justify="flex-end">
            {catalog.map((f) => (
              <Badge
                key={f.key}
                variant={enabled.has(f.key) ? 'light' : 'outline'}
                color={enabled.has(f.key) ? 'green' : 'gray'}
              >
                {f.name}
              </Badge>
            ))}
          </Group>
        </Group>
      </Paper>
      {pending && (
        <Alert
          color="yellow"
          variant="light"
          icon={<IconClockHour4 size={18} />}
          title={t('pendingTitle')}
        >
          <Group justify="space-between">
            <Text size="sm">
              {t('pendingBody', {
                plan: pending.plan_name,
                when: formatDateTime(pending.created_at),
              })}
            </Text>
            <Button
              size="xs"
              variant="subtle"
              color="red"
              loading={cancel.isPending}
              onClick={() => cancel.mutate(pending.id)}
            >
              {t('cancelRequest')}
            </Button>
          </Group>
        </Alert>
      )}
      {enabled.has('ai') && <AIUsageCard />}
      {!subscription.unrestricted && (
        <>
          <Title order={4} mt="sm">
            {t('plans')}
          </Title>
          <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
            {(plans.data ?? []).map((plan) => (
              <PlanCard
                key={plan.key}
                plan={plan}
                catalog={catalog}
                current={plan.key === subscription.plan.key && !subscription.expired}
                disabled={Boolean(pending)}
                onChoose={() => setChoosing(plan)}
              />
            ))}
          </SimpleGrid>
        </>
      )}
      {(requests.data?.length ?? 0) > 0 && (
        <Paper withBorder>
          <Text fw={600} p="md" pb={0}>
            {t('history')}
          </Text>
          <Table.ScrollContainer minWidth={640}>
            <Table verticalSpacing="sm">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>{t('table.date')}</Table.Th>
                  <Table.Th>{t('table.plan')}</Table.Th>
                  <Table.Th>{t('table.amount')}</Table.Th>
                  <Table.Th>{t('table.method')}</Table.Th>
                  <Table.Th>{t('table.status')}</Table.Th>
                  <Table.Th>{t('table.note')}</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {requests.data?.map((r) => (
                  <Table.Tr key={r.id}>
                    <Table.Td>{formatDateTime(r.created_at)}</Table.Td>
                    <Table.Td>{r.plan_name}</Table.Td>
                    <Table.Td>
                      {r.currency} {new Intl.NumberFormat().format(r.amount)}
                    </Table.Td>
                    <Table.Td>
                      {r.payment_method} · {r.transaction_ref}
                    </Table.Td>
                    <Table.Td>
                      <Badge color={STATUS_COLORS[r.status]} variant="light">
                        {t(`statuses.${r.status}`)}
                      </Badge>
                    </Table.Td>
                    <Table.Td>
                      <Text size="sm">{r.admin_note ?? '—'}</Text>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        </Paper>
      )}
      {choosing && <UpgradeModal plan={choosing} onClose={() => setChoosing(null)} />}
    </Stack>
  );
};

export default PlanPage;
