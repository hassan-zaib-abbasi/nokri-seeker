import { Button, Menu } from '@mantine/core';
import { IconChevronDown, IconLayoutKanban } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { toApiError } from '@/shared/api/errors';
import { paths } from '@/shared/routing/paths';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { useCreateApplication, type ApplicationStatus } from '../api';

export const TrackApplicationButton = ({ jobId }: { jobId: string }) => {
  const { t } = useTranslation('applications');
  const navigate = useNavigate();
  const errorMessage = useErrorMessage();
  const create = useCreateApplication();

  const track = (status: ApplicationStatus) =>
    create.mutate(
      { job_id: jobId, status },
      {
        onSuccess: () => notifySuccess(t('track.added', { status: t(`statuses.${status}`) })),
        onError: (error) => {
          if (toApiError(error).code === 'application_exists') void navigate(paths.applications);
          else notifyError(errorMessage(error));
        },
      },
    );

  return (
    <Menu position="bottom-end">
      <Menu.Target>
        <Button
          variant="light"
          loading={create.isPending}
          leftSection={<IconLayoutKanban size={16} />}
          rightSection={<IconChevronDown size={14} />}
        >
          {t('track.button')}
        </Button>
      </Menu.Target>
      <Menu.Dropdown>
        <Menu.Item onClick={() => track('applied')}>{t('track.applied')}</Menu.Item>
        <Menu.Item onClick={() => track('saved')}>{t('track.saved')}</Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
};
