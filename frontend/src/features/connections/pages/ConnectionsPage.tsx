import { Alert, SimpleGrid, Stack, Tabs } from '@mantine/core';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { IconInfoCircle } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';
import { EmailAccountPanel } from '@/features/email';
import { http } from '@/shared/api/client';
import { SourceCard } from '@/shared/sources/SourceCard';
import type { Health, SourceView } from '@/shared/sources/types';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';

const ConnectionsPage = () => {
  const { t } = useTranslation('connections');
  const errorMessage = useErrorMessage();
  const queryClient = useQueryClient();
  const [tests, setTests] = useState<Record<string, Health>>({});
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'email' ? 'email' : 'jobs';
  const connections = useQuery({
    queryKey: ['connections'],
    queryFn: async () => (await http.get<SourceView[]>('/connections')).data,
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
      (await http.put<SourceView>(`/connections/${key}`, { enabled, values: values ?? {} })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['connections'] }),
  });
  const test = useMutation({
    mutationFn: async (key: string) => (await http.post<Health>(`/connections/${key}/test`)).data,
  });

  if (connections.isLoading) return <FullPageLoader />;

  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitleAll')} />
      <Tabs
        value={tab}
        onChange={(v) => setParams(v === 'email' ? { tab: 'email' } : {}, { replace: true })}
        keepMounted={false}
      >
        <Tabs.List mb="md">
          <Tabs.Tab value="jobs">{t('tabs.jobs')}</Tabs.Tab>
          <Tabs.Tab value="email">{t('tabs.email')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="jobs">
          <Stack>
            <Alert variant="light" icon={<IconInfoCircle size={18} />}>
              {t('legalNote')}
            </Alert>
            <ErrorAlert error={connections.error} />
            <SimpleGrid cols={{ base: 1, lg: 2 }}>
              {connections.data?.map((source) => (
                <SourceCard
                  key={`${source.descriptor.key}-${JSON.stringify(source.values)}`}
                  source={source}
                  mode="user"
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
        </Tabs.Panel>
        <Tabs.Panel value="email">
          <EmailAccountPanel />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
};

export default ConnectionsPage;
