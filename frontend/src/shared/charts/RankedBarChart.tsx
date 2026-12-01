import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ChartTooltip } from './ChartTooltip';
import { useChartTheme } from './useChartTheme';

export interface RankedItem {
  key: string;
  label: string;
  value: number;
}

interface RankedBarChartProps {
  items: RankedItem[];
  seriesName: string;
  format: (value: number) => string;
  otherLabel: string;
  maxBars?: number;
}

/** Horizontal magnitude comparison; beyond maxBars the tail folds into "Other" (never a new hue). */
export const RankedBarChart = ({
  items,
  seriesName,
  format,
  otherLabel,
  maxBars = 6,
}: RankedBarChartProps) => {
  const theme = useChartTheme();
  const sorted = [...items].sort((a, b) => b.value - a.value);
  const head = sorted.slice(0, maxBars - 1);
  const tail = sorted.slice(maxBars - 1);
  const rows =
    tail.length > 1
      ? [
          ...head,
          { key: '__other__', label: otherLabel, value: tail.reduce((s, i) => s + i.value, 0) },
        ]
      : sorted;
  const color = theme.series[0] ?? '';

  return (
    <ResponsiveContainer width="100%" height={Math.max(rows.length * 36 + 24, 120)}>
      <BarChart
        data={rows}
        layout="vertical"
        margin={{ top: 4, right: 16, bottom: 4, left: 8 }}
        barCategoryGap={2}
      >
        <CartesianGrid stroke={theme.chrome.grid} horizontal={false} />
        <XAxis
          type="number"
          tickFormatter={format}
          tick={{ fill: theme.chrome.axis, fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          type="category"
          dataKey="label"
          width={130}
          tick={{ fill: theme.text, fontSize: 12 }}
          tickLine={false}
          axisLine={false}
        />
        <Tooltip cursor={{ fill: theme.chrome.grid }} content={<ChartTooltip format={format} />} />
        <Bar dataKey="value" name={seriesName} radius={[0, 4, 4, 0]} maxBarSize={22} fill={color} />
      </BarChart>
    </ResponsiveContainer>
  );
};
