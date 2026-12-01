import { Button, Paper, PasswordInput, Stack, Text, TextInput, Title } from '@mantine/core';
import { isEmail, isNotEmpty, useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { useLocation, useNavigate } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useLogin } from '../api';

const LoginPage = () => {
  const { t } = useTranslation('auth');
  const navigate = useNavigate();
  const location = useLocation();
  const login = useLogin();
  const form = useForm({
    initialValues: { email: '', password: '' },
    validate: {
      email: isEmail(t('validation.email')),
      password: isNotEmpty(t('validation.required')),
    },
  });

  const submit = form.onSubmit((values) => {
    login.mutate(values, {
      onSuccess: (me) => {
        const from = (location.state as { from?: string } | null)?.from;
        void navigate(me.must_change_password ? paths.changePassword : (from ?? paths.home), {
          replace: true,
        });
      },
    });
  });

  return (
    <Paper withBorder shadow="sm" p="xl" radius="lg" w="100%" maw={420}>
      <form onSubmit={submit} noValidate>
        <Stack>
          <div>
            <Title order={3}>{t('login.title')}</Title>
            <Text c="dimmed" size="sm">
              {t('login.subtitle')}
            </Text>
          </div>
          <ErrorAlert error={login.error} />
          <TextInput
            label={t('fields.email')}
            type="email"
            autoComplete="username"
            autoFocus
            {...form.getInputProps('email')}
          />
          <PasswordInput
            label={t('fields.password')}
            autoComplete="current-password"
            {...form.getInputProps('password')}
          />
          <Button type="submit" loading={login.isPending} fullWidth>
            {t('login.submit')}
          </Button>
          <Text c="dimmed" size="xs" ta="center">
            {t('login.noSignup')}
          </Text>
        </Stack>
      </form>
    </Paper>
  );
};

export default LoginPage;
