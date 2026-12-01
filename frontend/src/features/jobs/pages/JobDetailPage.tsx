import {
  Anchor,
  Badge,
  Breadcrumbs,
  Button,
  Grid,
  Group,
  Paper,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import { IconBookmark, IconBookmarkFilled, IconExternalLink } from '@tabler/icons-react';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { Link, useParams } from 'react-router';
import { TrackApplicationButton } from '@/features/applications';
import { CVActions } from '@/features/cv';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { useJobDetail, useSetState } from '../api';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { formatSalary } from '../components/format';
import { MatchBreakdown } from '../components/MatchBreakdown';
import { ScoreBadge } from '../components/ScoreBadge';

const JobDetailPage = () => {
  const { jobId = '' } = useParams();
  const { t } = useTranslation('jobs');
  const detail = useJobDetail(jobId);
  const setState = useSetState();
  const ai = useFeature('ai');
  const tracking = useFeature('applications');
  const studio = useFeature('cv_studio');
  const { mutate } = setState;

  useEffect(() => {
    if (jobId) mutate({ jobId, viewed: true });
  }, [jobId, mutate]);

  if (detail.isLoading) return <FullPageLoader />;
  if (!detail.data) return <ErrorAlert error={detail.error} />;
  const { item, analysis } = detail.data;
  const { job } = item;
  const salary = formatSalary(job);

  return (
    <Stack>
      <Breadcrumbs>
        <Anchor component={Link} to={paths.jobs}>
          {t('title')}
        </Anchor>
        <Text lineClamp={1}>{job.title}</Text>
      </Breadcrumbs>
      <Paper withBorder p="md">
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <Group align="flex-start" wrap="nowrap">
            <ScoreBadge score={item.match?.score} size={72} />
            <div>
              <Title order={3}>{job.title}</Title>
              <Text c="dimmed">
                {job.company}
                {job.location ? ` · ${job.location}` : ''}
              </Text>
              <Group gap={6} mt={6}>
                <Badge variant="light">{t(`workModes.${job.work_mode}`)}</Badge>
                {job.employment_type && <Badge variant="outline">{job.employment_type}</Badge>}
                {salary && (
                  <Badge variant="light" color="green">
                    {salary}
                  </Badge>
                )}
                {job.private && <Badge color="gray">{t('detail.private')}</Badge>}
              </Group>
            </div>
          </Group>
          <Stack gap="xs" align="flex-end">
            <Button
              component="a"
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              leftSection={<IconExternalLink size={16} />}
            >
              {t('actions.apply')}
            </Button>
            <Button
              variant="light"
              leftSection={
                item.state.saved ? <IconBookmarkFilled size={16} /> : <IconBookmark size={16} />
              }
              onClick={() => mutate({ jobId, saved: !item.state.saved })}
            >
              {item.state.saved ? t('actions.unsave') : t('actions.save')}
            </Button>
            {tracking && <TrackApplicationButton jobId={jobId} />}
            {studio && <CVActions jobId={jobId} />}
          </Stack>
        </Group>
      </Paper>
      <Grid>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Stack>
            {(ai || analysis) && <AnalysisPanel jobId={jobId} analysis={analysis} />}
            <Paper withBorder p="md">
              <Title order={5} mb="sm">
                {t('detail.description')}
              </Title>
              <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
                {job.description || t('detail.noDescription')}
              </Text>
            </Paper>
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack>
            {item.match ? (
              <MatchBreakdown match={item.match} />
            ) : (
              <Paper withBorder p="md">
                <Text size="sm" c="dimmed">
                  {t('match.noProfile')}
                </Text>
              </Paper>
            )}
            <Paper withBorder p="md">
              <Title order={5} mb="xs">
                {t('detail.sources')}
              </Title>
              {job.sources.map((s) => (
                <Text key={s.source + s.external_id} size="sm">
                  <Anchor href={s.url} target="_blank" rel="noopener noreferrer">
                    {t(`sources.${s.source}`, s.source)}
                  </Anchor>{' '}
                  · {formatDateTime(s.fetched_at)}
                </Text>
              ))}
              <Group gap={4} mt="sm">
                {job.skills.map((s) => (
                  <Badge key={s} size="sm" variant="outline">
                    {s}
                  </Badge>
                ))}
              </Group>
            </Paper>
          </Stack>
        </Grid.Col>
      </Grid>
    </Stack>
  );
};

export default JobDetailPage;
