import { Text } from '@mantine/core';
import { useMemo } from 'react';
import { cssVar } from '@/shared/theme/tokens';
import { diffWords } from '@/shared/lib/diff';

interface DiffTextProps {
  before: string;
  after: string;
  side: 'before' | 'after';
}

export const DiffText = ({ before, after, side }: DiffTextProps) => {
  const parts = useMemo(() => diffWords(before, after), [before, after]);
  return (
    <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
      {parts.map((part, index) => {
        if (part.op === 'same') return <span key={index}>{part.text}</span>;
        if (side === 'before' && part.op === 'removed')
          return (
            <span key={index} style={{ color: cssVar('danger'), textDecoration: 'line-through' }}>
              {part.text}
            </span>
          );
        if (side === 'after' && part.op === 'added')
          return (
            <span key={index} style={{ color: cssVar('success'), fontWeight: 600 }}>
              {part.text}
            </span>
          );
        return null;
      })}
    </Text>
  );
};
