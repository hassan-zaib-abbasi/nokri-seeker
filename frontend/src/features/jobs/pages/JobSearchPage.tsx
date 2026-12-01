import {
  Alert,
  Anchor,
  Badge,
  Button,
  Collapse,
  Group,
  MultiSelect,
  NumberInput,
  Paper,
  SegmentedControl,
  Slider,
  Stack,
  Tabs,
  Text,
  TextInput,
} from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconClipboardText, IconInfoCircle, IconSearch } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { PageHeader } from '@/shared/ui/PageHeader';
import { WORK_MODES, useSaved, useSearch, type SearchInput } from '../api';
import { ImportJobModal } from '../components/ImportJobModal';
import { JobCard } from '../components/JobCard';

const DEFAULT_DAYS = 14;

const SavedJobs = () => {
  const { t } = useTranslation('jobs');
  const saved = useSaved();
  if (saved.isLoading) return <FullPageLoader />;
  if (!saved.data?.length) return <Text c="dimmed">{t('saved.empty')}</Text>;
  return (
    <Stack>
      {saved.data.map((item) => (
        <JobCard key={item.job.id} item={item} />
      ))}
    </Stack>
  );
};

const JobSearchPage = () => {
  const { t } = useTranslation('jobs');
  const search = useSearch();
  const [importOpened, importModal] = useDisclosure();
  const [reportsOpened, reports] = useDisclosure();
  const [input, setInput] = useState<SearchInput>({
    keywords: '',
    location: null,
    work_modes: [],
    days: DEFAULT_DAYS,
    min_score: 0,
    sort: 'score',
    fetch: true,
  });
  const update = (patch: Partial<SearchInput>) => setInput((current) => ({ ...current, ...patch }));
  const run = () => search.mutate(input);
  const failed = search.data?.reports.filter((r) => r.error) ?? [];
  const visible = (search.data?.items ?? []).filter((i) => !i.state.hidden);

  return (
    <Stack>
      <PageHeader
        title={t('title')}
        description={t('subtitle')}
        actions={
          <Button
            variant="light"
            leftSection={<IconClipboardText size={16} />}
            onClick={importModal.open}
          >
            {t('import.button')}
          </Button>
        }
      />
      <Tabs defaultValue="search">
        <Tabs.List mb="md">
          <Tabs.Tab value="search">{t('tabs.search')}</Tabs.Tab>
          <Tabs.Tab value="saved">{t('tabs.saved')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="search">
          <Stack>
            <Paper withBorder p="md">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  run();
                }}
              >
                <Stack gap="sm">
                  <Group grow align="flex-end">
                    <TextInput
                      label={t('filters.keywords')}
                      placeholder={t('filters.keywordsPlaceholder')}
                      value={input.keywords}
                      onChange={(e) => update({ keywords: e.currentTarget.value })}
                    />
                    <TextInput
                      label={t('filters.location')}
                      placeholder={t('filters.locationPlaceholder')}
                      value={input.location ?? ''}
                      onChange={(e) => update({ location: e.currentTarget.value || null })}
                    />
                    <MultiSelect
                      label={t('filters.workMode')}
                      data={WORK_MODES.map((m) => ({ value: m, label: t(`workModes.${m}`) }))}
                      value={input.work_modes}
                      onChange={(v) => update({ work_modes: v })}
                    />
                  </Group>
                  <Group align="flex-end" gap="lg" wrap="wrap">
                    <NumberInput
                      label={t('filters.days')}
                      min={1}
                      max={60}
                      w={150}
                      value={input.days}
                      onChange={(v) => update({ days: Number(v) || DEFAULT_DAYS })}
                    />
                    <Stack gap={4} w={240}>
                      <Text size="sm" fw={500}>
                        {t('filters.minScore', { score: input.min_score })}
                      </Text>
                      <Slider
                        min={0}
                        max={100}
                        step={5}
                        value={input.min_score}
                        onChange={(v) => update({ min_score: v })}
                      />
                    </Stack>
                    <SegmentedControl
                      value={input.sort}
                      onChange={(v) => update({ sort: v })}
                      data={[
                        { value: 'score', label: t('filters.sortScore') },
                        { value: 'date', label: t('filters.sortDate') },
                      ]}
                    />
                    <Button
                      type="submit"
                      leftSection={<IconSearch size={16} />}
                      loading={search.isPending}
                      ml="auto"
                    >
                      {t('filters.search')}
                    </Button>
                  </Group>
                </Stack>
              </form>
            </Paper>
            <ErrorAlert error={search.error} />
            {search.data && !search.data.profile_ready && (
              <Alert icon={<IconInfoCircle size={18} />} variant="light" color="amber">
                {t('results.noProfile')}{' '}
                <Anchor component={Link} to={paths.profile}>
                  {t('results.buildProfile')}
                </Anchor>
              </Alert>
            )}
            {search.data && (
              <Group justify="space-between">
                <Text size="sm" c="dimmed">
                  {t('results.count', { count: visible.length })}
                  {search.data.semantic_pending > 0 && ` · ${t('results.semanticPending')}`}
                </Text>
                <Group gap="xs">
                  {failed.length > 0 && (
                    <Badge color="red" variant="light">
                      {t('results.sourceErrors', { count: failed.length })}
                    </Badge>
                  )}
                  <Anchor size="sm" onClick={reports.toggle}>
                    {t('results.sources')}
                  </Anchor>
                </Group>
              </Group>
            )}
            <Collapse expanded={reportsOpened}>
              <Paper withBorder p="sm">
                {search.data?.reports.map((r) => (
                  <Text key={r.source} size="sm" c={r.error ? 'red' : undefined}>
                    {t(`sources.${r.source}`, r.source)}:{' '}
                    {r.error ?? t('results.fetched', { count: r.fetched })}
                    {r.cached && ` (${t('results.cached')})`}
                  </Text>
                ))}
                {search.data?.reports.length === 0 && (
                  <Text size="sm">{t('results.noSources')}</Text>
                )}
              </Paper>
            </Collapse>
            {search.isPending && <FullPageLoader />}
            <Stack>
              {visible.map((item) => (
                <JobCard key={item.job.id} item={item} />
              ))}
            </Stack>
            {search.data && visible.length === 0 && <Text c="dimmed">{t('results.empty')}</Text>}
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="saved">
          <SavedJobs />
        </Tabs.Panel>
      </Tabs>
      <ImportJobModal opened={importOpened} onClose={importModal.close} />
    </Stack>
  );
};

export default JobSearchPage;
