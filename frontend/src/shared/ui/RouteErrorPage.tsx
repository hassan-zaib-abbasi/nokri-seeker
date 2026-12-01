import { Button } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { StatusPage } from './StatusPage';

export const RouteErrorPage = () => {
  const { t } = useTranslation();
  return (
    <StatusPage
      code="!"
      title={t('status.errorTitle')}
      message={t('status.error')}
      action={
        <Button
          mt="md"
          onClick={() => {
            window.location.reload();
          }}
        >
          {t('actions.reload')}
        </Button>
      }
    />
  );
};
