import { NumberInput, Select, SimpleGrid, TagsInput, Textarea, TextInput } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { SENIORITIES } from '../api';
import type { ProfileForm } from '../form';
import { Section } from './Section';

export const BasicsSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section title={t('sections.basics')}>
      <SimpleGrid cols={{ base: 1, sm: 2 }}>
        <TextInput label={t('fields.fullName')} withAsterisk {...form.getInputProps('full_name')} />
        <TextInput
          label={t('fields.headline')}
          {...form.getInputProps('headline')}
          value={form.values.headline ?? ''}
        />
        <TextInput
          label={t('fields.email')}
          {...form.getInputProps('email')}
          value={form.values.email ?? ''}
        />
        <TextInput
          label={t('fields.phone')}
          {...form.getInputProps('phone')}
          value={form.values.phone ?? ''}
        />
        <TextInput
          label={t('fields.location')}
          {...form.getInputProps('location')}
          value={form.values.location ?? ''}
        />
        <Select
          label={t('fields.seniority')}
          data={SENIORITIES.map((s) => ({ value: s, label: t(`seniority.${s}`) }))}
          clearable
          {...form.getInputProps('seniority')}
        />
        <NumberInput
          label={t('fields.totalYears')}
          min={0}
          max={60}
          decimalScale={1}
          {...form.getInputProps('total_experience_years')}
        />
        <NumberInput
          label={t('fields.relevantYears')}
          min={0}
          max={60}
          decimalScale={1}
          {...form.getInputProps('relevant_experience_years')}
        />
      </SimpleGrid>
      <Textarea
        label={t('fields.summary')}
        autosize
        minRows={3}
        {...form.getInputProps('summary')}
        value={form.values.summary ?? ''}
      />
      <SimpleGrid cols={{ base: 1, sm: 3 }}>
        <TagsInput
          label={t('fields.roles')}
          description={t('hints.roles')}
          {...form.getInputProps('roles')}
        />
        <TagsInput label={t('fields.domains')} {...form.getInputProps('domains')} />
        <TagsInput label={t('fields.techStack')} {...form.getInputProps('tech_stack')} />
      </SimpleGrid>
    </Section>
  );
};
