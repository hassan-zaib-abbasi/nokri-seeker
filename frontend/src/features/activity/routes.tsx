import { IconHistory } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'activity',
    area: 'user',
    path: paths.activity,
    load: () => import('./pages/ActivityPage'),
    nav: { labelKey: 'nav.activity', icon: <IconHistory size={18} />, order: 90 },
  },
];
