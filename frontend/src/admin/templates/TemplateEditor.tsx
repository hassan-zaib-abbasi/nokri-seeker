import {
  Button,
  Checkbox,
  Drawer,
  Group,
  JsonInput,
  Select,
  Stack,
  Textarea,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import {
  TEMPLATE_KINDS,
  useCreateTemplate,
  useTemplate,
  useUpdateTemplate,
  type TemplateKind,
} from './api';

interface TemplateEditorProps {
  templateId: string | null;
  opened: boolean;
  onClose: () => void;
}

const EMPTY = {
  key: '',
  name: '',
  kind: 'cv' as TemplateKind,
  description: '',
  body: '',
  sample: '{}',
  is_default: false,
  active: true,
};

export const TemplateEditor = ({ templateId, opened, onClose }: TemplateEditorProps) => {
  const { t } = useTranslation('admin');
  const existing = useTemplate(templateId);
  const create = useCreateTemplate();
  const update = useUpdateTemplate();
  const form = useForm({
    initialValues: EMPTY,
    validate: {
      key: (v) => (/^[a-z0-9_]{3,60}$/.test(v) ? null : t('validation.required')),
      name: (v) => (v.trim() ? null : t('validation.required')),
      sample: (v) => {
        try {
          JSON.parse(v);
          return null;
        } catch {
          return t('templates.invalidJson');
        }
      },
    },
  });
  const { setValues, reset } = form;

  useEffect(() => {
    if (!templateId) {
      reset();
      return;
    }
    if (existing.data) {
      setValues({
        key: existing.data.key,
        name: existing.data.name,
        kind: existing.data.kind,
        description: existing.data.description,
        body: existing.data.body ?? '',
        sample: JSON.stringify(existing.data.sample_context, null, 2),
        is_default: existing.data.is_default,
        active: existing.data.active,
      });
    }
  }, [templateId, existing.data, setValues, reset]);

  const isHtml = !templateId || existing.data?.engine === 'html';

  const submit = form.onSubmit((values) => {
    const sample = JSON.parse(values.sample) as Record<string, unknown>;
    const done = () => {
      notifySuccess(templateId ? t('templates.saved') : t('templates.created'));
      onClose();
    };
    if (templateId) {
      update.mutate(
        {
          id: templateId,
          changes: {
            name: values.name,
            description: values.description,
            is_default: values.is_default,
            active: values.active,
            ...(isHtml ? { body: values.body, sample_context: sample } : {}),
          },
        },
        { onSuccess: done },
      );
    } else {
      create.mutate(
        {
          key: values.key,
          name: values.name,
          kind: values.kind,
          description: values.description,
          body: values.body,
          sample_context: sample,
          is_default: values.is_default,
        },
        { onSuccess: done },
      );
    }
  });

  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="right"
      size="xl"
      title={templateId ? t('templates.edit') : t('templates.new')}
    >
      <form onSubmit={submit}>
        <Stack>
          <ErrorAlert error={create.error ?? update.error} />
          <Group grow>
            <TextInput
              label={t('templates.key')}
              disabled={Boolean(templateId)}
              {...form.getInputProps('key')}
            />
            <Select
              label={t('templates.kind')}
              disabled={Boolean(templateId)}
              data={TEMPLATE_KINDS.map((k) => ({ value: k, label: t(`templates.kinds.${k}`) }))}
              {...form.getInputProps('kind')}
            />
          </Group>
          <TextInput label={t('templates.name')} {...form.getInputProps('name')} />
          <TextInput label={t('templates.description')} {...form.getInputProps('description')} />
          {isHtml && (
            <>
              <Textarea
                label={t('templates.body')}
                autosize
                minRows={14}
                maxRows={28}
                styles={{ input: { fontFamily: 'monospace', fontSize: 12 } }}
                {...form.getInputProps('body')}
              />
              <JsonInput
                label={t('templates.sampleContext')}
                autosize
                minRows={6}
                maxRows={16}
                formatOnBlur
                {...form.getInputProps('sample')}
              />
            </>
          )}
          <Group>
            <Checkbox
              label={t('templates.isDefault')}
              {...form.getInputProps('is_default', { type: 'checkbox' })}
            />
            {templateId && (
              <Checkbox
                label={t('templates.active')}
                {...form.getInputProps('active', { type: 'checkbox' })}
              />
            )}
          </Group>
          <Group justify="flex-end">
            <Button variant="default" onClick={onClose}>
              {t('actions.cancel')}
            </Button>
            <Button type="submit" loading={create.isPending || update.isPending}>
              {t('actions.save')}
            </Button>
          </Group>
        </Stack>
      </form>
    </Drawer>
  );
};
