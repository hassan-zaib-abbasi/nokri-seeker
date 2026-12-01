import { ActionIcon, NumberInput, Select, Table, Text, TextInput } from '@mantine/core';
import { IconTrash } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { PROFICIENCIES, SKILL_CATEGORIES } from '../api';
import type { ProfileForm } from '../form';
import { Section } from './Section';

export const SkillsSection = ({ form }: { form: ProfileForm }) => {
  const { t } = useTranslation('profile');
  return (
    <Section
      title={t('sections.skills')}
      hint={t('hints.skills')}
      addLabel={t('actions.addSkill')}
      onAdd={() =>
        form.insertListItem('skills', {
          name: '',
          category: 'other',
          proficiency: null,
          years: null,
          evidence: null,
        })
      }
    >
      <Table.ScrollContainer minWidth={720}>
        <Table verticalSpacing={4}>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t('fields.skill')}</Table.Th>
              <Table.Th>{t('fields.category')}</Table.Th>
              <Table.Th>{t('fields.proficiency')}</Table.Th>
              <Table.Th>{t('fields.years')}</Table.Th>
              <Table.Th>{t('fields.evidence')}</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {form.values.skills.map((skill, index) => (
              <Table.Tr key={form.key(`skills.${index}`)}>
                <Table.Td>
                  <TextInput size="xs" {...form.getInputProps(`skills.${index}.name`)} />
                </Table.Td>
                <Table.Td>
                  <Select
                    size="xs"
                    data={SKILL_CATEGORIES.map((c) => ({ value: c, label: t(`categories.${c}`) }))}
                    allowDeselect={false}
                    {...form.getInputProps(`skills.${index}.category`)}
                  />
                </Table.Td>
                <Table.Td>
                  <Select
                    size="xs"
                    data={PROFICIENCIES.map((p) => ({ value: p, label: t(`proficiency.${p}`) }))}
                    clearable
                    {...form.getInputProps(`skills.${index}.proficiency`)}
                  />
                </Table.Td>
                <Table.Td w={90}>
                  <NumberInput
                    size="xs"
                    min={0}
                    max={50}
                    decimalScale={1}
                    {...form.getInputProps(`skills.${index}.years`)}
                  />
                </Table.Td>
                <Table.Td>
                  <TextInput
                    size="xs"
                    {...form.getInputProps(`skills.${index}.evidence`)}
                    value={skill.evidence ?? ''}
                  />
                </Table.Td>
                <Table.Td w={40}>
                  <ActionIcon
                    variant="subtle"
                    color="red"
                    aria-label={t('actions.remove')}
                    onClick={() => form.removeListItem('skills', index)}
                  >
                    <IconTrash size={14} />
                  </ActionIcon>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
      {form.values.skills.length === 0 && (
        <Text size="sm" c="dimmed">
          {t('empty.skills')}
        </Text>
      )}
    </Section>
  );
};
