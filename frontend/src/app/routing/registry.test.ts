import { describe, expect, it } from 'vitest';
import { filterEnabled, navItemsFor } from './registry';
import type { AppRoute } from './types';

const page = () => Promise.resolve({ default: () => null });

const routes: AppRoute[] = [
  { feature: 'jobs', area: 'user', path: '/jobs', load: page, nav: nav(20) },
  { feature: 'dashboard', area: 'user', path: '/', load: page, nav: nav(10) },
  { feature: 'secret', area: 'user', path: '/secret', load: page, permission: 'x', nav: nav(5) },
  { feature: 'users', area: 'admin', path: '/admin/users', load: page, nav: nav(1) },
  { feature: 'detail', area: 'user', path: '/jobs/:id', load: page },
];

function nav(order: number) {
  return { labelKey: 'label', icon: null, order };
}

describe('route registry', () => {
  it('drops disabled features', () => {
    const enabled = filterEnabled(routes, new Set(['jobs']));
    expect(enabled.map((r) => r.feature)).not.toContain('jobs');
  });

  it('builds nav for one area, sorted, filtered by permission, without nav-less routes', () => {
    expect(navItemsFor(routes, 'user', []).map((r) => r.path)).toEqual(['/', '/jobs']);
    expect(navItemsFor(routes, 'user', ['x']).map((r) => r.path)).toEqual([
      '/secret',
      '/',
      '/jobs',
    ]);
    expect(navItemsFor(routes, 'admin', ['*']).map((r) => r.path)).toEqual(['/admin/users']);
  });
});
