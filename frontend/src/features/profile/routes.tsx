import { IconId } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'profile',
    area: 'user',
    path: paths.profile,
    load: () => import('./pages/ProfilePage'),
    nav: { labelKey: 'nav.profile', icon: <IconId size={18} />, order: 20 },
  },
];
