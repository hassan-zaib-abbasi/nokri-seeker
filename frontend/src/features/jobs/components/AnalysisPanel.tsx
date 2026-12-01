import {
  Alert,
  Badge,
  Button,
  Group,
  List,
  Paper,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { IconAlertTriangle, IconSparkles } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useAnalyze, type JobAnalysis } from '../api';

const VERDICT_COLOR = { apply: 'green', consider: 'amber', skip: 'red' } as const;

export const AnalysisPanel = ({
  jobId,
  analysis,
}: {
  jobId: string;
  analysis: JobAnalysis | null;
}) => {
  const { t } = useTranslation('jobs');
  const analyze = useAnalyze(jobId);

  if (!analysis) {
    return (
      <Paper withBorder p="md">
        <Stack align="flex-start">
          <Title order={5}>{t('analysis.title')}</Title>
          <Text size="sm" c="dimmed">
            {t('analysis.hint')}
          </Text>
          <ErrorAlert error={analyze.error} />
          <Button
            leftSection={<IconSparkles size={16} />}
            loading={analyze.isPending}
            onClick={() => analyze.mutate()}
          >
            {t('analysis.run')}
          </Button>
        </Stack>
      </Paper>
    );
  }

  return (
    <Paper withBorder p="md">
      <Stack>
        <Group justify="space-between">
          <Title order={5}>{t('analysis.title')}</Title>
          <Badge size="lg" color={VERDICT_COLOR[analysis.verdict]}>
            {t(`analysis.verdict.${analysis.verdict}`)}
          </Badge>
        </Group>
        <Text size="sm">{analysis.summary}</Text>
        <List size="sm" spacing={4}>
          {analysis.verdict_reasons.map((r) => (
            <List.Item key={r}>{r}</List.Item>
          ))}
        </List>
        <SimpleGrid cols={{ base: 1, sm: 2 }}>
          <div>
            <Text fw={500} size="sm" mb={4}>
              {t('analysis.mustHave')}
            </Text>
            <Group gap={4}>
              {analysis.must_have.map((s) => (
                <Badge key={s.name} variant="light">
                  {s.name}
                  {s.years ? ` · ${s.years}y` : ''}
                </Badge>
              ))}
            </Group>
          </div>
          <div>
            <Text fw={500} size="sm" mb={4}>
              {t('analysis.niceToHave')}
            </Text>
            <Group gap={4}>
              {analysis.nice_to_have.map((s) => (
                <Badge key={s.name} variant="outline">
                  {s.name}
                </Badge>
              ))}
            </Group>
          </div>
        </SimpleGrid>
        {analysis.red_flags.length > 0 && (
          <Alert
            color="red"
            variant="light"
            icon={<IconAlertTriangle size={18} />}
            title={t('analysis.redFlags')}
          >
            <List size="sm">
              {analysis.red_flags.map((f) => (
                <List.Item key={f}>{f}</List.Item>
              ))}
            </List>
          </Alert>
        )}
        {analysis.talking_points.length > 0 && (
          <div>
            <Text fw={500} size="sm" mb={4}>
              {t('analysis.talkingPoints')}
            </Text>
            <List size="sm">
              {analysis.talking_points.map((p) => (
                <List.Item key={p}>{p}</List.Item>
              ))}
            </List>
          </div>
        )}
        <Group justify="flex-end">
          <Button
            variant="subtle"
            size="xs"
            loading={analyze.isPending}
            onClick={() => analyze.mutate()}
          >
            {t('analysis.refresh')}
          </Button>
        </Group>
      </Stack>
    </Paper>
  );
};
