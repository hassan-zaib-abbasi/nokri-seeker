import { AppShell, Badge, Burger, Group } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { Link, Outlet } from 'react-router';
import type { RouteArea } from '@/app/routing/types';
import { ColorSchemeToggle } from '@/shared/ui/ColorSchemeToggle';
import { cssVar } from '@/shared/theme/tokens';
import { Logo } from '@/shared/ui/Logo';
import { NavList } from './NavList';
import { UserMenu } from './UserMenu';

interface ShellLayoutProps {
  area: RouteArea;
  namespace: string;
  homePath: string;
  badge?: string;
}

export const ShellLayout = ({ area, namespace, homePath, badge }: ShellLayoutProps) => {
  const [opened, { toggle, close }] = useDisclosure();
  return (
    <AppShell
      header={{ height: 64 }}
      navbar={{ width: 248, breakpoint: 'sm', collapsed: { mobile: !opened } }}
      padding="lg"
    >
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" />
            <Link to={homePath} aria-label="home">
              <Logo height={30} />
            </Link>
            {badge && (
              <Badge color="amber" variant="filled" c={cssVar('onAccent')}>
                {badge}
              </Badge>
            )}
          </Group>
          <Group gap="sm">
            <ColorSchemeToggle />
            <UserMenu inAdmin={area === 'admin'} />
          </Group>
        </Group>
      </AppShell.Header>
      <AppShell.Navbar p="sm">
        <NavList area={area} namespace={namespace} onNavigate={close} />
      </AppShell.Navbar>
      <AppShell.Main>
        <Outlet />
      </AppShell.Main>
    </AppShell>
  );
};
