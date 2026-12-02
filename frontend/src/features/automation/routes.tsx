import { IconRobot } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'automation',
    area: 'user',
    entitlement: 'automation',
    path: paths.automation,
    load: () => import('./pages/AutomationPage'),
    nav: { labelKey: 'nav.automation', icon: <IconRobot size={18} />, order: 19 },
  },
];
