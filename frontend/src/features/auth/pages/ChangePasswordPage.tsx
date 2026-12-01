import { Alert, Button, Paper, PasswordInput, Stack, Title } from '@mantine/core';
import { isNotEmpty, matchesField, useForm } from '@mantine/form';
import { IconLock } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useChangePassword } from '../api';

const ChangePasswordPage = () => {
  const { t } = useTranslation('auth');
  const navigate = useNavigate();
  const forced = useSessionStore((s) => s.mustChangePassword);
  const change = useChangePassword();
  const form = useForm({
    initialValues: { current: '', next: '', confirm: '' },
    validate: {
      current: isNotEmpty(t('validation.required')),
      next: isNotEmpty(t('validation.required')),
      confirm: matchesField('next', t('validation.passwordsMatch')),
    },
  });

  const submit = form.onSubmit((values) => {
    change.mutate(
      { current_password: values.current, new_password: values.next },
      {
        onSuccess: () => {
          notifySuccess(t('changePassword.done'));
          void navigate(paths.home, { replace: true });
        },
      },
    );
  });

  return (
    <Paper withBorder shadow="sm" p="xl" radius="lg" w="100%" maw={440}>
      <form onSubmit={submit} noValidate>
        <Stack>
          <Title order={3}>{t('changePassword.title')}</Title>
          {forced && (
            <Alert color="amber" icon={<IconLock size={18} />} variant="light">
              {t('changePassword.forced')}
            </Alert>
          )}
          <ErrorAlert error={change.error} />
          <PasswordInput
            label={t('fields.currentPassword')}
            autoComplete="current-password"
            {...form.getInputProps('current')}
          />
          <PasswordInput
            label={t('fields.newPassword')}
            autoComplete="new-password"
            {...form.getInputProps('next')}
          />
          <PasswordInput
            label={t('fields.confirmPassword')}
            autoComplete="new-password"
            {...form.getInputProps('confirm')}
          />
          <Button type="submit" loading={change.isPending}>
            {t('changePassword.submit')}
          </Button>
          {!forced && (
            <Button variant="subtle" onClick={() => void navigate(-1)}>
              {t('changePassword.cancel')}
            </Button>
          )}
        </Stack>
      </form>
    </Paper>
  );
};

export default ChangePasswordPage;
