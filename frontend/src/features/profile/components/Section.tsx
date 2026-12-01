import { Button, Group, Paper, Stack, Text, Title } from '@mantine/core';
import { IconPlus } from '@tabler/icons-react';
import type { ReactNode } from 'react';

interface SectionProps {
  title: string;
  hint?: string;
  addLabel?: string;
  onAdd?: () => void;
  children: ReactNode;
}

export const Section = ({ title, hint, addLabel, onAdd, children }: SectionProps) => (
  <Paper withBorder p="lg">
    <Stack gap="sm">
      <Group justify="space-between">
        <div>
          <Title order={4}>{title}</Title>
          {hint && (
            <Text size="xs" c="dimmed">
              {hint}
            </Text>
          )}
        </div>
        {onAdd && (
          <Button size="xs" variant="light" leftSection={<IconPlus size={14} />} onClick={onAdd}>
            {addLabel}
          </Button>
        )}
      </Group>
      {children}
    </Stack>
  </Paper>
);
