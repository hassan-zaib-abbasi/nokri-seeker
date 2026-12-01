import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'brand',
    area: 'open',
    path: paths.brand,
    load: () => import('./pages/BrandPreviewPage'),
  },
];
