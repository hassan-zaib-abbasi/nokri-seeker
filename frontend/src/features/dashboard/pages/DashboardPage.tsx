import {
  Anchor,
  Badge,
  Button,
  Grid,
  Group,
  Paper,
  Progress,
  RingProgress,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from '@mantine/core';
import {
  IconBell,
  IconBriefcase,
  IconFileText,
  IconMessages,
  IconSparkles,
  IconTargetArrow,
} from '@tabler/icons-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { STATUSES, useUpdateReminder } from '@/features/applications';
import { usageRatio } from '@/shared/ai/useMyAIUsage';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { formatDateTime, formatPercent } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { cssVar } from '@/shared/theme/tokens';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { PageHeader } from '@/shared/ui/PageHeader';
import { StatTile } from '@/shared/ui/StatTile';
import { useDashboard } from '../api';

const Section = ({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) => (
  <Paper withBorder p="md" h="100%">
    <Group justify="space-between" mb="sm">
      <Title order={5}>{title}</Title>
      {action}
    </Group>
    {children}
  </Paper>
);

const Empty = ({ children }: { children: ReactNode }) => (
  <Text size="sm" c="dimmed">
    {children}
  </Text>
);

const DashboardPage = () => {
  const { t } = useTranslation('dashboard');
  const { t: ta } = useTranslation('applications');
  const name = useSessionStore((s) => s.user?.full_name ?? '');
  const dashboard = useDashboard();
  const updateReminder = useUpdateReminder();

  if (dashboard.isLoading) return <FullPageLoader />;
  if (!dashboard.data) return <ErrorAlert error={dashboard.error} />;
  const d = dashboard.data;
  const counts = d.applications_by_status;
  const total = STATUSES.reduce((sum, s) => sum + (counts[s] ?? 0), 0);
  const quotaUsed = Math.max(0, ...d.ai_usage.periods.map(usageRatio));

  return (
    <Stack>
      <PageHeader title={t('greeting', { name })} description={t('subtitle')} />
      <SimpleGrid cols={{ base: 1, xs: 2, md: 4 }}>
        <StatTile
          tone="info"
          label={t('tiles.applications')}
          value={total}
          icon={<IconBriefcase />}
          to={paths.applications}
        />
        <StatTile
          tone="warm"
          label={t('tiles.interviewing')}
          value={counts.interviewing ?? 0}
          icon={<IconMessages />}
          to={paths.applications}
        />
        <StatTile
          tone="highlight"
          label={t('tiles.matches')}
          value={d.new_matches}
          icon={<IconTargetArrow />}
          to={paths.jobs}
        />
        <StatTile
          tone="alert"
          label={t('tiles.documents')}
          value={d.documents}
          icon={<IconFileText />}
          to={paths.documents}
        />
      </SimpleGrid>

      <Paper withBorder p="md">
        <Title order={5} mb="sm">
          {t('pipeline')}
        </Title>
        <SimpleGrid cols={{ base: 2, sm: 5 }}>
          {STATUSES.map((s) => (
            <Stack key={s} gap={2}>
              <Text size="xs" c="dimmed">
                {ta(`statuses.${s}`)}
              </Text>
              <Text fw={600} size="lg">
                {counts[s] ?? 0}
              </Text>
              <Progress value={total ? ((counts[s] ?? 0) / total) * 100 : 0} size="sm" />
            </Stack>
          ))}
        </SimpleGrid>
      </Paper>

      <Grid>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Section
            title={t('matches.title')}
            action={
              <Anchor component={Link} to={paths.jobs} size="sm">
                {t('matches.search')}
              </Anchor>
            }
          >
            <Stack gap="xs">
              {d.top_matches.map((m) => (
                <Group key={m.job_id} justify="space-between" wrap="nowrap">
                  <div style={{ minWidth: 0 }}>
                    <Anchor
                      component={Link}
                      to={paths.job(m.job_id)}
                      size="sm"
                      fw={500}
                      lineClamp={1}
                    >
                      {m.title}
                    </Anchor>
                    <Text size="xs" c="dimmed" lineClamp={1}>
                      {m.company}
                      {m.location ? ` · ${m.location}` : ''}
                    </Text>
                  </div>
                  <Badge variant="light">{m.score}%</Badge>
                </Group>
              ))}
              {d.top_matches.length === 0 && (
                <Empty>{t('matches.empty', { threshold: d.match_threshold })}</Empty>
              )}
            </Stack>
          </Section>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Section title={t('reminders.title')}>
            <Stack gap="xs">
              {d.upcoming_reminders.map((r) => (
                <Group key={r.id} justify="space-between" wrap="nowrap">
                  <div style={{ minWidth: 0 }}>
                    <Text size="sm" fw={500} lineClamp={1}>
                      <IconBell size={14} /> {r.title}
                    </Text>
                    <Text size="xs" c="dimmed" lineClamp={1}>
                      {formatDateTime(r.due_at)}
                      {r.company ? ` · ${r.company}` : ''}
                    </Text>
                  </div>
                  <Button
                    size="xs"
                    style={{ flexShrink: 0 }}
                    variant="light"
                    onClick={() => updateReminder.mutate({ id: r.id, status: 'done' })}
                  >
                    {t('reminders.done')}
                  </Button>
                </Group>
              ))}
              {d.upcoming_reminders.length === 0 && <Empty>{t('reminders.empty')}</Empty>}
            </Stack>
          </Section>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Section title={t('activity.title')}>
            <Stack gap="xs">
              {d.recent_activity.map((a, i) => (
                <Group key={`${a.application_id}-${i}`} justify="space-between" wrap="nowrap">
                  <div style={{ minWidth: 0 }}>
                    <Text size="sm" lineClamp={1}>
                      <Text span fw={500}>
                        {a.job_title}
                      </Text>{' '}
                      · {a.company}
                    </Text>
                    <Text size="xs" c="dimmed">
                      {formatDateTime(a.at)}
                    </Text>
                  </div>
                  <Badge variant="outline" size="sm">
                    {a.status ? ta(`statuses.${a.status}`) : ta(`events.${a.kind}`, a.kind)}
                  </Badge>
                </Group>
              ))}
              {d.recent_activity.length === 0 && <Empty>{t('activity.empty')}</Empty>}
            </Stack>
          </Section>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack h="100%">
            <Section
              title={t('profile.title')}
              action={
                <Anchor component={Link} to={paths.profile} size="sm">
                  {t('profile.improve')}
                </Anchor>
              }
            >
              <Group>
                <RingProgress
                  size={84}
                  thickness={8}
                  roundCaps
                  sections={[{ value: d.profile_completeness, color: cssVar('primary') }]}
                  label={
                    <Text ta="center" fw={600} size="sm">
                      {d.profile_completeness}%
                    </Text>
                  }
                />
                <Stack gap={2}>
                  <Text size="sm" fw={500}>
                    <IconSparkles size={14} /> {t('tiles.aiQuota')}
                  </Text>
                  <Text size="sm" c="dimmed">
                    {formatPercent(quotaUsed)}
                  </Text>
                </Stack>
              </Group>
            </Section>
            <Section title={t('gaps.title')}>
              <Text size="xs" c="dimmed" mb="xs">
                {t('gaps.hint')}
              </Text>
              <Group gap={6}>
                {d.skill_gaps.map((g) => (
                  <Badge key={g.skill} variant="light" color="orange">
                    {g.skill} · {t('gaps.jobs', { count: g.jobs })}
                  </Badge>
                ))}
                {d.skill_gaps.length === 0 && <Empty>{t('gaps.empty')}</Empty>}
              </Group>
            </Section>
          </Stack>
        </Grid.Col>
      </Grid>
    </Stack>
  );
};

export default DashboardPage;
