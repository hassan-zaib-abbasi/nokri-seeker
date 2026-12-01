import { Button, Center, Stack, Text, Title } from '@mantine/core';
import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { useTranslation } from 'react-i18next';
import { paths } from '@/shared/routing/paths';

interface StatusPageProps {
  code: string;
  title: string;
  message: string;
  action?: ReactNode;
}

export const StatusPage = ({ code, title, message, action }: StatusPageProps) => {
  const { t } = useTranslation();
  return (
    <Center mih="70vh" p="md">
      <Stack align="center" gap="xs" maw={480} ta="center">
        <Text fw={700} fz={56} c="navy">
          {code}
        </Text>
        <Title order={2}>{title}</Title>
        <Text c="dimmed">{message}</Text>
        {action ?? (
          <Button component={Link} to={paths.home} mt="md">
            {t('actions.goHome')}
          </Button>
        )}
      </Stack>
    </Center>
  );
};
