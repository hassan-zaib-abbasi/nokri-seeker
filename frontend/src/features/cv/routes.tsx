import { IconWand } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'cv',
    area: 'user',
    entitlement: 'cv_studio',
    path: paths.cvStudio,
    load: () => import('./pages/CVStudioPage'),
    nav: { labelKey: 'nav.cvStudio', icon: <IconWand size={18} />, order: 22 },
  },
  {
    feature: 'cv',
    area: 'user',
    entitlement: 'cv_studio',
    path: paths.cvDraftPattern,
    load: () => import('./pages/DraftPage'),
  },
];
