import { Button } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { StatusPage } from './StatusPage';

export const FeatureLockedPage = () => {
  const { t } = useTranslation();
  return (
    <StatusPage
      code="🔒"
      title={t('status.lockedTitle')}
      message={t('status.locked')}
      action={
        <Button component={Link} to={paths.plan} mt="md">
          {t('actions.viewPlans')}
        </Button>
      }
    />
  );
};
