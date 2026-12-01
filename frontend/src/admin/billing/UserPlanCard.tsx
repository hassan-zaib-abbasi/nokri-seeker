import {
  Alert,
  Badge,
  Button,
  Group,
  Paper,
  SegmentedControl,
  Select,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { DateTimePicker } from '@mantine/dates';
import { IconInfoCircle } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { SubscriptionView } from '@/shared/auth/entitlements';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import {
  useAdminPlans,
  useFeatureCatalog,
  useSetUserSubscription,
  useUserSubscription,
} from './api';

type Override = 'plan' | 'on' | 'off';

const Editor = ({ userId, sub }: { userId: string; sub: SubscriptionView }) => {
  const { t } = useTranslation('admin');
  const plans = useAdminPlans();
  const catalog = useFeatureCatalog();
  const save = useSetUserSubscription(userId);
  const [planKey, setPlanKey] = useState(sub.plan.key);
  const [expires, setExpires] = useState<string | null>(sub.expires_at);
  const [overrides, setOverrides] = useState<Record<string, Override>>(() =>
    Object.fromEntries(
      Object.entries(sub.feature_overrides).map(([k, v]) => [k, v ? 'on' : 'off']),
    ),
  );
  const plan = plans.data?.find((p) => p.key === planKey);

  return (
    <Stack>
      {sub.unrestricted && (
        <Alert variant="light" icon={<IconInfoCircle size={18} />}>
          {t('billing.adminUnrestricted')}
        </Alert>
      )}
      <SimpleGrid cols={{ base: 1, sm: 2 }}>
        <Select
          label={t('billing.plan')}
          data={(plans.data ?? []).map((p) => ({ value: p.key, label: p.name }))}
          value={planKey}
          onChange={(v) => v && setPlanKey(v)}
          allowDeselect={false}
        />
        <DateTimePicker
          label={t('billing.expiresAt')}
          description={t('billing.expiresHint')}
          clearable
          value={expires}
          onChange={setExpires}
        />
      </SimpleGrid>
      <Text fw={500} size="sm">
        {t('billing.userFeatures')}
      </Text>
      {catalog.data?.map((f) => {
        const mode = overrides[f.key] ?? 'plan';
        const fromPlan = plan?.features.includes(f.key) ?? false;
        const effective = mode === 'plan' ? fromPlan : mode === 'on';
        return (
          <Group key={f.key} justify="space-between" wrap="nowrap">
            <div>
              <Group gap={6}>
                <Text size="sm" fw={500}>
                  {f.name}
                </Text>
                <Badge size="xs" color={effective ? 'green' : 'gray'} variant="light">
                  {effective ? t('billing.on') : t('billing.off')}
                </Badge>
              </Group>
              <Text size="xs" c="dimmed">
                {f.description}
              </Text>
            </div>
            <SegmentedControl
              size="xs"
              value={mode}
              onChange={(v) => setOverrides((o) => ({ ...o, [f.key]: v }))}
              data={[
                {
                  value: 'plan',
                  label: t('billing.fromPlan', {
                    state: fromPlan ? t('billing.on') : t('billing.off'),
                  }),
                },
                { value: 'on', label: t('billing.forceOn') },
                { value: 'off', label: t('billing.forceOff') },
              ]}
            />
          </Group>
        );
      })}
      <ErrorAlert error={save.error} />
      <Group justify="flex-end">
        <Button
          loading={save.isPending}
          onClick={() =>
            save.mutate(
              {
                plan_key: planKey,
                expires_at: expires ? new Date(expires).toISOString() : null,
                feature_overrides: Object.fromEntries(
                  Object.entries(overrides)
                    .filter(([, v]) => v !== 'plan')
                    .map(([k, v]) => [k, v === 'on']),
                ),
              },
              { onSuccess: () => notifySuccess(t('billing.userSaved')) },
            )
          }
        >
          {t('actions.save')}
        </Button>
      </Group>
    </Stack>
  );
};

export const UserPlanCard = ({ userId }: { userId: string }) => {
  const { t } = useTranslation('admin');
  const sub = useUserSubscription(userId);
  return (
    <Paper withBorder p="lg" radius="lg">
      <Title order={4} mb="md">
        {t('billing.userCard')}
      </Title>
      <ErrorAlert error={sub.error} />
      {sub.data && (
        <Editor
          key={sub.data.plan.key + String(sub.data.expires_at)}
          userId={userId}
          sub={sub.data}
        />
      )}
    </Paper>
  );
};
