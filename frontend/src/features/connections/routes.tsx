import { IconPlugConnected } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'connections',
    area: 'user',
    entitlement: ['connections', 'email'],
    path: paths.connections,
    load: () => import('./pages/ConnectionsPage'),
    nav: { labelKey: 'nav.connections', icon: <IconPlugConnected size={18} />, order: 70 },
  },
];
