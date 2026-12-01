import {
  ActionIcon,
  Group,
  Paper,
  SimpleGrid,
  Stack,
  TagsInput,
  Textarea,
  TextInput,
} from '@mantine/core';
import { IconTrash } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { cssVar } from '@/shared/theme/tokens';
import type { ProfileForm } from '../form';
import { Section } from './Section';

const RemoveButton = ({ onClick, label }: { onClick: () => void; label: string }) => (
  <ActionIcon variant="subtle" color="red" aria-label={label} onClick={onClick} mt={24}>
    <IconTrash size={16} />
  </ActionIcon>
);

export const EducationSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section
      title={t('sections.education')}
      addLabel={t('actions.addEducation')}
      onAdd={() =>
        form.insertListItem('education', {
          id: '',
          degree: '',
          field: null,
          institution: '',
          start: null,
          end: null,
          grade: null,
        })
      }
    >
      {form.values.education.map((edu, index) => (
        <Group key={form.key(`education.${index}`)} align="flex-start" wrap="nowrap">
          <SimpleGrid cols={{ base: 1, sm: 5 }} style={{ flex: 1 }}>
            <TextInput
              label={t('fields.degree')}
              withAsterisk
              {...form.getInputProps(`education.${index}.degree`)}
            />
            <TextInput
              label={t('fields.field')}
              {...form.getInputProps(`education.${index}.field`)}
              value={edu.field ?? ''}
            />
            <TextInput
              label={t('fields.institution')}
              withAsterisk
              {...form.getInputProps(`education.${index}.institution`)}
            />
            <TextInput
              label={t('fields.start')}
              {...form.getInputProps(`education.${index}.start`)}
              value={edu.start ?? ''}
            />
            <TextInput
              label={t('fields.end')}
              {...form.getInputProps(`education.${index}.end`)}
              value={edu.end ?? ''}
            />
          </SimpleGrid>
          <RemoveButton
            label={t('actions.remove')}
            onClick={() => form.removeListItem('education', index)}
          />
        </Group>
      ))}
    </Section>
  );
};

export const ProjectsSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section
      title={t('sections.projects')}
      addLabel={t('actions.addProject')}
      onAdd={() =>
        form.insertListItem('projects', {
          id: '',
          name: '',
          description: null,
          role: null,
          technologies: [],
          url: null,
          highlights: [],
        })
      }
    >
      {form.values.projects.map((project, index) => (
        <Paper key={form.key(`projects.${index}`)} withBorder p="md" bg={cssVar('surfaceMuted')}>
          <Group align="flex-start" wrap="nowrap">
            <Stack gap="xs" style={{ flex: 1 }}>
              <SimpleGrid cols={{ base: 1, sm: 3 }}>
                <TextInput
                  label={t('fields.projectName')}
                  {...form.getInputProps(`projects.${index}.name`)}
                />
                <TextInput
                  label={t('fields.projectRole')}
                  {...form.getInputProps(`projects.${index}.role`)}
                  value={project.role ?? ''}
                />
                <TextInput
                  label={t('fields.url')}
                  {...form.getInputProps(`projects.${index}.url`)}
                  value={project.url ?? ''}
                />
              </SimpleGrid>
              <Textarea
                label={t('fields.description')}
                autosize
                minRows={2}
                {...form.getInputProps(`projects.${index}.description`)}
                value={project.description ?? ''}
              />
              <TagsInput
                label={t('fields.technologies')}
                {...form.getInputProps(`projects.${index}.technologies`)}
              />
            </Stack>
            <RemoveButton
              label={t('actions.remove')}
              onClick={() => form.removeListItem('projects', index)}
            />
          </Group>
        </Paper>
      ))}
    </Section>
  );
};

export const ExtrasSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section
      title={t('sections.extras')}
      addLabel={t('actions.addCertification')}
      onAdd={() =>
        form.insertListItem('certifications', { id: '', name: '', issuer: null, year: null })
      }
    >
      {form.values.certifications.map((cert, index) => (
        <Group key={form.key(`certifications.${index}`)} align="flex-start" wrap="nowrap">
          <SimpleGrid cols={{ base: 1, sm: 3 }} style={{ flex: 1 }}>
            <TextInput
              label={t('fields.certification')}
              {...form.getInputProps(`certifications.${index}.name`)}
            />
            <TextInput
              label={t('fields.issuer')}
              {...form.getInputProps(`certifications.${index}.issuer`)}
              value={cert.issuer ?? ''}
            />
            <TextInput
              label={t('fields.year')}
              {...form.getInputProps(`certifications.${index}.year`)}
              value={cert.year ?? ''}
            />
          </SimpleGrid>
          <RemoveButton
            label={t('actions.remove')}
            onClick={() => form.removeListItem('certifications', index)}
          />
        </Group>
      ))}
      <TagsInput
        label={t('fields.achievementsGeneral')}
        splitChars={[]}
        {...form.getInputProps('achievements')}
      />
      <TagsInput
        label={t('fields.languages')}
        description={t('hints.languages')}
        value={form.values.languages.map((l) => (l.level ? `${l.name} (${l.level})` : l.name))}
        onChange={(values) =>
          form.setFieldValue(
            'languages',
            values.map((value) => {
              const match = /^(.*?)\s*\((.*)\)\s*$/.exec(value);
              return match
                ? { name: match[1] ?? value, level: match[2] ?? null }
                : { name: value, level: null };
            }),
          )
        }
      />
    </Section>
  );
};
