import { Badge } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import type { UserStatus } from '@/shared/api/types';

export const UserStatusBadge = ({ status }: { status: UserStatus }) => {
  const { t } = useTranslation('admin');
  return (
    <Badge color={status === 'active' ? 'green' : 'gray'} variant="light">
      {t(`status.${status}`)}
    </Badge>
  );
};
