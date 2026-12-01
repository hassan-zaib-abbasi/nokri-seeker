import { ActionIcon, Badge, Group, Paper, Stack, Text, Tooltip } from '@mantine/core';
import {
  IconBookmark,
  IconBookmarkFilled,
  IconEyeOff,
  IconMapPin,
  IconExternalLink,
} from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { useSetState, type MatchedJob } from '../api';
import { daysAgo, formatSalary } from './format';
import { ScoreBadge } from './ScoreBadge';

const skillsDetails = (item: MatchedJob) => {
  const skills = item.match?.components.find((c) => c.key === 'skills');
  return {
    matched: (skills?.details.matched as string[] | undefined) ?? [],
    missing: (skills?.details.missing as string[] | undefined) ?? [],
  };
};

export const JobCard = ({ item }: { item: MatchedJob }) => {
  const { t } = useTranslation('jobs');
  const setState = useSetState();
  const { job } = item;
  const { matched, missing } = skillsDetails(item);
  const salary = formatSalary(job);
  const age = daysAgo(job.posted_at ?? job.first_seen_at);

  return (
    <Paper withBorder p="md">
      <Group align="flex-start" wrap="nowrap" gap="md">
        <ScoreBadge score={item.match?.score} />
        <Stack gap={4} style={{ flex: 1, minWidth: 0 }}>
          <Group justify="space-between" wrap="nowrap" align="flex-start">
            <div style={{ minWidth: 0 }}>
              <Text
                component={Link}
                to={paths.job(job.id)}
                fw={600}
                lineClamp={1}
                style={{ textDecoration: 'none', color: 'inherit' }}
              >
                {job.title}
              </Text>
              <Text size="sm" c="dimmed" lineClamp={1}>
                {job.company}
                {job.location && (
                  <>
                    {' · '}
                    <IconMapPin size={12} style={{ verticalAlign: -1 }} /> {job.location}
                  </>
                )}
              </Text>
            </div>
            <Group gap={4} wrap="nowrap">
              <Tooltip label={item.state.saved ? t('actions.unsave') : t('actions.save')}>
                <ActionIcon
                  variant="subtle"
                  aria-label={t('actions.save')}
                  onClick={() => setState.mutate({ jobId: job.id, saved: !item.state.saved })}
                >
                  {item.state.saved ? <IconBookmarkFilled size={18} /> : <IconBookmark size={18} />}
                </ActionIcon>
              </Tooltip>
              <Tooltip label={t('actions.hide')}>
                <ActionIcon
                  variant="subtle"
                  color="gray"
                  aria-label={t('actions.hide')}
                  onClick={() => setState.mutate({ jobId: job.id, hidden: true })}
                >
                  <IconEyeOff size={18} />
                </ActionIcon>
              </Tooltip>
              <Tooltip label={t('actions.openOriginal')}>
                <ActionIcon
                  variant="subtle"
                  component="a"
                  href={job.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={t('actions.openOriginal')}
                >
                  <IconExternalLink size={18} />
                </ActionIcon>
              </Tooltip>
            </Group>
          </Group>
          <Group gap={6}>
            <Badge variant="light" size="sm">
              {t(`workModes.${job.work_mode}`)}
            </Badge>
            {salary && (
              <Badge variant="light" color="green" size="sm">
                {salary}
              </Badge>
            )}
            {age !== null && (
              <Text size="xs" c="dimmed">
                {age === 0 ? t('card.today') : t('card.daysAgo', { count: age })}
              </Text>
            )}
            <Text size="xs" c="dimmed">
              · {job.sources.map((s) => t(`sources.${s.source}`, s.source)).join(', ')}
            </Text>
            {item.match?.deal_breakers.length ? (
              <Badge color="red" size="sm" variant="light">
                {t('card.dealBreaker', { items: item.match.deal_breakers.join(', ') })}
              </Badge>
            ) : null}
          </Group>
          {(matched.length > 0 || missing.length > 0) && (
            <Group gap={4} mt={4}>
              {matched.slice(0, 8).map((s) => (
                <Badge key={s} size="xs" color="green" variant="dot">
                  {s}
                </Badge>
              ))}
              {missing.slice(0, 6).map((s) => (
                <Badge key={s} size="xs" color="red" variant="dot">
                  {s}
                </Badge>
              ))}
            </Group>
          )}
        </Stack>
      </Group>
    </Paper>
  );
};
