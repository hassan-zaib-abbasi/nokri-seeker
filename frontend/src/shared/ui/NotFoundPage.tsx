import { useTranslation } from 'react-i18next';
import { StatusPage } from './StatusPage';

export const NotFoundPage = () => {
  const { t } = useTranslation();
  return <StatusPage code="404" title={t('status.notFoundTitle')} message={t('status.notFound')} />;
};
