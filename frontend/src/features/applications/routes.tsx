import { IconLayoutKanban } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'applications',
    area: 'user',
    entitlement: 'applications',
    path: paths.applications,
    load: () => import('./pages/ApplicationsPage'),
    nav: { labelKey: 'nav.applications', icon: <IconLayoutKanban size={18} />, order: 18 },
  },
];
