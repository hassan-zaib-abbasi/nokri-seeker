import { useSessionStore } from './sessionStore';

export const WILDCARD_PERMISSION = '*';

const NO_PERMISSIONS: readonly string[] = [];

export const usePermissions = (): readonly string[] =>
  useSessionStore((state) => state.user?.permissions ?? NO_PERMISSIONS);

export const hasPermission = (granted: readonly string[], required?: string): boolean =>
  !required || granted.includes(WILDCARD_PERMISSION) || granted.includes(required);

export const usePermission = (required?: string): boolean => {
  return hasPermission(usePermissions(), required);
};
