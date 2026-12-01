import { IconFiles } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'documents',
    area: 'user',
    path: paths.documents,
    load: () => import('./pages/DocumentsPage'),
    nav: { labelKey: 'nav.documents', icon: <IconFiles size={18} />, order: 30 },
  },
  {
    feature: 'documents',
    area: 'user',
    path: paths.documentPattern,
    load: () => import('./pages/DocumentPage'),
  },
];
