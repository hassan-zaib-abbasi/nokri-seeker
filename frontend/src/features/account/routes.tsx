import { IconUserCircle } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'account',
    area: 'user',
    path: paths.account,
    load: () => import('./pages/AccountPage'),
    nav: { labelKey: 'nav.account', icon: <IconUserCircle size={18} />, order: 90 },
  },
];
