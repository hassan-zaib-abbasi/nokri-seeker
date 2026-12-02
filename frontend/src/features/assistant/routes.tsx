import { IconMessageChatbot, IconPlugConnected } from '@tabler/icons-react';
import type { AppRoute } from '@/app/routing/types';
import { paths } from '@/shared/routing/paths';

export const routes: AppRoute[] = [
  {
    feature: 'assistant',
    area: 'user',
    entitlement: 'assistant',
    path: paths.assistant,
    load: () => import('./pages/AssistantPage'),
    nav: { labelKey: 'nav.assistant', icon: <IconMessageChatbot size={18} />, order: 5 },
  },
  {
    feature: 'mcp',
    area: 'user',
    entitlement: 'mcp',
    path: paths.mcp,
    load: () => import('./pages/McpPage'),
    nav: { labelKey: 'nav.mcp', icon: <IconPlugConnected size={18} />, order: 95 },
  },
];
