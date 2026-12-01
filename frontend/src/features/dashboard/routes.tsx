import { IconLayoutDashboard } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'dashboard',
    area: 'user',
    path: paths.home,
    load: () => import('./pages/DashboardPage'),
    nav: { labelKey: 'nav.dashboard', icon: <IconLayoutDashboard size={18} />, order: 10 },
  },
];
