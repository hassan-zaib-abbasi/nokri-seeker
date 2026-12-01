import { Suspense, type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router';
import { useSessionStore } from '@/shared/auth/sessionStore';
import { grants, useMyPlan } from '@/shared/auth/entitlements';
import { usePermission } from '@/shared/auth/permissions';
import { FeatureLockedPage } from '@/shared/ui/FeatureLockedPage';
import { paths } from '@/shared/routing/paths';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { ForbiddenPage } from '@/shared/ui/ForbiddenPage';
import type { RegisteredRoute } from './registry';

export const RequireSession = () => {
  const status = useSessionStore((s) => s.status);
  const location = useLocation();
  if (status === 'unknown') return <FullPageLoader />;
  if (status === 'anonymous') {
    return <Navigate to={paths.login} replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
};

export const PublicOnly = () => {
  const status = useSessionStore((s) => s.status);
  if (status === 'unknown') return <FullPageLoader />;
  if (status === 'authenticated') return <Navigate to={paths.home} replace />;
  return <Outlet />;
};

export const RequirePermission = ({
  permission,
  children,
}: {
  permission?: string;
  children: ReactNode;
}) => (usePermission(permission) ? children : <ForbiddenPage />);

const RequireEntitlement = ({
  required,
  children,
}: {
  required?: string | readonly string[];
  children: ReactNode;
}) => {
  const plan = useMyPlan();
  if (!required) return children;
  if (plan.isLoading) return <FullPageLoader />;
  return grants(plan.data, required) ? children : <FeatureLockedPage />;
};

export const RouteElement = ({ route }: { route: RegisteredRoute }) => {
  const mustChangePassword = useSessionStore((s) => s.mustChangePassword);
  const { Page } = route;
  const needsSession = route.area !== 'open' && route.area !== 'public';
  if (needsSession && mustChangePassword && !route.allowPendingPasswordChange) {
    return <Navigate to={paths.changePassword} replace />;
  }
  return (
    <RequirePermission permission={route.permission}>
      <RequireEntitlement required={route.entitlement}>
        <Suspense fallback={<FullPageLoader />}>
          <Page />
        </Suspense>
      </RequireEntitlement>
    </RequirePermission>
  );
};
