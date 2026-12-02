import {
  Button,
  Divider,
  Group,
  Modal,
  NumberInput,
  SegmentedControl,
  Select,
  Stack,
  Switch,
  TagsInput,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { isNotEmpty, useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { useDocuments } from '@/features/documents/api';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { defaultAnswers, useSaveRule, type Relocation, type Rule, type RuleInput } from '../api';

interface Props {
  opened: boolean;
  onClose: () => void;
  rule?: Rule;
}

const NONE = '__none__';

const emptyRule = (): RuleInput => ({
  name: '',
  enabled: true,
  priority: 100,
  keywords: [],
  skip_keywords: ['intern', 'internship'],
  location: 'Islamabad',
  radius_km: 25,
  cv_document_id: null,
  salary_floor: null,
  max_per_day: 5,
  apply_mode: 'approve_first',
  answers: defaultAnswers(),
});

const toForm = (rule?: Rule): RuleInput =>
  rule ? { ...rule, answers: { ...defaultAnswers(), ...rule.answers } } : emptyRule();

export const RuleModal = ({ opened, onClose, rule }: Props) => {
  const { t } = useTranslation('automation');
  const errorMessage = useErrorMessage();
  const save = useSaveRule();
  const cvs = useDocuments({ kind: 'cv', page_size: 50 });
  const form = useForm<RuleInput>({
    initialValues: toForm(rule),
    validate: {
      name: isNotEmpty(t('rules.fields.name')),
      location: isNotEmpty(t('rules.fields.location')),
      keywords: (value) => (value.length ? null : t('rules.fields.keywordsHint')),
    },
  });

  const submit = (values: RuleInput) =>
    save.mutate(
      { id: rule?.id, input: values },
      {
        onSuccess: () => {
          notifySuccess(t('rules.saved'));
          onClose();
        },
        onError: (error) => notifyError(errorMessage(error)),
      },
    );

  const cvOptions = [
    { value: NONE, label: t('rules.fields.cvNone') },
    ...(cvs.data?.items.map((doc) => ({ value: doc.id, label: `${doc.name} (v${doc.version})` })) ??
      []),
  ];

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title={rule ? t('rules.edit') : t('rules.new')}
      size="lg"
    >
      <form onSubmit={form.onSubmit(submit)}>
        <Stack>
          <Group grow align="flex-start">
            <TextInput label={t('rules.fields.name')} {...form.getInputProps('name')} />
            <NumberInput
              label={t('rules.fields.priority')}
              min={0}
              max={1000}
              {...form.getInputProps('priority')}
            />
          </Group>
          <TagsInput
            label={t('rules.fields.keywords')}
            description={t('rules.fields.keywordsHint')}
            {...form.getInputProps('keywords')}
          />
          <TagsInput
            label={t('rules.fields.skipKeywords')}
            description={t('rules.fields.skipHint')}
            {...form.getInputProps('skip_keywords')}
          />
          <Group grow>
            <TextInput label={t('rules.fields.location')} {...form.getInputProps('location')} />
            <NumberInput
              label={t('rules.fields.radius')}
              min={0}
              max={200}
              {...form.getInputProps('radius_km')}
            />
          </Group>
          <Select
            label={t('rules.fields.cv')}
            data={cvOptions}
            value={form.values.cv_document_id ?? NONE}
            onChange={(value) =>
              form.setFieldValue('cv_document_id', value === NONE ? null : value)
            }
          />
          <Group grow>
            <NumberInput
              label={t('rules.fields.salaryFloor')}
              min={0}
              thousandSeparator=","
              value={form.values.salary_floor ?? ''}
              onChange={(value) =>
                form.setFieldValue('salary_floor', typeof value === 'number' ? value : null)
              }
            />
            <NumberInput
              label={t('rules.fields.maxPerDay')}
              min={1}
              max={50}
              {...form.getInputProps('max_per_day')}
            />
          </Group>
          <div>
            <Text size="sm" fw={500} mb={4}>
              {t('rules.fields.mode')}
            </Text>
            <SegmentedControl
              fullWidth
              value={form.values.apply_mode}
              onChange={(value) => form.setFieldValue('apply_mode', value)}
              data={[
                { value: 'approve_first', label: t('rules.fields.approveFirst') },
                { value: 'auto_submit', label: t('rules.fields.autoSubmit') },
              ]}
            />
          </div>
          <Divider label={t('rules.fields.answers')} labelPosition="left" />
          <Text size="xs" c="dimmed">
            {t('rules.fields.answersHint')}
          </Text>
          <Group grow>
            <NumberInput
              label={t('rules.fields.years')}
              min={0}
              max={60}
              value={form.values.answers.years_experience ?? ''}
              onChange={(value) =>
                form.setFieldValue(
                  'answers.years_experience',
                  typeof value === 'number' ? value : null,
                )
              }
            />
            <TextInput label={t('rules.fields.phone')} {...form.getInputProps('answers.phone')} />
          </Group>
          <Group grow>
            <TextInput
              label={t('rules.fields.currentSalary')}
              {...form.getInputProps('answers.current_salary')}
            />
            <TextInput
              label={t('rules.fields.expectedSalary')}
              {...form.getInputProps('answers.expected_salary')}
            />
          </Group>
          <TextInput
            label={t('rules.fields.notice')}
            {...form.getInputProps('answers.notice_period')}
          />
          <Group grow>
            <Switch
              label={t('rules.fields.nightShift')}
              {...form.getInputProps('answers.night_shift_ok', { type: 'checkbox' })}
            />
            <Switch
              label={t('rules.fields.onsite')}
              {...form.getInputProps('answers.onsite_ok', { type: 'checkbox' })}
            />
          </Group>
          <Select
            label={t('rules.fields.relocation')}
            data={(['based_here', 'open', 'not_open'] as Relocation[]).map((value) => ({
              value,
              label: t(`rules.fields.relocationOptions.${value}`),
            }))}
            value={form.values.answers.relocation}
            onChange={(value) => form.setFieldValue('answers.relocation', value ?? 'based_here')}
          />
          <Textarea
            label={t('rules.fields.coverLetter')}
            autosize
            minRows={3}
            {...form.getInputProps('answers.cover_letter')}
          />
          <Switch
            label={t('rules.fields.enabled')}
            {...form.getInputProps('enabled', { type: 'checkbox' })}
          />
          <Group justify="flex-end">
            <Button type="submit" loading={save.isPending}>
              {t('rules.save')}
            </Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  );
};
