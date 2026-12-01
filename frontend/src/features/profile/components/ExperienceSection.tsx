import {
  ActionIcon,
  Checkbox,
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

export const ExperienceSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section
      title={t('sections.experience')}
      hint={t('hints.experience')}
      addLabel={t('actions.addExperience')}
      onAdd={() =>
        form.insertListItem(
          'experience',
          {
            id: '',
            title: '',
            company: '',
            location: null,
            employment_type: null,
            start: null,
            end: null,
            current: false,
            summary: null,
            achievements: [],
            technologies: [],
          },
          0,
        )
      }
    >
      {form.values.experience.map((role, index) => (
        <Paper key={form.key(`experience.${index}`)} withBorder p="md" bg={cssVar('surfaceMuted')}>
          <Stack gap="xs">
            <Group justify="flex-end" mb={-28}>
              <ActionIcon
                variant="subtle"
                color="red"
                aria-label={t('actions.remove')}
                onClick={() => form.removeListItem('experience', index)}
              >
                <IconTrash size={16} />
              </ActionIcon>
            </Group>
            <SimpleGrid cols={{ base: 1, sm: 2 }}>
              <TextInput
                label={t('fields.title')}
                withAsterisk
                {...form.getInputProps(`experience.${index}.title`)}
              />
              <TextInput
                label={t('fields.company')}
                withAsterisk
                {...form.getInputProps(`experience.${index}.company`)}
              />
            </SimpleGrid>
            <SimpleGrid cols={{ base: 2, sm: 4 }}>
              <TextInput
                label={t('fields.start')}
                placeholder="2022-03"
                {...form.getInputProps(`experience.${index}.start`)}
                value={role.start ?? ''}
              />
              <TextInput
                label={t('fields.end')}
                placeholder="2024-01"
                disabled={role.current}
                {...form.getInputProps(`experience.${index}.end`)}
                value={role.end ?? ''}
              />
              <TextInput
                label={t('fields.location')}
                {...form.getInputProps(`experience.${index}.location`)}
                value={role.location ?? ''}
              />
              <Checkbox
                mt="xl"
                label={t('fields.current')}
                {...form.getInputProps(`experience.${index}.current`, { type: 'checkbox' })}
              />
            </SimpleGrid>
            <Textarea
              label={t('fields.roleSummary')}
              autosize
              minRows={2}
              {...form.getInputProps(`experience.${index}.summary`)}
              value={role.summary ?? ''}
            />
            <TagsInput
              label={t('fields.achievements')}
              description={t('hints.achievements')}
              splitChars={[]}
              {...form.getInputProps(`experience.${index}.achievements`)}
            />
            <TagsInput
              label={t('fields.technologies')}
              {...form.getInputProps(`experience.${index}.technologies`)}
            />
          </Stack>
        </Paper>
      ))}
    </Section>
  );
};
