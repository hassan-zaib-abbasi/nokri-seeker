import { Badge, Group, Paper, Stack, Text } from '@mantine/core';
import { IconFileCv } from '@tabler/icons-react';
import type { DragEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import type { Application } from '../api';

interface ApplicationCardProps {
  application: Application;
  onOpen: (id: string) => void;
  draggable?: boolean;
  /** Name of the CV used, if known. */
  cvName?: string;
}

export const DRAG_TYPE = 'application/x-nokri-application';

export const ApplicationCard = ({
  application,
  onOpen,
  draggable = true,
  cvName,
}: ApplicationCardProps) => {
  const { t } = useTranslation('applications');
  const onDragStart = (event: DragEvent<HTMLDivElement>) => {
    event.dataTransfer.setData(DRAG_TYPE, application.id);
    event.dataTransfer.effectAllowed = 'move';
  };
  return (
    <Paper
      withBorder
      p="sm"
      draggable={draggable}
      onDragStart={onDragStart}
      onClick={() => onOpen(application.id)}
      style={{ cursor: 'pointer' }}
    >
      <Stack gap={4}>
        <Text fw={600} size="sm" lineClamp={2}>
          {application.job.title}
        </Text>
        <Text size="xs" c="dimmed" lineClamp={1}>
          {application.job.company}
          {application.job.location ? ` · ${application.job.location}` : ''}
        </Text>
        <Group gap={4} justify="space-between">
          <Badge size="xs" variant="light">
            {t(`channels.${application.channel}`)}
          </Badge>
          {application.match_score !== null && (
            <Badge size="xs" variant="outline">
              {t('card.match', { score: application.match_score })}
            </Badge>
          )}
        </Group>
        {cvName && (
          <Group gap={4} wrap="nowrap">
            <IconFileCv size={12} />
            <Text size="xs" c="dimmed" lineClamp={1}>
              {cvName}
            </Text>
          </Group>
        )}
        <Text size="xs" c="dimmed">
          {formatDateTime(application.updated_at)}
        </Text>
      </Stack>
    </Paper>
  );
};
