import { Alert, Badge, Group, List, Stack, Text } from '@mantine/core';
import { IconAlertTriangle, IconShieldCheck } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import type { GroundingIssue } from '../api';

export const IssuesPanel = ({
  issues,
  factChecked,
}: {
  issues: GroundingIssue[];
  factChecked: boolean;
}) => {
  const { t } = useTranslation('cv');
  const errors = issues.filter((i) => i.severity === 'error');
  if (issues.length === 0)
    return (
      <Alert
        color="green"
        variant="light"
        icon={<IconShieldCheck size={18} />}
        title={t('guard.cleanTitle')}
      >
        {factChecked ? t('guard.cleanChecked') : t('guard.clean')}
      </Alert>
    );
  return (
    <Alert
      color={errors.length ? 'red' : 'yellow'}
      variant="light"
      icon={<IconAlertTriangle size={18} />}
      title={t('guard.title', { count: issues.length })}
    >
      <Stack gap="xs">
        <Text size="sm">{t('guard.body')}</Text>
        <List size="sm" spacing={6}>
          {issues.map((issue, index) => (
            <List.Item key={`${issue.code}-${index}`}>
              <Group gap={6} wrap="nowrap" align="flex-start">
                <Badge
                  size="xs"
                  color={issue.severity === 'error' ? 'red' : 'yellow'}
                  style={{ flexShrink: 0 }}
                >
                  {t(`guard.codes.${issue.code}`, issue.code)}
                </Badge>
                <div>
                  <Text size="sm">{issue.message}</Text>
                  {issue.text && (
                    <Text size="xs" c="dimmed" fs="italic">
                      “{issue.text}”
                    </Text>
                  )}
                </div>
              </Group>
            </List.Item>
          ))}
        </List>
        {!factChecked && <Text size="xs">{t('guard.notChecked')}</Text>}
      </Stack>
    </Alert>
  );
};
