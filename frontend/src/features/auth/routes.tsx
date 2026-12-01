import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'auth',
    area: 'public',
    path: paths.login,
    load: () => import('./pages/LoginPage'),
  },
  {
    feature: 'auth',
    area: 'session',
    path: paths.changePassword,
    load: () => import('./pages/ChangePasswordPage'),
    allowPendingPasswordChange: true,
  },
];
