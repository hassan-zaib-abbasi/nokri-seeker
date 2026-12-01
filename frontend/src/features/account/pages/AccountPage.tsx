import { Badge, Button, Group, Paper, Stack, Text, TextInput, Title } from '@mantine/core';
import { isNotEmpty, useForm } from '@mantine/form';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { AIUsageCard } from '@/shared/ai/AIUsageCard';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useUpdateProfile } from '../api';

const AccountPage = () => {
  const { t } = useTranslation('account');
  const user = useSessionStore((s) => s.user);
  const update = useUpdateProfile();
  const form = useForm({
    initialValues: { fullName: user?.full_name ?? '' },
    validate: { fullName: isNotEmpty(t('required')) },
  });
  if (!user) return null;

  const submit = form.onSubmit(({ fullName }) => {
    update.mutate(fullName, {
      onSuccess: () => {
        notifySuccess(t('saved'));
      },
    });
  });

  return (
    <Stack maw={640}>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Paper withBorder p="lg" radius="lg">
        <form onSubmit={submit}>
          <Stack>
            <Title order={4}>{t('profile')}</Title>
            <ErrorAlert error={update.error} />
            <TextInput label={t('email')} value={user.email} readOnly />
            <TextInput label={t('fullName')} {...form.getInputProps('fullName')} />
            <Group gap="xs">
              <Text size="sm" c="dimmed">
                {t('roles')}
              </Text>
              {user.roles.map((role) => (
                <Badge key={role} variant="light">
                  {role}
                </Badge>
              ))}
            </Group>
            <Group justify="flex-end">
              <Button type="submit" loading={update.isPending}>
                {t('save')}
              </Button>
            </Group>
          </Stack>
        </form>
      </Paper>
      <AIUsageCard />
      <Paper withBorder p="lg" radius="lg">
        <Group justify="space-between">
          <div>
            <Title order={4}>{t('security')}</Title>
            <Text c="dimmed" size="sm">
              {t('securityHint')}
            </Text>
          </div>
          <Button variant="light" component={Link} to={paths.changePassword}>
            {t('changePassword')}
          </Button>
        </Group>
      </Paper>
    </Stack>
  );
};

export default AccountPage;
