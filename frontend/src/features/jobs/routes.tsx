import { IconBriefcase2 } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'jobs',
    area: 'user',
    path: paths.jobs,
    load: () => import('./pages/JobSearchPage'),
    nav: { labelKey: 'nav.jobs', icon: <IconBriefcase2 size={18} />, order: 15 },
  },
  {
    feature: 'jobs',
    area: 'user',
    path: paths.jobPattern,
    load: () => import('./pages/JobDetailPage'),
  },
];
