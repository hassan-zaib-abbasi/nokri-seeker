import { Box, Center, Group, Stack } from '@mantine/core';
import { Outlet } from 'react-router';
import { ColorSchemeToggle } from '@/shared/ui/ColorSchemeToggle';
import { Logo } from '@/shared/ui/Logo';

export const AuthLayout = () => (
  <Box mih="100vh" p="md">
    <Group justify="flex-end">
      <ColorSchemeToggle />
    </Group>
    <Center mih="85vh">
      <Stack align="center" gap="xl" w="100%">
        <Logo height={44} />
        <Outlet />
      </Stack>
    </Center>
  </Box>
);
