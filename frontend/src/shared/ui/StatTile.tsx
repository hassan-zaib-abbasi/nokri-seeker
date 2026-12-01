import { Group, Paper, Stack, Text, UnstyledButton } from '@mantine/core';
import { IconChevronRight } from '@tabler/icons-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { cssVar, type SemanticTokens } from '@/shared/theme/tokens';

export type TileTone = 'info' | 'warm' | 'highlight' | 'alert' | 'neutral';

const toneTokens: Record<TileTone, [keyof SemanticTokens, keyof SemanticTokens]> = {
  info: ['tileInfoBg', 'tileInfoFg'],
  warm: ['tileWarmBg', 'tileWarmFg'],
  highlight: ['tileHighlightBg', 'tileHighlightFg'],
  alert: ['tileAlertBg', 'tileAlertFg'],
  neutral: ['surfaceMuted', 'text'],
};

interface StatTileProps {
  label: string;
  value?: ReactNode;
  icon?: ReactNode;
  tone?: TileTone;
  to?: string;
}

export const StatTile = ({ label, value, icon, tone = 'info', to }: StatTileProps) => {
  const [bg, fg] = toneTokens[tone];
  const tile = (
    <Paper
      p="sm"
      radius="md"
      mih={112}
      style={{ background: cssVar(bg), color: cssVar(fg), display: 'flex' }}
    >
      <Stack justify="space-between" gap={4} w="100%">
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          {icon}
          {to && <IconChevronRight size={16} opacity={0.6} />}
        </Group>
        <div>
          {value !== undefined && (
            <Text fz={22} fw={600} lh={1.2}>
              {value}
            </Text>
          )}
          <Text fz="sm" fw={500}>
            {label}
          </Text>
        </div>
      </Stack>
    </Paper>
  );
  return to ? (
    <UnstyledButton component={Link} to={to} style={{ display: 'block' }}>
      {tile}
    </UnstyledButton>
  ) : (
    tile
  );
};
