import { Button, FileInput, Group, Modal, Select, Stack, Text, TextInput } from '@mantine/core';
import { useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { TEMPLATE_KINDS, useUploadDocxTemplate, type TemplateKind } from './api';

export const UploadDocxTemplateModal = ({
  opened,
  onClose,
}: {
  opened: boolean;
  onClose: () => void;
}) => {
  const { t } = useTranslation('admin');
  const upload = useUploadDocxTemplate();
  const form = useForm({
    initialValues: {
      key: '',
      name: '',
      kind: 'cv' as TemplateKind,
      description: '',
      file: null as File | null,
    },
    validate: {
      key: (v) => (/^[a-z0-9_]{3,60}$/.test(v) ? null : t('validation.required')),
      name: (v) => (v.trim() ? null : t('validation.required')),
      file: (v) => (v ? null : t('validation.required')),
    },
  });

  const close = () => {
    form.reset();
    upload.reset();
    onClose();
  };

  const submit = form.onSubmit(({ file, ...rest }) => {
    if (!file) return;
    upload.mutate(
      { ...rest, file },
      {
        onSuccess: () => {
          notifySuccess(t('templates.created'));
          close();
        },
      },
    );
  });

  return (
    <Modal opened={opened} onClose={close} title={t('templates.uploadDocx')}>
      <form onSubmit={submit}>
        <Stack>
          <ErrorAlert error={upload.error} />
          <TextInput label={t('templates.key')} {...form.getInputProps('key')} />
          <TextInput label={t('templates.name')} {...form.getInputProps('name')} />
          <Select
            label={t('templates.kind')}
            data={TEMPLATE_KINDS.map((k) => ({ value: k, label: t(`templates.kinds.${k}`) }))}
            {...form.getInputProps('kind')}
          />
          <TextInput label={t('templates.description')} {...form.getInputProps('description')} />
          <FileInput
            label={t('templates.docxFile')}
            accept=".docx"
            {...form.getInputProps('file')}
          />
          <Text size="xs" c="dimmed">
            {t('templates.docxHint')}
          </Text>
          <Group justify="flex-end">
            <Button variant="default" onClick={close}>
              {t('actions.cancel')}
            </Button>
            <Button type="submit" loading={upload.isPending}>
              {t('templates.uploadDocx')}
            </Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  );
};
