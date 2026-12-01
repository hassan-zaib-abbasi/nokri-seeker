import { Alert, Button, Paper, Select, Stack, Text, Textarea } from '@mantine/core';
import { IconShieldCheck, IconSparkles } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useGenerate, type DraftKind, type JobTarget } from '../api';
import { JobTargetPicker } from './JobTargetPicker';
import { hasTarget, type TargetMode } from './target';

const TONES = ['professional', 'warm', 'confident', 'concise'] as const;

export const GeneratePanel = ({ kind, initial }: { kind: DraftKind; initial: JobTarget }) => {
  const { t } = useTranslation('cv');
  const navigate = useNavigate();
  const generate = useGenerate(kind);
  const [mode, setMode] = useState<TargetMode>(
    initial.job_id ? 'none' : initial.job_text ? 'text' : 'application',
  );
  const [target, setTarget] = useState<JobTarget>(initial);
  const [instructions, setInstructions] = useState('');
  const [tone, setTone] = useState<string | null>(null);
  const fromJob = Boolean(initial.job_id) && mode === 'none';

  return (
    <Paper withBorder p="md" maw={760}>
      <Stack>
        <Text size="sm" c="dimmed">
          {t(kind === 'cv' ? 'generate.cvHint' : 'generate.letterHint')}
        </Text>
        <Alert variant="light" color="blue" icon={<IconShieldCheck size={18} />}>
          {t('generate.guard')}
        </Alert>
        {fromJob ? (
          <Text size="sm">{t('generate.fromJob')}</Text>
        ) : (
          <JobTargetPicker value={target} mode={mode} onModeChange={setMode} onChange={setTarget} />
        )}
        {kind === 'cover_letter' && (
          <Select
            label={t('generate.tone')}
            placeholder={t('generate.toneDefault')}
            clearable
            data={TONES.map((x) => ({ value: x, label: t(`generate.tones.${x}`) }))}
            value={tone}
            onChange={setTone}
          />
        )}
        <Textarea
          label={t('generate.instructions')}
          placeholder={t('generate.instructionsPlaceholder')}
          autosize
          minRows={2}
          maxLength={1000}
          value={instructions}
          onChange={(e) => setInstructions(e.currentTarget.value)}
        />
        <ErrorAlert error={generate.error} />
        <Button
          leftSection={<IconSparkles size={16} />}
          loading={generate.isPending}
          disabled={!fromJob && !hasTarget(mode, target)}
          onClick={() =>
            generate.mutate(
              {
                ...(fromJob ? { job_id: initial.job_id } : target),
                instructions: instructions || undefined,
                tone: tone ?? undefined,
              },
              { onSuccess: (draft) => void navigate(paths.cvDraft(draft.id)) },
            )
          }
        >
          {t(kind === 'cv' ? 'generate.cvButton' : 'generate.letterButton')}
        </Button>
        {generate.isPending && (
          <Text size="xs" c="dimmed">
            {t('generate.wait')}
          </Text>
        )}
      </Stack>
    </Paper>
  );
};
