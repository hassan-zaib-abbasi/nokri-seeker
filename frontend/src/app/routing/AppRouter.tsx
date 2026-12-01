import { lazy, Suspense } from 'react';
import { createBrowserRouter, RouterProvider, type RouteObject } from 'react-router';
import { ADMIN_ACCESS } from '@/admin/permissions';
import { AuthLayout } from '@/app/layouts/AuthLayout';
import { UserLayout } from '@/app/layouts/UserLayout';
import { paths } from '@/shared/routing/paths';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { NotFoundPage } from '@/shared/ui/NotFoundPage';
import { RouteErrorPage } from '@/shared/ui/RouteErrorPage';
import { PublicOnly, RequirePermission, RequireSession, RouteElement } from './guards';
import { routesFor, type RegisteredRoute } from './registry';

const AdminLayout = lazy(() => import('@/admin/layout/AdminLayout'));

const toRouteObject = (route: RegisteredRoute): RouteObject => ({
  path: route.path,
  element: <RouteElement route={route} />,
});

const router = createBrowserRouter([
  {
    errorElement: <RouteErrorPage />,
    children: [
      { element: <AuthLayout />, children: routesFor('open').map(toRouteObject) },
      {
        element: <PublicOnly />,
        children: [{ element: <AuthLayout />, children: routesFor('public').map(toRouteObject) }],
      },
      {
        element: <RequireSession />,
        children: [
          { element: <AuthLayout />, children: routesFor('session').map(toRouteObject) },
          { element: <UserLayout />, children: routesFor('user').map(toRouteObject) },
          {
            path: paths.admin,
            element: (
              <RequirePermission permission={ADMIN_ACCESS}>
                <Suspense fallback={<FullPageLoader />}>
                  <AdminLayout />
                </Suspense>
              </RequirePermission>
            ),
            children: routesFor('admin').map(toRouteObject),
          },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export const AppRouter = () => <RouterProvider router={router} />;
