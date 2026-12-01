import { Button, Menu } from '@mantine/core';
import { IconChevronDown, IconWand } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { useNavigate } from 'react-router';
import { paths } from '@/shared/routing/paths';

interface CVActionsProps {
  jobId?: string | null;
  applicationId?: string | null;
  size?: 'xs' | 'sm';
}

export const CVActions = ({ jobId, applicationId, size = 'sm' }: CVActionsProps) => {
  const { t } = useTranslation('cv');
  const navigate = useNavigate();
  const ai = useFeature('ai');
  const go = (tab: string) => {
    const params = new URLSearchParams({ tab });
    if (jobId) params.set('job', jobId);
    if (applicationId) params.set('application', applicationId);
    void navigate(`${paths.cvStudio}?${params.toString()}`);
  };
  return (
    <Menu position="bottom-end">
      <Menu.Target>
        <Button
          size={size}
          variant="light"
          leftSection={<IconWand size={16} />}
          rightSection={<IconChevronDown size={14} />}
        >
          {t('actions.button')}
        </Button>
      </Menu.Target>
      <Menu.Dropdown>
        {ai && <Menu.Item onClick={() => go('tailor')}>{t('actions.tailor')}</Menu.Item>}
        {ai && <Menu.Item onClick={() => go('cover')}>{t('actions.cover')}</Menu.Item>}
        <Menu.Item onClick={() => go('ats')}>{t('actions.ats')}</Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
};
