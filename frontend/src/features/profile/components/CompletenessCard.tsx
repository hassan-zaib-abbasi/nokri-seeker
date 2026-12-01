import { Badge, Group, Paper, RingProgress, Stack, Text } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { useCompleteness } from '../api';

export const CompletenessCard = () => {
  const { t } = useTranslation('profile');
  const completeness = useCompleteness();
  const score = completeness.data?.score ?? 0;
  const color = score >= 80 ? 'green' : score >= 50 ? 'amber' : 'red';
  return (
    <Paper withBorder p="md">
      <Group wrap="nowrap" align="center">
        <RingProgress
          size={88}
          thickness={8}
          roundCaps
          sections={[{ value: score, color }]}
          label={
            <Text ta="center" fw={600} size="lg">
              {score}%
            </Text>
          }
        />
        <Stack gap={6}>
          <Text fw={500}>{t('completeness.title')}</Text>
          <Group gap={4}>
            {(completeness.data?.missing ?? []).map((key) => (
              <Badge key={key} variant="light" color="gray" size="sm">
                {t(`completeness.items.${key}`)}
              </Badge>
            ))}
            {completeness.data?.missing.length === 0 && (
              <Text size="sm" c="dimmed">
                {t('completeness.done')}
              </Text>
            )}
          </Group>
        </Stack>
      </Group>
    </Paper>
  );
};
