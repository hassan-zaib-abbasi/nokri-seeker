import { Paper, Text } from '@mantine/core';
import { useChartTheme } from './useChartTheme';

interface TooltipEntry {
  name?: string | number;
  value?: number | string | (number | string)[];
  color?: string;
}

interface ChartTooltipProps {
  active?: boolean;
  label?: string | number;
  payload?: TooltipEntry[];
  format: (value: number) => string;
}

export const ChartTooltip = ({ active, label, payload, format }: ChartTooltipProps) => {
  const theme = useChartTheme();
  if (!active || !payload?.length) return null;
  return (
    <Paper shadow="md" p="xs" withBorder style={{ background: theme.surface }}>
      {label !== undefined && (
        <Text size="xs" c="dimmed" mb={2}>
          {label}
        </Text>
      )}
      {payload.map((entry) => (
        <Text key={String(entry.name)} size="sm" fw={500}>
          <span
            style={{
              display: 'inline-block',
              width: 8,
              height: 8,
              borderRadius: 2,
              background: entry.color,
              marginRight: 6,
            }}
          />
          {entry.name}: {format(Number(entry.value ?? 0))}
        </Text>
      ))}
    </Paper>
  );
};
