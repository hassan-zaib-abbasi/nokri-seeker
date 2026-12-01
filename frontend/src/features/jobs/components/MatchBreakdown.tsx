import { Badge, Group, Paper, Progress, Stack, Text, Title } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import type { Component, Match } from '../api';
import { scoreColor } from './format';

const list = (value: unknown) => (Array.isArray(value) ? (value as string[]) : []);

const Explanation = ({ component }: { component: Component }) => {
  const { t } = useTranslation('jobs');
  const d = component.details;
  if (component.key === 'skills') {
    return (
      <Stack gap={4}>
        <Group gap={4}>
          {list(d.matched).map((s) => (
            <Badge key={s} color="green" variant="light" size="sm">
              {s}
            </Badge>
          ))}
        </Group>
        {list(d.missing).length > 0 && (
          <Text size="sm" component="div">
            {t('explain.missing')}{' '}
            {list(d.missing).map((s) => (
              <Badge key={s} color="red" variant="light" size="sm" mr={4}>
                {s}
              </Badge>
            ))}
          </Text>
        )}
        {list(d.missing_nice).length > 0 && (
          <Text size="xs" c="dimmed">
            {t('explain.missingNice', { skills: list(d.missing_nice).join(', ') })}
          </Text>
        )}
      </Stack>
    );
  }
  if (component.key === 'experience') {
    const parts = [];
    if (d.required_years !== null && d.required_years !== undefined) {
      parts.push(t('explain.years', { need: d.required_years, have: d.candidate_years ?? '?' }));
    }
    if (d.job_seniority) {
      parts.push(
        t('explain.seniority', { job: d.job_seniority, you: d.candidate_seniority ?? '?' }),
      );
    }
    return <Text size="sm">{parts.join(' · ') || t('explain.notStated')}</Text>;
  }
  if (component.key === 'preferences') {
    const parts = [];
    if (d.work_mode_ok !== undefined)
      parts.push(t(d.work_mode_ok ? 'explain.modeOk' : 'explain.modeNo'));
    if (d.location_ok !== undefined)
      parts.push(t(d.location_ok ? 'explain.locationOk' : 'explain.locationNo'));
    if (d.salary_ok !== undefined) {
      parts.push(
        t('explain.salary', { offered: d.offered_usd_month, expected: d.expected_usd_month }),
      );
    }
    if (d.title_fit !== undefined)
      parts.push(t('explain.titleFit', { fit: Math.round(Number(d.title_fit) * 100) }));
    return <Text size="sm">{parts.join(' · ') || t('explain.noPreferences')}</Text>;
  }
  if (component.key === 'role') {
    return (
      <Text size="sm">
        {d.closest_role ? t('explain.role', { role: d.closest_role }) : t('explain.noRole')}
      </Text>
    );
  }
  return <Text size="sm">{t('explain.semantic')}</Text>;
};

export const MatchBreakdown = ({ match }: { match: Match }) => {
  const { t } = useTranslation('jobs');
  return (
    <Paper withBorder p="md">
      <Stack gap="md">
        <Title order={5}>{t('match.breakdown')}</Title>
        {match.components.map((component) => (
          <div key={component.key}>
            <Group justify="space-between" mb={4}>
              <Text size="sm" fw={500}>
                {t(`components.${component.key}`)}
              </Text>
              <Text size="sm" c="dimmed">
                {component.value === null ? t('match.na') : `${Math.round(component.value * 100)}%`}
              </Text>
            </Group>
            {component.value !== null && (
              <Progress
                value={component.value * 100}
                color={scoreColor(component.value * 100)}
                size="sm"
                mb={6}
              />
            )}
            <Explanation component={component} />
          </div>
        ))}
        {match.deal_breakers.length > 0 && (
          <Text size="sm" c="red">
            {t('card.dealBreaker', { items: match.deal_breakers.join(', ') })}
          </Text>
        )}
        <Text size="xs" c="dimmed">
          {t(`match.method.${match.semantic_method}`, match.semantic_method)}
        </Text>
      </Stack>
    </Paper>
  );
};
