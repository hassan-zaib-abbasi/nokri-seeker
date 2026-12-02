import { Button, Grid, List, Paper, Select, Stack, Text, Title } from '@mantine/core';
import { IconSparkles } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { useDocuments } from '@/features/documents';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useAts, useAtsSuggestions, useDrafts, type ATSRequest, type JobTarget } from '../api';
import { AtsReportView } from './AtsReportView';
import { JobTargetPicker } from './JobTargetPicker';
import { hasTarget, type TargetMode } from './target';

interface AtsPanelProps {
  initial: JobTarget;
  /** Preselect an uploaded CV from Documents. */
  documentId?: string | null;
}

export const AtsPanel = ({ initial, documentId }: AtsPanelProps) => {
  const { t } = useTranslation('cv');
  const [source, setSource] = useState(documentId ? `doc:${documentId}` : 'profile');
  const [mode, setMode] = useState<TargetMode>(initial.application_id ? 'application' : 'none');
  const [target, setTarget] = useState<JobTarget>(initial);
  const documents = useDocuments({ kind: 'cv', page_size: 100 });
  const drafts = useDrafts('cv');
  const ats = useAts();
  const suggestions = useAtsSuggestions();
  const ai = useFeature('ai');

  const uploaded = documents.data?.items ?? [];
  const sources = [
    { group: t('ats.groupProfile'), items: [{ value: 'profile', label: t('ats.fromProfile') }] },
    {
      group: t('ats.groupUploaded'),
      items: uploaded.map((d) => ({
        value: `doc:${d.id}`,
        label: `${d.name} (.${d.extension})`,
      })),
    },
    {
      group: t('ats.groupDrafts'),
      items: (drafts.data ?? []).map((d) => ({
        value: `draft:${d.id}`,
        label: t('ats.draftLabel', { title: d.job?.title ?? '' }),
      })),
    },
  ].filter((g) => g.items.length > 0);

  const request = (): ATSRequest => {
    const fallback: ATSRequest = initial.job_id ? { job_id: initial.job_id } : {};
    const body: ATSRequest = mode === 'none' ? fallback : { ...target };
    if (source.startsWith('doc:')) body.document_id = source.slice(4);
    if (source.startsWith('draft:')) body.draft_id = source.slice(6);
    return body;
  };

  return (
    <Grid>
      <Grid.Col span={{ base: 12, md: 4 }}>
        <Stack>
          <Text size="sm" c="dimmed">
            {t('ats.hint')}
          </Text>
          <Select
            label={t('ats.cv')}
            data={sources}
            value={source}
            onChange={(v) => v && setSource(v)}
            allowDeselect={false}
            searchable
            description={uploaded.length === 0 ? t('ats.noUploads') : undefined}
          />
          <JobTargetPicker
            optional
            noneLabel={initial.job_id ? t('target.selectedJob') : undefined}
            value={target}
            mode={mode}
            onModeChange={setMode}
            onChange={setTarget}
          />
          <Button
            disabled={!hasTarget(mode, target)}
            loading={ats.isPending}
            onClick={() => {
              suggestions.reset();
              ats.mutate(request());
            }}
          >
            {t('ats.run')}
          </Button>
          {ats.data && ai && (
            <Button
              variant="light"
              leftSection={<IconSparkles size={16} />}
              loading={suggestions.isPending}
              onClick={() => suggestions.mutate(request())}
            >
              {t('ats.suggest')}
            </Button>
          )}
        </Stack>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 8 }}>
        <Stack>
          <ErrorAlert error={ats.error ?? suggestions.error} />
          {ats.data ? (
            <AtsReportView report={ats.data} />
          ) : (
            <Paper withBorder p="xl">
              <Text c="dimmed" ta="center" size="sm">
                {t('ats.empty')}
              </Text>
            </Paper>
          )}
          {suggestions.data && (
            <Paper withBorder p="md">
              <Title order={5} mb="sm">
                {t('ats.suggestions')}
              </Title>
              <List spacing="xs" size="sm">
                {suggestions.data.suggestions.map((s, i) => (
                  <List.Item key={i}>
                    <Text size="sm" fw={500}>
                      {s.section}: {s.suggestion}
                    </Text>
                    <Text size="xs" c="dimmed">
                      {s.reason}
                    </Text>
                  </List.Item>
                ))}
              </List>
              {suggestions.data.honest_gaps.length > 0 && (
                <Text size="sm" mt="sm">
                  <b>{t('ats.gaps')}:</b> {suggestions.data.honest_gaps.join(', ')}
                </Text>
              )}
            </Paper>
          )}
        </Stack>
      </Grid.Col>
    </Grid>
  );
};
