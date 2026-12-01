import { useTranslation } from 'react-i18next';
import { StatusPage } from './StatusPage';

export const ForbiddenPage = () => {
  const { t } = useTranslation();
  return (
    <StatusPage code="403" title={t('status.forbiddenTitle')} message={t('status.forbidden')} />
  );
};
