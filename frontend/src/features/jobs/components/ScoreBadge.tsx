import { RingProgress, Text, Tooltip } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { scoreColor } from './format';

export const ScoreBadge = ({
  score,
  size = 56,
}: {
  score: number | null | undefined;
  size?: number;
}) => {
  const { t } = useTranslation('jobs');
  if (score === null || score === undefined) {
    return (
      <Tooltip label={t('match.noProfile')}>
        <RingProgress
          size={size}
          thickness={5}
          sections={[]}
          label={
            <Text ta="center" size="xs" c="dimmed">
              —
            </Text>
          }
        />
      </Tooltip>
    );
  }
  return (
    <RingProgress
      size={size}
      thickness={5}
      roundCaps
      sections={[{ value: score, color: scoreColor(score) }]}
      label={
        <Text ta="center" fw={600} size={size > 60 ? 'lg' : 'sm'}>
          {score}
        </Text>
      }
    />
  );
};
