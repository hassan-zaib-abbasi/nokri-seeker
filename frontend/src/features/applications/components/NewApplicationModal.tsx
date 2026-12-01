import {
  Button,
  Group,
  Modal,
  Select,
  SimpleGrid,
  Stack,
  Textarea,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { STATUSES, useCreateApplication, type ApplicationStatus } from '../api';

export const NewApplicationModal = ({
  opened,
  onClose,
}: {
  opened: boolean;
  onClose: () => void;
}) => {
  const { t } = useTranslation('applications');
  const create = useCreateApplication();
  const form = useForm({
    initialValues: {
      title: '',
      company: '',
      location: '',
      url: '',
      status: 'applied' as ApplicationStatus,
      platform: '',
      note: '',
    },
    validate: {
      title: (v) => (v.trim() ? null : t('validation.required')),
      company: (v) => (v.trim() ? null : t('validation.required')),
    },
  });
  const close = () => {
    form.reset();
    create.reset();
    onClose();
  };
  return (
    <Modal opened={opened} onClose={close} title={t('new.title')}>
      <form
        onSubmit={form.onSubmit((v) =>
          create.mutate(
            {
              job: {
                title: v.title,
                company: v.company,
                location: v.location || null,
                url: v.url || null,
                work_mode: null,
                salary: null,
                description: null,
              },
              status: v.status,
              platform: v.platform || undefined,
              note: v.note || undefined,
            },
            { onSuccess: close },
          ),
        )}
      >
        <Stack>
          <ErrorAlert error={create.error} />
          <SimpleGrid cols={2}>
            <TextInput label={t('new.jobTitle')} withAsterisk {...form.getInputProps('title')} />
            <TextInput label={t('new.company')} withAsterisk {...form.getInputProps('company')} />
            <TextInput label={t('new.location')} {...form.getInputProps('location')} />
            <TextInput
              label={t('new.platform')}
              placeholder="LinkedIn"
              {...form.getInputProps('platform')}
            />
          </SimpleGrid>
          <TextInput label={t('new.url')} {...form.getInputProps('url')} />
          <Select
            label={t('drawer.status')}
            data={STATUSES.map((s) => ({ value: s, label: t(`statuses.${s}`) }))}
            allowDeselect={false}
            {...form.getInputProps('status')}
          />
          <Textarea label={t('new.note')} autosize minRows={2} {...form.getInputProps('note')} />
          <Group justify="flex-end">
            <Button type="submit" loading={create.isPending}>
              {t('new.submit')}
            </Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  );
};
