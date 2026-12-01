import { Button, Checkbox, Group, Modal, PasswordInput, Stack, Text } from '@mantine/core';
import { useForm } from '@mantine/form';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useResetPassword } from '../api';
import { TemporaryPasswordNotice } from './TemporaryPasswordNotice';

interface ResetPasswordModalProps {
  userId: string;
  opened: boolean;
  onClose: () => void;
}

export const ResetPasswordModal = ({ userId, opened, onClose }: ResetPasswordModalProps) => {
  const { t } = useTranslation('admin');
  const reset = useResetPassword(userId);
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);
  const form = useForm({ initialValues: { new_password: '', must_change_password: true } });

  const close = () => {
    form.reset();
    reset.reset();
    setTemporaryPassword(null);
    onClose();
  };

  const submit = form.onSubmit((values) => {
    reset.mutate(
      { ...values, new_password: values.new_password || undefined },
      {
        onSuccess: (result) => {
          if (result.temporary_password) {
            setTemporaryPassword(result.temporary_password);
          } else {
            notifySuccess(t('resetPassword.done'));
            close();
          }
        },
      },
    );
  });

  return (
    <Modal opened={opened} onClose={close} title={t('resetPassword.title')}>
      {temporaryPassword ? (
        <Stack>
          <TemporaryPasswordNotice password={temporaryPassword} />
          <Group justify="flex-end">
            <Button onClick={close}>{t('actions.done')}</Button>
          </Group>
        </Stack>
      ) : (
        <form onSubmit={submit}>
          <Stack>
            <Text size="sm" c="dimmed">
              {t('resetPassword.body')}
            </Text>
            <ErrorAlert error={reset.error} />
            <PasswordInput
              label={t('fields.newPassword')}
              description={t('fields.initialPasswordHint')}
              {...form.getInputProps('new_password')}
            />
            <Checkbox
              label={t('fields.mustChangePassword')}
              {...form.getInputProps('must_change_password', { type: 'checkbox' })}
            />
            <Group justify="flex-end">
              <Button variant="default" onClick={close}>
                {t('actions.cancel')}
              </Button>
              <Button type="submit" loading={reset.isPending}>
                {t('resetPassword.submit')}
              </Button>
            </Group>
          </Stack>
        </form>
      )}
    </Modal>
  );
};
