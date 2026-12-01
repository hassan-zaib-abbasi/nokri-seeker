import { localStorageColorSchemeManager, MantineProvider } from '@mantine/core';
import { ModalsProvider } from '@mantine/modals';
import { Notifications } from '@mantine/notifications';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect } from 'react';
import { restoreSession } from '@/shared/auth/sessionApi';
import { useSessionKeepAlive } from '@/shared/auth/useSessionKeepAlive';
import { cssVariablesResolver, theme } from '@/shared/theme/theme';
import { AppRouter } from './routing/AppRouter';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

const colorSchemeManager = localStorageColorSchemeManager({ key: 'ns-color-scheme' });

const SessionLifecycle = () => {
  useEffect(() => {
    void restoreSession();
  }, []);
  useSessionKeepAlive();
  return null;
};

export const App = () => (
  <MantineProvider
    theme={theme}
    cssVariablesResolver={cssVariablesResolver}
    colorSchemeManager={colorSchemeManager}
    defaultColorScheme="auto"
  >
    <QueryClientProvider client={queryClient}>
      <ModalsProvider>
        <Notifications position="top-right" />
        <SessionLifecycle />
        <AppRouter />
      </ModalsProvider>
    </QueryClientProvider>
  </MantineProvider>
);
