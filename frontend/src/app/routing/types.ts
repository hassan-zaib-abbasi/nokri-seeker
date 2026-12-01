import type { ComponentType, ReactNode } from 'react';

/**
 * open: anyone; public: signed-out only; session: signed-in with minimal layout;
 * user: main app layout; admin: Admin Portal layout.
 */
export type RouteArea = 'open' | 'public' | 'session' | 'user' | 'admin';

export interface NavEntry {
  labelKey: string;
  icon: ReactNode;
  order: number;
}

export interface AppRoute {
  /** Feature key; features listed in VITE_DISABLED_FEATURES are dropped. */
  feature: string;
  area: RouteArea;
  path: string;
  load: () => Promise<{ default: ComponentType }>;
  permission?: string;
  /** Plan features; the route is shown when the user has any of them. */
  entitlement?: string | readonly string[];
  /** Reachable while a forced password change is pending. */
  allowPendingPasswordChange?: boolean;
  nav?: NavEntry;
}
