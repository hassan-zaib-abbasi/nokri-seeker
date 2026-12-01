import { lazy, type ComponentType, type LazyExoticComponent } from 'react';
import { env } from '@/shared/config/env';
import { hasPermission } from '@/shared/auth/permissions';
import type { AppRoute, RouteArea } from './types';

const routeModules = import.meta.glob<{ routes: AppRoute[] }>(
  ['/src/features/*/routes.tsx', '/src/admin/routes.tsx'],
  { eager: true },
);

export const filterEnabled = (routes: AppRoute[], disabled: ReadonlySet<string>): AppRoute[] =>
  routes.filter((route) => !disabled.has(route.feature));

export interface RegisteredRoute extends AppRoute {
  Page: LazyExoticComponent<ComponentType>;
}

export const appRoutes: RegisteredRoute[] = filterEnabled(
  Object.values(routeModules).flatMap((module) => module.routes),
  env.disabledFeatures,
).map((route) => ({ ...route, Page: lazy(route.load) }));

export const routesFor = (area: RouteArea): RegisteredRoute[] =>
  appRoutes.filter((route) => route.area === area);

export const navItemsFor = (
  routes: AppRoute[],
  area: RouteArea,
  permissions: readonly string[],
  entitled: (required?: string | readonly string[]) => boolean = () => true,
): AppRoute[] =>
  routes
    .filter(
      (r) =>
        r.area === area &&
        r.nav &&
        hasPermission(permissions, r.permission) &&
        entitled(r.entitlement),
    )
    .sort((a, b) => (a.nav?.order ?? 0) - (b.nav?.order ?? 0));
