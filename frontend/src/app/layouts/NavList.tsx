import { NavLink as MantineNavLink, Stack } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { Link, useLocation } from 'react-router';
import { appRoutes, navItemsFor } from '@/app/routing/registry';
import type { RouteArea } from '@/app/routing/types';
import { grants, useMyPlan } from '@/shared/auth/entitlements';
import { usePermissions } from '@/shared/auth/permissions';

interface NavListProps {
  area: RouteArea;
  namespace: string;
  onNavigate?: () => void;
}

export const NavList = ({ area, namespace, onNavigate }: NavListProps) => {
  const { t } = useTranslation(namespace);
  const { pathname } = useLocation();
  const permissions = usePermissions();
  const plan = useMyPlan().data;
  const items = navItemsFor(appRoutes, area, permissions, (required) => grants(plan, required));
  const activePath = items
    .map((item) => item.path)
    .filter((path) => pathname === path || pathname.startsWith(`${path}/`))
    .sort((a, b) => b.length - a.length)[0];

  return (
    <Stack gap={4}>
      {items.map((item) => (
        <MantineNavLink
          key={item.path}
          component={Link}
          to={item.path}
          label={t(item.nav?.labelKey ?? '')}
          leftSection={item.nav?.icon}
          active={item.path === activePath}
          onClick={onNavigate}
          variant="light"
        />
      ))}
    </Stack>
  );
};
