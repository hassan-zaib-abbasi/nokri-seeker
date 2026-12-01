import {
  Button,
  Group,
  Paper,
  SegmentedControl,
  SimpleGrid,
  Stack,
  Table,
  Text,
} from '@mantine/core';
import { DatePickerInput } from '@mantine/dates';
import {
  IconAlertTriangle,
  IconBolt,
  IconCoin,
  IconDatabase,
  IconFileTypeCsv,
  IconFileTypePdf,
  IconStack2,
} from '@tabler/icons-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ChartCard } from '@/shared/charts/ChartCard';
import { RankedBarChart } from '@/shared/charts/RankedBarChart';
import { TrendChart } from '@/shared/charts/TrendChart';
import { downloadFile } from '@/shared/files/download';
import { formatMs, formatNumber, formatPercent, formatUsd, isoDate } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifyError } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { StatTile } from '@/shared/ui/StatTile';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  usageExportParams,
  useTopConsumers,
  useUsageReport,
  type GroupKey,
  type UsageRow,
} from '../ai/api';

const PRESETS = [7, 30, 90] as const;
const BREAKDOWN: GroupKey[] = ['feature', 'model'];

const daysAgo = (days: number) => {
  const date = new Date();
  date.setDate(date.getDate() - days + 1);
  return isoDate(date);
};

const UsageTable = ({ rows, columns }: { rows: UsageRow[]; columns: GroupKey[] }) => {
  const { t } = useTranslation('admin');
  return (
    <Table.ScrollContainer minWidth={640}>
      <Table striped verticalSpacing="xs" fz="sm">
        <Table.Thead>
          <Table.Tr>
            {columns.map((c) => (
              <Table.Th key={c}>{t(`usage.groups.${c}`)}</Table.Th>
            ))}
            <Table.Th ta="right">{t('usage.requests')}</Table.Th>
            <Table.Th ta="right">{t('usage.tokensIn')}</Table.Th>
            <Table.Th ta="right">{t('usage.tokensOut')}</Table.Th>
            <Table.Th ta="right">{t('usage.cost')}</Table.Th>
            <Table.Th ta="right">{t('usage.errorRate')}</Table.Th>
            <Table.Th ta="right">{t('usage.latency')}</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {rows.map((row, index) => (
            <Table.Tr key={index}>
              {columns.map((c) => (
                <Table.Td key={c}>
                  {c === 'user_id' ? (row.user_email ?? row.keys[c]) : row.keys[c]}
                </Table.Td>
              ))}
              <Table.Td ta="right">{formatNumber(row.requests)}</Table.Td>
              <Table.Td ta="right">
                {formatNumber(row.input_tokens + row.cache_read_tokens + row.cache_write_tokens)}
              </Table.Td>
              <Table.Td ta="right">{formatNumber(row.output_tokens)}</Table.Td>
              <Table.Td ta="right">{formatUsd(row.cost_usd)}</Table.Td>
              <Table.Td ta="right">{formatPercent(row.error_rate)}</Table.Td>
              <Table.Td ta="right">{formatMs(row.avg_latency_ms)}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {rows.length === 0 && (
        <Text c="dimmed" ta="center" p="md" size="sm">
          {t('usage.empty')}
        </Text>
      )}
    </Table.ScrollContainer>
  );
};

const AIUsagePage = () => {
  const { t } = useTranslation('admin');
  const errorMessage = useErrorMessage();
  const [range, setRange] = useState<[string | null, string | null]>([
    daysAgo(30),
    isoDate(new Date()),
  ]);
  const [preset, setPreset] = useState('30');
  const query = {
    date_from: range[0] ?? daysAgo(30),
    date_to: range[1] ?? range[0] ?? isoDate(new Date()),
  };
  const byDate = useUsageReport(query, ['date']);
  const byFeature = useUsageReport(query, ['feature']);
  const byModel = useUsageReport(query, ['model']);
  const breakdown = useUsageReport(query, BREAKDOWN);
  const top = useTopConsumers(query);
  const totals = breakdown.data?.totals;

  const trend = useMemo(
    () =>
      [...(byDate.data?.rows ?? [])]
        .sort((a, b) => (a.keys.date ?? '').localeCompare(b.keys.date ?? ''))
        .map((row) => ({ label: row.keys.date ?? '', value: row.cost_usd })),
    [byDate.data],
  );
  const toItems = (rows: UsageRow[] | undefined, key: GroupKey) =>
    (rows ?? []).map((row) => ({
      key: row.keys[key] ?? '',
      label: row.keys[key] ?? '',
      value: row.cost_usd,
    }));

  const exportAs = (format: 'csv' | 'pdf') => {
    downloadFile(
      '/admin/ai-usage/export',
      `ai-usage-${query.date_from}-${query.date_to}.${format}`,
      usageExportParams(query, ['user_id', 'feature', 'model'], format),
    ).catch((error: unknown) => notifyError(errorMessage(error)));
  };

  return (
    <Stack>
      <PageHeader
        title={t('usage.title')}
        description={t('usage.subtitle')}
        actions={
          <>
            <Button
              variant="light"
              leftSection={<IconFileTypeCsv size={16} />}
              onClick={() => exportAs('csv')}
            >
              CSV
            </Button>
            <Button
              variant="light"
              leftSection={<IconFileTypePdf size={16} />}
              onClick={() => exportAs('pdf')}
            >
              PDF
            </Button>
          </>
        }
      />
      <Group>
        <SegmentedControl
          value={preset}
          onChange={(value) => {
            setPreset(value);
            setRange([daysAgo(Number(value)), isoDate(new Date())]);
          }}
          data={[
            ...PRESETS.map((d) => ({ value: String(d), label: t('usage.lastDays', { count: d }) })),
            { value: 'custom', label: t('usage.custom'), disabled: true },
          ]}
        />
        <DatePickerInput
          type="range"
          value={range}
          onChange={(value) => {
            setPreset('custom');
            setRange(value);
          }}
          maxDate={isoDate(new Date())}
          w={340}
        />
      </Group>
      <ErrorAlert error={breakdown.error} />
      <SimpleGrid cols={{ base: 2, sm: 3, lg: 6 }}>
        <StatTile
          tone="info"
          icon={<IconCoin size={20} />}
          label={t('usage.cost')}
          value={formatUsd(totals?.cost_usd ?? 0)}
        />
        <StatTile
          tone="warm"
          icon={<IconBolt size={20} />}
          label={t('usage.requests')}
          value={formatNumber(totals?.requests ?? 0)}
        />
        <StatTile
          tone="highlight"
          icon={<IconStack2 size={20} />}
          label={t('usage.tokens')}
          value={formatNumber(
            (totals?.input_tokens ?? 0) +
              (totals?.output_tokens ?? 0) +
              (totals?.cache_read_tokens ?? 0) +
              (totals?.cache_write_tokens ?? 0),
          )}
        />
        <StatTile
          tone="neutral"
          icon={<IconDatabase size={20} />}
          label={t('usage.cacheHits')}
          value={formatNumber(totals?.cache_hits ?? 0)}
        />
        <StatTile
          tone="alert"
          icon={<IconAlertTriangle size={20} />}
          label={t('usage.errorRate')}
          value={formatPercent(totals?.error_rate ?? 0)}
        />
        <StatTile
          tone="neutral"
          label={t('usage.latency')}
          value={formatMs(totals?.avg_latency_ms ?? 0)}
        />
      </SimpleGrid>
      <ChartCard
        title={t('usage.costOverTime')}
        subtitle={t('usage.costOverTimeHint')}
        chart={<TrendChart data={trend} seriesName={t('usage.cost')} format={formatUsd} />}
        table={<UsageTable rows={byDate.data?.rows ?? []} columns={['date']} />}
      />
      <SimpleGrid cols={{ base: 1, md: 2 }}>
        <ChartCard
          title={t('usage.byFeature')}
          chart={
            <RankedBarChart
              items={toItems(byFeature.data?.rows, 'feature')}
              seriesName={t('usage.cost')}
              format={formatUsd}
              otherLabel={t('usage.other')}
            />
          }
          table={<UsageTable rows={byFeature.data?.rows ?? []} columns={['feature']} />}
        />
        <ChartCard
          title={t('usage.byModel')}
          chart={
            <RankedBarChart
              items={toItems(byModel.data?.rows, 'model')}
              seriesName={t('usage.cost')}
              format={formatUsd}
              otherLabel={t('usage.other')}
            />
          }
          table={<UsageTable rows={byModel.data?.rows ?? []} columns={['model']} />}
        />
      </SimpleGrid>
      <Paper withBorder p="md">
        <Text fw={500} mb="sm">
          {t('usage.topConsumers')}
        </Text>
        <UsageTable rows={top.data?.rows ?? []} columns={['user_id']} />
      </Paper>
      <Paper withBorder p="md">
        <Text fw={500} mb="sm">
          {t('usage.breakdown')}
        </Text>
        <UsageTable rows={breakdown.data?.rows ?? []} columns={BREAKDOWN} />
      </Paper>
    </Stack>
  );
};

export default AIUsagePage;
