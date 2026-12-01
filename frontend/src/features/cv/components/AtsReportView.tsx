import {
  Badge,
  Group,
  Paper,
  Progress,
  RingProgress,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { IconCheck, IconX } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { cssVar } from '@/shared/theme/tokens';
import type { ATSReport } from '../api';

const scoreToken = (score: number) => (score >= 75 ? 'success' : score >= 50 ? 'accent' : 'danger');

export const AtsReportView = ({ report }: { report: ATSReport }) => {
  const { t } = useTranslation('cv');
  return (
    <Stack>
      <Paper withBorder p="md">
        <Group align="center">
          <RingProgress
            size={110}
            thickness={10}
            roundCaps
            sections={[{ value: report.score, color: cssVar(scoreToken(report.score)) }]}
            label={
              <Text ta="center" fw={700} size="xl">
                {report.score}
              </Text>
            }
          />
          <Stack gap={4}>
            <Title order={4}>{t('ats.score')}</Title>
            <Text size="sm" c="dimmed">
              {t(`ats.sources.${report.source}`)} · {t('ats.words', { count: report.word_count })}
            </Text>
          </Stack>
        </Group>
      </Paper>
      <SimpleGrid cols={{ base: 1, md: 2 }}>
        {report.checks.map((check) => (
          <Paper withBorder p="sm" key={check.key}>
            <Group justify="space-between" mb={6} wrap="nowrap">
              <Group gap={6}>
                {check.passed ? (
                  <IconCheck size={16} color={cssVar('success')} />
                ) : (
                  <IconX size={16} color={cssVar('danger')} />
                )}
                <Text fw={500} size="sm">
                  {t(`ats.checks.${check.key}`)}
                </Text>
              </Group>
              <Text size="sm" c="dimmed">
                {Math.round(check.score * 100)}%
              </Text>
            </Group>
            <Progress
              value={check.score * 100}
              size="sm"
              color={cssVar(check.passed ? 'success' : 'accent')}
            />
            <Text size="xs" c="dimmed" mt={6}>
              {check.detail}
            </Text>
          </Paper>
        ))}
      </SimpleGrid>
      {(report.matched_keywords.length > 0 || report.missing_keywords.length > 0) && (
        <Paper withBorder p="md">
          <Text fw={500} size="sm" mb={6}>
            {t('ats.keywords')}
          </Text>
          <Group gap={6}>
            {report.matched_keywords.map((k) => (
              <Badge key={k} color="green" variant="light">
                {k}
              </Badge>
            ))}
            {report.missing_keywords.map((k) => (
              <Badge key={k} color="red" variant="outline">
                {k}
              </Badge>
            ))}
          </Group>
          <Text size="xs" c="dimmed" mt="xs">
            {t('ats.keywordsHint')}
          </Text>
        </Paper>
      )}
    </Stack>
  );
};
