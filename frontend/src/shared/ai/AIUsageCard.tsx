import { Alert, Group, Paper, Progress, Stack, Text, Title } from '@mantine/core';
import { IconAlertTriangle } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { formatNumber, formatPercent, formatUsd } from '@/shared/lib/format';
import { usageRatio, useMyAIUsage } from './useMyAIUsage';

export const AIUsageCard = () => {
  const { t } = useTranslation('account');
  const usage = useMyAIUsage();
  if (!usage.data) return null;
  return (
    <Paper withBorder p="lg">
      <Stack gap="sm">
        <Title order={4}>{t('aiUsage.title')}</Title>
        {!usage.data.allowed && (
          <Alert color="red" variant="light" icon={<IconAlertTriangle size={18} />}>
            {t('aiUsage.exhausted')}
          </Alert>
        )}
        {usage.data.allowed && usage.data.warning && (
          <Alert color="amber" variant="light" icon={<IconAlertTriangle size={18} />}>
            {t('aiUsage.warning')}
          </Alert>
        )}
        {usage.data.periods.map((period) => {
          const ratio = usageRatio(period);
          const limited = Boolean(period.token_limit ?? period.cost_limit_usd);
          return (
            <div key={period.period}>
              <Group justify="space-between">
                <Text size="sm" fw={500}>
                  {t(`aiUsage.${period.period}`)}
                </Text>
                <Text size="sm" c="dimmed">
                  {formatNumber(period.tokens)} {t('aiUsage.tokens')} · {formatUsd(period.cost_usd)}
                  {limited
                    ? ` · ${formatPercent(Math.min(ratio, 1))}`
                    : ` · ${t('aiUsage.unlimited')}`}
                </Text>
              </Group>
              {limited && (
                <Progress
                  value={Math.min(ratio, 1) * 100}
                  color={ratio >= 1 ? 'red' : ratio >= usage.data.warn_ratio ? 'amber' : 'navy'}
                  mt={6}
                />
              )}
            </div>
          );
        })}
      </Stack>
    </Paper>
  );
};
