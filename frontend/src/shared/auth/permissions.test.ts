import { describe, expect, it } from 'vitest';
import { hasPermission } from './permissions';

describe('hasPermission', () => {
  it('allows routes without a required permission', () => {
    expect(hasPermission([], undefined)).toBe(true);
  });

  it('grants everything to the wildcard', () => {
    expect(hasPermission(['*'], 'users:manage')).toBe(true);
  });

  it('requires an exact match otherwise', () => {
    expect(hasPermission(['users:read'], 'users:read')).toBe(true);
    expect(hasPermission(['users:read'], 'users:manage')).toBe(false);
  });
});
