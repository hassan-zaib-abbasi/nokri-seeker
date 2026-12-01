import { Alert } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { useErrorMessage } from './useErrorMessage';

export const ErrorAlert = ({ error }: { error: unknown }) => {
  const message = useErrorMessage();
  if (!error) return null;
  return (
    <Alert color="red" icon={<IconAlertCircle size={18} />} variant="light">
      {message(error)}
    </Alert>
  );
};
