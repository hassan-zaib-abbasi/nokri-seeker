import { SimpleGrid, Stack } from '@mantine/core';
import { IconUserCheck, IconUserOff, IconUsers } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { StatTile } from '@/shared/ui/StatTile';
import { useOverview } from '../api';

const AdminOverviewPage = () => {
  const { t } = useTranslation('admin');
  const overview = useOverview();
  const value = (n?: number) => (overview.isLoading ? '…' : (n ?? 0));

  return (
    <Stack>
      <PageHeader title={t('overview.title')} description={t('overview.subtitle')} />
      <ErrorAlert error={overview.error} />
      <SimpleGrid cols={{ base: 1, sm: 3 }}>
        <StatTile
          tone="info"
          label={t('overview.totalUsers')}
          value={value(overview.data?.total_users)}
          icon={<IconUsers />}
        />
        <StatTile
          tone="highlight"
          label={t('overview.activeUsers')}
          value={value(overview.data?.active_users)}
          icon={<IconUserCheck />}
        />
        <StatTile
          tone="alert"
          label={t('overview.disabledUsers')}
          value={value(overview.data?.disabled_users)}
          icon={<IconUserOff />}
        />
      </SimpleGrid>
    </Stack>
  );
};

export default AdminOverviewPage;
