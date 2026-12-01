import {
  Button,
  Checkbox,
  Group,
  Modal,
  MultiSelect,
  PasswordInput,
  Stack,
  TextInput,
} from '@mantine/core';
import { isEmail, isNotEmpty, useForm } from '@mantine/form';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useCreateUser, useRoles } from '../api';
import { TemporaryPasswordNotice } from './TemporaryPasswordNotice';

interface CreateUserModalProps {
  opened: boolean;
  onClose: () => void;
}

export const CreateUserModal = ({ opened, onClose }: CreateUserModalProps) => {
  const { t } = useTranslation('admin');
  const roles = useRoles();
  const create = useCreateUser();
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);
  const form = useForm({
    initialValues: {
      email: '',
      full_name: '',
      roles: [] as string[],
      password: '',
      must_change_password: true,
    },
    validate: {
      email: isEmail(t('validation.email')),
      full_name: isNotEmpty(t('validation.required')),
      roles: (value) => (value.length ? null : t('validation.role')),
    },
  });

  const close = () => {
    form.reset();
    create.reset();
    setTemporaryPassword(null);
    onClose();
  };

  const submit = form.onSubmit((values) => {
    create.mutate(
      { ...values, password: values.password || undefined },
      {
        onSuccess: (created) => {
          if (created.temporary_password) setTemporaryPassword(created.temporary_password);
          else close();
        },
      },
    );
  });

  return (
    <Modal opened={opened} onClose={close} title={t('users.create')} size="md">
      {temporaryPassword ? (
        <Stack>
          <TemporaryPasswordNotice password={temporaryPassword} />
          <Group justify="flex-end">
            <Button onClick={close}>{t('actions.done')}</Button>
          </Group>
        </Stack>
      ) : (
        <form onSubmit={submit} noValidate>
          <Stack>
            <ErrorAlert error={create.error} />
            <TextInput label={t('fields.email')} type="email" {...form.getInputProps('email')} />
            <TextInput label={t('fields.fullName')} {...form.getInputProps('full_name')} />
            <MultiSelect
              label={t('fields.roles')}
              data={(roles.data ?? []).map((role) => ({ value: role.key, label: role.name }))}
              {...form.getInputProps('roles')}
            />
            <PasswordInput
              label={t('fields.initialPassword')}
              description={t('fields.initialPasswordHint')}
              {...form.getInputProps('password')}
            />
            <Checkbox
              label={t('fields.mustChangePassword')}
              {...form.getInputProps('must_change_password', { type: 'checkbox' })}
            />
            <Group justify="flex-end">
              <Button variant="default" onClick={close}>
                {t('actions.cancel')}
              </Button>
              <Button type="submit" loading={create.isPending}>
                {t('users.create')}
              </Button>
            </Group>
          </Stack>
        </form>
      )}
    </Modal>
  );
};
