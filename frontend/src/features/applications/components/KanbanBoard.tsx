import { Badge, Group, Paper, ScrollArea, SimpleGrid, Stack, Text } from '@mantine/core';
import { useState, type DragEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { cssVar } from '@/shared/theme/tokens';
import { notifyError } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { STATUSES, useSetStatus, type Application, type ApplicationStatus } from '../api';
import { ApplicationCard, DRAG_TYPE } from './ApplicationCard';
import { useCvOptions } from './useCvNames';

interface KanbanBoardProps {
  board: Record<ApplicationStatus, Application[]>;
  onOpen: (id: string) => void;
}

export const KanbanBoard = ({ board, onOpen }: KanbanBoardProps) => {
  const { t } = useTranslation('applications');
  const cvs = useCvOptions();
  const errorMessage = useErrorMessage();
  const setStatus = useSetStatus();
  const [over, setOver] = useState<ApplicationStatus | null>(null);

  const onDrop = (status: ApplicationStatus) => (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setOver(null);
    const id = event.dataTransfer.getData(DRAG_TYPE);
    const current = STATUSES.find((s) => board[s].some((a) => a.id === id));
    if (!id || current === status) return;
    setStatus.mutate({ id, status }, { onError: (error) => notifyError(errorMessage(error)) });
  };

  return (
    <SimpleGrid cols={{ base: 1, sm: 2, lg: 5 }} spacing="sm">
      {STATUSES.map((status) => (
        <Paper
          key={status}
          p="xs"
          bg={cssVar('surfaceMuted')}
          withBorder
          onDragOver={(event) => {
            event.preventDefault();
            setOver(status);
          }}
          onDragLeave={() => setOver((current) => (current === status ? null : current))}
          onDrop={onDrop(status)}
          style={{
            outline: over === status ? `2px dashed ${cssVar('primary')}` : 'none',
            minHeight: 320,
          }}
        >
          <Group justify="space-between" mb="xs" px={4}>
            <Text fw={600} size="sm">
              {t(`statuses.${status}`)}
            </Text>
            <Badge size="sm" variant="light">
              {board[status].length}
            </Badge>
          </Group>
          <ScrollArea.Autosize mah="65vh">
            <Stack gap="xs">
              {board[status].map((application) => (
                <ApplicationCard
                  key={application.id}
                  application={application}
                  onOpen={onOpen}
                  cvName={
                    application.cv_document_id
                      ? cvs.names.get(application.cv_document_id)
                      : undefined
                  }
                />
              ))}
              {board[status].length === 0 && (
                <Text size="xs" c="dimmed" ta="center" py="md">
                  {t('board.dropHere')}
                </Text>
              )}
            </Stack>
          </ScrollArea.Autosize>
        </Paper>
      ))}
    </SimpleGrid>
  );
};
