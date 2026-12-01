import { Group, Paper, SegmentedControl, Stack, Text, Title } from '@mantine/core';
import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

interface ChartCardProps {
  title: string;
  subtitle?: string;
  chart: ReactNode;
  table: ReactNode;
  actions?: ReactNode;
}

/** Every chart ships with a table view (accessibility + exact values). */
export const ChartCard = ({ title, subtitle, chart, table, actions }: ChartCardProps) => {
  const { t } = useTranslation();
  const [view, setView] = useState('chart');
  return (
    <Paper withBorder p="md">
      <Stack gap="sm">
        <Group justify="space-between" align="flex-start">
          <div>
            <Title order={5}>{title}</Title>
            {subtitle && (
              <Text size="xs" c="dimmed">
                {subtitle}
              </Text>
            )}
          </div>
          <Group gap="xs">
            {actions}
            <SegmentedControl
              size="xs"
              value={view}
              onChange={setView}
              data={[
                { value: 'chart', label: t('charts.chart') },
                { value: 'table', label: t('charts.table') },
              ]}
            />
          </Group>
        </Group>
        {view === 'chart' ? chart : table}
      </Stack>
    </Paper>
  );
};
