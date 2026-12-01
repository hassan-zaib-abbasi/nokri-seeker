import { useTranslation } from 'react-i18next';
import { ShellLayout } from '@/app/layouts/ShellLayout';
import { paths } from '@/shared/routing/paths';

const AdminLayout = () => {
  const { t } = useTranslation('admin');
  return <ShellLayout area="admin" namespace="admin" homePath={paths.admin} badge={t('badge')} />;
};

export default AdminLayout;
