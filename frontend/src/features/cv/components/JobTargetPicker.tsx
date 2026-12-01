import { SegmentedControl, Select, Stack, Textarea } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { useApplicationList } from '@/features/applications';
import type { JobTarget } from '../api';

import type { TargetMode } from './target';

interface JobTargetPickerProps {
  value: JobTarget;
  mode: TargetMode;
  onModeChange: (mode: TargetMode) => void;
  onChange: (value: JobTarget) => void;
  optional?: boolean;
  noneLabel?: string;
}

export const JobTargetPicker = ({
  value,
  mode,
  onModeChange,
  onChange,
  optional = false,
  noneLabel,
}: JobTargetPickerProps) => {
  const { t } = useTranslation('cv');
  const applications = useApplicationList('', [], 1);
  const options = (applications.data?.items ?? []).map((a) => ({
    value: a.id,
    label: `${a.job.title} · ${a.job.company}`,
  }));
  const modes = [
    ...(optional ? [{ value: 'none', label: noneLabel ?? t('target.none') }] : []),
    { value: 'application', label: t('target.application') },
    { value: 'text', label: t('target.text') },
  ];

  return (
    <Stack gap="xs">
      <SegmentedControl value={mode} onChange={(m) => onModeChange(m as TargetMode)} data={modes} />
      {mode === 'application' && (
        <Select
          label={t('target.applicationLabel')}
          placeholder={options.length ? t('target.pick') : t('target.noApplications')}
          data={options}
          searchable
          value={value.application_id ?? null}
          onChange={(id) => onChange(id ? { application_id: id } : {})}
        />
      )}
      {mode === 'text' && (
        <Textarea
          label={t('target.textLabel')}
          placeholder={t('target.textPlaceholder')}
          autosize
          minRows={5}
          maxRows={14}
          value={value.job_text ?? ''}
          onChange={(e) => onChange({ job_text: e.currentTarget.value })}
        />
      )}
    </Stack>
  );
};
