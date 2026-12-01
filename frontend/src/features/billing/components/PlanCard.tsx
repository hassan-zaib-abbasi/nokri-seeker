import { Badge, Button, Group, List, Paper, Stack, Text, Title } from '@mantine/core';
import { IconCheck, IconX } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import type { FeatureInfo, PlanView } from '@/shared/auth/entitlements';
import { formatNumber } from '@/shared/lib/format';
import { cssVar } from '@/shared/theme/tokens';
import { formatPrice } from '../format';

interface PlanCardProps {
  plan: PlanView;
  catalog: FeatureInfo[];
  current: boolean;
  disabled: boolean;
  onChoose: () => void;
}

export const PlanCard = ({ plan, catalog, current, disabled, onChoose }: PlanCardProps) => {
  const { t } = useTranslation('billing');
  const tokens = (value: number | null) =>
    value === null ? t('unlimited') : value === 0 ? t('none') : formatNumber(value);
  return (
    <Paper
      withBorder
      p="lg"
      style={{ borderColor: current ? cssVar('primary') : undefined, borderWidth: current ? 2 : 1 }}
    >
      <Stack gap="sm" h="100%">
        <Group justify="space-between">
          <Title order={4}>{plan.name}</Title>
          {current && <Badge variant="light">{t('current')}</Badge>}
        </Group>
        <div>
          <Text fw={700} fz={26}>
            {formatPrice(plan, t('free'))}
          </Text>
          <Text size="xs" c="dimmed">
            {plan.price && plan.duration_days
              ? t('perDays', { count: plan.duration_days })
              : t('forever')}
          </Text>
        </div>
        <Text size="sm" c="dimmed">
          {plan.description}
        </Text>
        <List size="sm" spacing={6} icon={null}>
          {catalog.map((f) => {
            const included = plan.features.includes(f.key);
            return (
              <List.Item
                key={f.key}
                icon={
                  included ? (
                    <IconCheck size={16} color={cssVar('success')} />
                  ) : (
                    <IconX size={16} color={cssVar('textMuted')} />
                  )
                }
              >
                <Text size="sm" c={included ? undefined : 'dimmed'}>
                  {f.name}
                </Text>
              </List.Item>
            );
          })}
        </List>
        {plan.features.includes('ai') && (
          <Text size="xs" c="dimmed">
            {t('tokens', {
              daily: tokens(plan.daily_tokens),
              monthly: tokens(plan.monthly_tokens),
            })}
          </Text>
        )}
        {plan.highlights.length > 0 && (
          <List size="xs" c="dimmed">
            {plan.highlights.map((h) => (
              <List.Item key={h}>{h}</List.Item>
            ))}
          </List>
        )}
        <Button mt="auto" disabled={current || disabled || !plan.price} onClick={onChoose}>
          {current ? t('current') : plan.price ? t('choose') : t('included')}
        </Button>
      </Stack>
    </Paper>
  );
};
