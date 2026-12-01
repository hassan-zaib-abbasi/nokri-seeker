import { IconCrown } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'billing',
    area: 'user',
    path: paths.plan,
    load: () => import('./pages/PlanPage'),
    nav: { labelKey: 'nav.plan', icon: <IconCrown size={18} />, order: 90 },
  },
];
