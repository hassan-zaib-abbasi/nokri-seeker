import {
  Badge,
  Button,
  Group,
  NumberInput,
  Select,
  Switch,
  Table,
  Text,
  TextInput,
} from '@mantine/core';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  useProviderModels,
  useProviders,
  useRoutes,
  useSaveRoute,
  type ModelRoute,
  type RouteSettings,
} from './api';

const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];

const RouteRow = ({ route, providers }: { route: ModelRoute; providers: string[] }) => {
  const { t } = useTranslation('admin');
  const errorMessage = useErrorMessage();
  const save = useSaveRoute();
  const [draft, setDraft] = useState<RouteSettings>(route.settings);
  const dirty = JSON.stringify(draft) !== JSON.stringify(route.settings);
  const update = (patch: Partial<RouteSettings>) => setDraft((d) => ({ ...d, ...patch }));
  const models = useProviderModels(draft.provider);
  const listed = (models.data ?? []).map((m) => ({
    value: m.id,
    label: m.display_name,
  }));
  const modelOptions =
    listed.length && !listed.some((m) => m.value === draft.model)
      ? [{ value: draft.model, label: draft.model }, ...listed]
      : listed;

  return (
    <Table.Tr>
      <Table.Td>
        <Text fw={500} size="sm">
          {route.feature}
        </Text>
        <Text size="xs" c="dimmed">
          {route.description}
        </Text>
        <Badge size="xs" variant="outline" mt={4}>
          {route.tier}
        </Badge>
      </Table.Td>
      <Table.Td>
        <Select
          size="xs"
          data={providers}
          value={draft.provider}
          allowDeselect={false}
          onChange={(v) => v && update({ provider: v })}
          w={120}
        />
      </Table.Td>
      <Table.Td>
        {modelOptions.length ? (
          <Select
            size="xs"
            data={modelOptions}
            value={draft.model}
            onChange={(model) => model && update({ model })}
            allowDeselect={false}
            searchable
            nothingFoundMessage={t('aiConfig.noModels')}
            w={210}
          />
        ) : (
          <TextInput
            size="xs"
            value={draft.model}
            onChange={(e) => update({ model: e.currentTarget.value })}
            placeholder={t('aiConfig.modelPlaceholder')}
            w={210}
          />
        )}
      </Table.Td>
      <Table.Td>
        <Select
          size="xs"
          data={EFFORTS}
          value={draft.effort}
          clearable
          placeholder={t('aiConfig.providerDefault')}
          onChange={(v) => update({ effort: v as RouteSettings['effort'] })}
          w={110}
        />
      </Table.Td>
      <Table.Td>
        <NumberInput
          size="xs"
          min={1}
          value={draft.max_tokens}
          onChange={(v) => update({ max_tokens: Number(v) })}
          w={100}
        />
      </Table.Td>
      <Table.Td>
        <Switch
          checked={draft.fallbacks}
          onChange={(e) => update({ fallbacks: e.currentTarget.checked })}
        />
      </Table.Td>
      <Table.Td>
        <Switch
          checked={draft.enabled}
          onChange={(e) => update({ enabled: e.currentTarget.checked })}
        />
      </Table.Td>
      <Table.Td>
        <Button
          size="xs"
          disabled={!dirty}
          loading={save.isPending}
          onClick={() => {
            save.mutate(
              { feature: route.feature, settings: draft },
              {
                onSuccess: () => notifySuccess(t('aiConfig.routeSaved')),
                onError: (error) => notifyError(errorMessage(error)),
              },
            );
          }}
        >
          {t('actions.save')}
        </Button>
      </Table.Td>
    </Table.Tr>
  );
};

export const RoutesTable = () => {
  const { t } = useTranslation('admin');
  const routes = useRoutes();
  const providers = useProviders();
  return (
    <Table.ScrollContainer minWidth={980}>
      <Table verticalSpacing="sm">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>{t('aiConfig.feature')}</Table.Th>
            <Table.Th>{t('aiConfig.provider')}</Table.Th>
            <Table.Th>{t('aiConfig.model')}</Table.Th>
            <Table.Th>{t('aiConfig.effort')}</Table.Th>
            <Table.Th>{t('aiConfig.maxTokens')}</Table.Th>
            <Table.Th>{t('aiConfig.fallbacks')}</Table.Th>
            <Table.Th>{t('aiConfig.enabled')}</Table.Th>
            <Table.Th />
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {routes.data?.map((route) => (
            <RouteRow
              key={`${route.feature}-${route.updated_at}`}
              route={route}
              providers={providers.data ?? []}
            />
          ))}
        </Table.Tbody>
      </Table>
      <Group mt="xs">
        <Text size="xs" c="dimmed">
          {t('aiConfig.routesHint')}
        </Text>
      </Group>
    </Table.ScrollContainer>
  );
};
