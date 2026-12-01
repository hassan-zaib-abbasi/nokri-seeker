import {
  Button,
  Checkbox,
  Group,
  MultiSelect,
  NumberInput,
  SimpleGrid,
  Stack,
  TagsInput,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import {
  COMPANY_SIZES,
  SENIORITIES,
  WORK_MODES,
  useSavePreferences,
  type Preferences,
} from '../api';
import { Section } from './Section';

export const PreferencesForm = ({ initial }: { initial: Preferences }) => {
  const { t } = useTranslation('profile');
  const save = useSavePreferences();
  const form = useForm<Preferences>({ initialValues: initial });
  const numberProps = (field: keyof Preferences) => ({
    ...form.getInputProps(field),
    value: (form.values[field] as number | null) ?? '',
    onChange: (value: string | number) =>
      form.setFieldValue(field, value === '' ? null : Number(value)),
  });

  return (
    <form
      onSubmit={form.onSubmit((values) => {
        save.mutate(
          { ...values, preferred_timezone: values.preferred_timezone?.trim() || null },
          { onSuccess: () => notifySuccess(t('preferences.saved')) },
        );
      })}
    >
      <Stack>
        <ErrorAlert error={save.error} />
        <Section title={t('preferences.roles')}>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <TagsInput
              label={t('preferences.targetRoles')}
              {...form.getInputProps('target_roles')}
            />
            <MultiSelect
              label={t('preferences.seniority')}
              data={SENIORITIES.map((s) => ({ value: s, label: t(`seniority.${s}`) }))}
              {...form.getInputProps('seniority')}
            />
            <TagsInput label={t('preferences.industries')} {...form.getInputProps('industries')} />
            <MultiSelect
              label={t('preferences.companySizes')}
              data={COMPANY_SIZES.map((s) => ({ value: s, label: t(`companySizes.${s}`) }))}
              {...form.getInputProps('company_sizes')}
            />
          </SimpleGrid>
        </Section>
        <Section title={t('preferences.where')}>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <MultiSelect
              label={t('preferences.workModes')}
              data={WORK_MODES.map((m) => ({ value: m, label: t(`workModes.${m}`) }))}
              {...form.getInputProps('work_modes')}
            />
            <TagsInput label={t('preferences.locations')} {...form.getInputProps('locations')} />
            <TextInput
              label={t('preferences.timezone')}
              placeholder="Asia/Karachi"
              {...form.getInputProps('preferred_timezone')}
              value={form.values.preferred_timezone ?? ''}
            />
            <NumberInput
              label={t('preferences.overlap')}
              min={0}
              max={24}
              {...numberProps('timezone_overlap_hours')}
            />
          </SimpleGrid>
          <Checkbox
            label={t('preferences.relocation')}
            {...form.getInputProps('open_to_relocation', { type: 'checkbox' })}
          />
        </Section>
        <Section title={t('preferences.compensation')}>
          <SimpleGrid cols={{ base: 1, sm: 4 }}>
            <NumberInput
              label={t('preferences.minPkr')}
              thousandSeparator=","
              min={0}
              {...numberProps('salary_min_pkr')}
            />
            <NumberInput
              label={t('preferences.maxPkr')}
              thousandSeparator=","
              min={0}
              {...numberProps('salary_max_pkr')}
            />
            <NumberInput
              label={t('preferences.minUsd')}
              thousandSeparator=","
              prefix="$"
              min={0}
              {...numberProps('salary_min_usd')}
            />
            <NumberInput
              label={t('preferences.maxUsd')}
              thousandSeparator=","
              prefix="$"
              min={0}
              {...numberProps('salary_max_usd')}
            />
          </SimpleGrid>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <NumberInput
              label={t('preferences.notice')}
              min={0}
              max={52}
              {...numberProps('notice_period_weeks')}
            />
            <TagsInput
              label={t('preferences.dealBreakers')}
              description={t('preferences.dealBreakersHint')}
              {...form.getInputProps('deal_breakers')}
            />
          </SimpleGrid>
        </Section>
        <Group justify="flex-end">
          <Button type="submit" loading={save.isPending}>
            {t('actions.savePreferences')}
          </Button>
        </Group>
      </Stack>
    </form>
  );
};
