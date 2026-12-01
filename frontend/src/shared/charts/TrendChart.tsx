import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartTooltip } from './ChartTooltip';
import { useChartTheme } from './useChartTheme';

export interface TrendPoint {
  label: string;
  value: number;
}

interface TrendChartProps {
  data: TrendPoint[];
  seriesName: string;
  format: (value: number) => string;
  height?: number;
}

export const TrendChart = ({ data, seriesName, format, height = 240 }: TrendChartProps) => {
  const theme = useChartTheme();
  const color = theme.series[0] ?? '';
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <defs>
          <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.25} />
            <stop offset="100%" stopColor={color} stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={theme.chrome.grid} vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fill: theme.chrome.axis, fontSize: 11 }}
          tickLine={false}
          axisLine={{ stroke: theme.chrome.grid }}
          minTickGap={24}
        />
        <YAxis
          tickFormatter={format}
          tick={{ fill: theme.chrome.axis, fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          width={64}
        />
        <Tooltip
          cursor={{ stroke: theme.chrome.cursor, strokeWidth: 1 }}
          content={<ChartTooltip format={format} />}
        />
        <Area
          type="monotone"
          dataKey="value"
          name={seriesName}
          stroke={color}
          strokeWidth={2}
          fill="url(#trendFill)"
          activeDot={{ r: 5, stroke: theme.surface, strokeWidth: 2 }}
          dot={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
};
