import { SimpleGrid, Stack } from '@mantine/core';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { http } from '@/shared/api/client';
import { SourceCard } from '@/shared/sources/SourceCard';
import type { Health, SourceView } from '@/shared/sources/types';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';

const JobSourcesPage = () => {
  const { t } = useTranslation('connections');
  const errorMessage = useErrorMessage();
  const queryClient = useQueryClient();
  const [tests, setTests] = useState<Record<string, Health>>({});
  const sources = useQuery({
    queryKey: ['admin', 'job-sources'],
    queryFn: async () => (await http.get<SourceView[]>('/admin/job-sources')).data,
  });
  const save = useMutation({
    mutationFn: async ({
      key,
      enabled,
      values,
    }: {
      key: string;
      enabled?: boolean;
      values?: Record<string, unknown>;
    }) =>
      (await http.put<SourceView>(`/admin/job-sources/${key}`, { enabled, values: values ?? {} }))
        .data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'job-sources'] }),
  });
  const test = useMutation({
    mutationFn: async (key: string) =>
      (await http.post<Health>(`/admin/job-sources/${key}/test`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'job-sources'] }),
  });

  if (sources.isLoading) return <FullPageLoader />;

  return (
    <Stack>
      <PageHeader title={t('admin.title')} description={t('admin.subtitle')} />
      <ErrorAlert error={sources.error} />
      <SimpleGrid cols={{ base: 1, lg: 2 }}>
        {sources.data?.map((source) => (
          <SourceCard
            key={`${source.descriptor.key}-${JSON.stringify(source.values)}`}
            source={source}
            mode="admin"
            saving={save.isPending && save.variables.key === source.descriptor.key}
            testing={test.isPending && test.variables === source.descriptor.key}
            lastTest={tests[source.descriptor.key]}
            onToggle={(enabled) => save.mutate({ key: source.descriptor.key, enabled })}
            onSave={(_, values) =>
              save.mutate(
                { key: source.descriptor.key, values },
                {
                  onSuccess: () => notifySuccess(t('saved')),
                  onError: (error) => notifyError(errorMessage(error)),
                },
              )
            }
            onTest={() =>
              test.mutate(source.descriptor.key, {
                onSuccess: (health) =>
                  setTests((current) => ({ ...current, [source.descriptor.key]: health })),
              })
            }
          />
        ))}
      </SimpleGrid>
    </Stack>
  );
};

export default JobSourcesPage;
