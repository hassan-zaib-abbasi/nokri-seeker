import {
  Badge,
  Button,
  Group,
  Modal,
  Paper,
  Select,
  Stack,
  Table,
  Text,
  Title,
} from '@mantine/core';
import { IconPlus } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatNumber, formatUsd } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useUsers } from '../api';
import {
  useClearUserQuota,
  useDefaultQuota,
  useQuotaOverrides,
  useRoutes,
  useSaveDefaultQuota,
  useSaveUserQuota,
  type QuotaLimits,
} from '../ai/api';
import { QuotaForm } from '../ai/QuotaForm';

const limitText = (tokens: number | null, cost: number | null, unlimited: string) =>
  [tokens ? formatNumber(tokens) : null, cost ? formatUsd(cost) : null]
    .filter(Boolean)
    .join(' · ') || unlimited;

const QuotasPage = () => {
  const { t } = useTranslation('admin');
  const defaults = useDefaultQuota();
  const overrides = useQuotaOverrides();
  const routes = useRoutes();
  const users = useUsers({ page_size: 100 });
  const saveDefault = useSaveDefaultQuota();
  const saveUser = useSaveUserQuota();
  const clearUser = useClearUserQuota();
  const [editing, setEditing] = useState<{
    userId: string;
    email: string;
    limits: QuotaLimits;
  } | null>(null);
  const [newUserId, setNewUserId] = useState<string | null>(null);
  const features = (routes.data ?? []).map((r) => r.feature);

  const openForUser = (userId: string) => {
    const existing = overrides.data?.find((o) => o.user_id === userId);
    const user = users.data?.items.find((u) => u.id === userId);
    if (!defaults.data) return;
    setEditing({
      userId,
      email: existing?.user_email ?? user?.email ?? userId,
      limits: existing?.limits ?? defaults.data,
    });
  };

  return (
    <Stack>
      <PageHeader title={t('quotas.title')} description={t('quotas.subtitle')} />
      <ErrorAlert error={defaults.error ?? overrides.error} />
      <Paper withBorder p="md">
        <Title order={5} mb="sm">
          {t('quotas.defaults')}
        </Title>
        {defaults.data && (
          <QuotaForm
            initial={defaults.data}
            features={features}
            saving={saveDefault.isPending}
            onSave={(limits) => {
              saveDefault.mutate(limits, { onSuccess: () => notifySuccess(t('quotas.saved')) });
            }}
          />
        )}
      </Paper>
      <Paper withBorder p="md">
        <Group justify="space-between" mb="sm">
          <Title order={5}>{t('quotas.overrides')}</Title>
          <Group gap="xs">
            <Select
              placeholder={t('quotas.pickUser')}
              searchable
              data={(users.data?.items ?? []).map((u) => ({
                value: u.id,
                label: `${u.full_name} (${u.email})`,
              }))}
              value={newUserId}
              onChange={setNewUserId}
              w={280}
            />
            <Button
              leftSection={<IconPlus size={16} />}
              disabled={!newUserId}
              onClick={() => {
                if (newUserId) openForUser(newUserId);
              }}
            >
              {t('quotas.addOverride')}
            </Button>
          </Group>
        </Group>
        <Table verticalSpacing="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('fields.email')}</Table.Th>
              <Table.Th>{t('quotas.daily')}</Table.Th>
              <Table.Th>{t('quotas.monthly')}</Table.Th>
              <Table.Th>{t('quotas.disabledFeatures')}</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {overrides.data?.map((o) => (
              <Table.Tr key={o.user_id}>
                <Table.Td>{o.user_email ?? o.user_id}</Table.Td>
                <Table.Td>
                  {limitText(o.limits.daily_tokens, o.limits.daily_cost_usd, t('quotas.unlimited'))}
                </Table.Td>
                <Table.Td>
                  {limitText(
                    o.limits.monthly_tokens,
                    o.limits.monthly_cost_usd,
                    t('quotas.unlimited'),
                  )}
                </Table.Td>
                <Table.Td>
                  <Group gap={4}>
                    {o.limits.disabled_features.map((f) => (
                      <Badge key={f} color="gray" variant="light">
                        {f}
                      </Badge>
                    ))}
                  </Group>
                </Table.Td>
                <Table.Td>
                  <Group gap="xs" justify="flex-end">
                    <Button size="xs" variant="light" onClick={() => openForUser(o.user_id)}>
                      {t('templates.edit')}
                    </Button>
                    <Button
                      size="xs"
                      variant="subtle"
                      color="red"
                      onClick={() => clearUser.mutate(o.user_id)}
                    >
                      {t('quotas.useDefaults')}
                    </Button>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {overrides.data?.length === 0 && (
          <Text c="dimmed" size="sm" ta="center" p="md">
            {t('quotas.noOverrides')}
          </Text>
        )}
      </Paper>
      <Modal
        opened={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={editing?.email}
        size="lg"
      >
        {editing && (
          <QuotaForm
            initial={editing.limits}
            features={features}
            saving={saveUser.isPending}
            onSave={(limits) => {
              saveUser.mutate(
                { userId: editing.userId, limits },
                {
                  onSuccess: () => {
                    notifySuccess(t('quotas.saved'));
                    setEditing(null);
                  },
                },
              );
            }}
          />
        )}
      </Modal>
    </Stack>
  );
};

export default QuotasPage;
