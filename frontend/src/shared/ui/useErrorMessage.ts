import { useTranslation } from 'react-i18next';
import { toApiError } from '@/shared/api/errors';

export const useErrorMessage = () => {
  const { t } = useTranslation('errors');
  return (error: unknown): string => {
    const apiError = toApiError(error);
    return t(apiError.code, { defaultValue: apiError.message });
  };
};
