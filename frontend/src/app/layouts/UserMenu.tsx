import { Avatar, Group, Menu, Text, UnstyledButton } from '@mantine/core';
import { IconChevronDown, IconLogout, IconShieldLock, IconUser } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { ADMIN_ACCESS } from '@/admin/permissions';
import { usePermission } from '@/shared/auth/permissions';
import { endSession } from '@/shared/auth/sessionApi';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { paths } from '@/shared/routing/paths';

const initials = (name: string) =>
  name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('');

export const UserMenu = ({ inAdmin = false }: { inAdmin?: boolean }) => {
  const { t } = useTranslation();
  const user = useSessionStore((s) => s.user);
  const canAdmin = usePermission(ADMIN_ACCESS);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  if (!user) return null;

  const logout = async () => {
    await endSession();
    queryClient.clear();
    await navigate(paths.login, { replace: true });
  };

  return (
    <Menu position="bottom-end" width={220}>
      <Menu.Target>
        <UnstyledButton aria-label={t('nav.userMenu')}>
          <Group gap="xs">
            <Avatar color="navy" radius="xl" size="md">
              {initials(user.full_name)}
            </Avatar>
            <Text fw={500} visibleFrom="sm">
              {user.full_name}
            </Text>
            <IconChevronDown size={16} />
          </Group>
        </UnstyledButton>
      </Menu.Target>
      <Menu.Dropdown>
        <Menu.Label>{user.email}</Menu.Label>
        <Menu.Item component={Link} to={paths.account} leftSection={<IconUser size={16} />}>
          {t('nav.account')}
        </Menu.Item>
        {canAdmin && (
          <Menu.Item
            component={Link}
            to={inAdmin ? paths.home : paths.admin}
            leftSection={<IconShieldLock size={16} />}
          >
            {inAdmin ? t('nav.backToApp') : t('nav.adminPortal')}
          </Menu.Item>
        )}
        <Menu.Divider />
        <Menu.Item color="red" leftSection={<IconLogout size={16} />} onClick={() => void logout()}>
          {t('actions.logout')}
        </Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
};
