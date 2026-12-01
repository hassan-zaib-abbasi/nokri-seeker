import {
  Button,
  Group,
  Modal,
  NumberInput,
  SimpleGrid,
  Stack,
  Table,
  Text,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { IconPlus } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { usePricing, useSavePricing, type PricingInput } from './api';

const EMPTY: PricingInput = {
  provider: 'anthropic',
  model: '',
  input_per_mtok: 0,
  output_per_mtok: 0,
  cache_write_per_mtok: 0,
  cache_read_per_mtok: 0,
};

export const PricingTable = () => {
  const { t } = useTranslation('admin');
  const pricing = usePricing();
  const save = useSavePricing();
  const [opened, setOpened] = useState(false);
  const form = useForm<PricingInput>({
    initialValues: EMPTY,
    validate: { model: (v) => (v.trim() ? null : t('validation.required')) },
  });

  const open = (values: PricingInput) => {
    form.setValues(values);
    setOpened(true);
  };

  return (
    <Stack>
      <Group justify="space-between">
        <Text size="sm" c="dimmed">
          {t('aiConfig.pricingHint')}
        </Text>
        <Button size="xs" leftSection={<IconPlus size={14} />} onClick={() => open(EMPTY)}>
          {t('aiConfig.addPrice')}
        </Button>
      </Group>
      <Table verticalSpacing="sm">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>{t('aiConfig.provider')}</Table.Th>
            <Table.Th>{t('aiConfig.model')}</Table.Th>
            <Table.Th ta="right">{t('aiConfig.input')}</Table.Th>
            <Table.Th ta="right">{t('aiConfig.output')}</Table.Th>
            <Table.Th ta="right">{t('aiConfig.cacheWrite')}</Table.Th>
            <Table.Th ta="right">{t('aiConfig.cacheRead')}</Table.Th>
            <Table.Th>{t('aiConfig.since')}</Table.Th>
            <Table.Th />
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {pricing.data?.map((p) => (
            <Table.Tr key={p.id}>
              <Table.Td>{p.provider}</Table.Td>
              <Table.Td>{p.model}</Table.Td>
              <Table.Td ta="right">${p.input_per_mtok}</Table.Td>
              <Table.Td ta="right">${p.output_per_mtok}</Table.Td>
              <Table.Td ta="right">${p.cache_write_per_mtok}</Table.Td>
              <Table.Td ta="right">${p.cache_read_per_mtok}</Table.Td>
              <Table.Td>{formatDateTime(p.effective_from)}</Table.Td>
              <Table.Td>
                <Button size="xs" variant="light" onClick={() => open(p)}>
                  {t('templates.edit')}
                </Button>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      <Modal opened={opened} onClose={() => setOpened(false)} title={t('aiConfig.priceTitle')}>
        <form
          onSubmit={form.onSubmit((values) => {
            save.mutate(
              {
                provider: values.provider,
                model: values.model,
                input_per_mtok: values.input_per_mtok,
                output_per_mtok: values.output_per_mtok,
                cache_write_per_mtok: values.cache_write_per_mtok,
                cache_read_per_mtok: values.cache_read_per_mtok,
              },
              {
                onSuccess: () => {
                  notifySuccess(t('aiConfig.priceSaved'));
                  setOpened(false);
                },
              },
            );
          })}
        >
          <Stack>
            <ErrorAlert error={save.error} />
            <SimpleGrid cols={2}>
              <TextInput label={t('aiConfig.provider')} {...form.getInputProps('provider')} />
              <TextInput label={t('aiConfig.model')} {...form.getInputProps('model')} />
              <NumberInput
                label={t('aiConfig.input')}
                min={0}
                decimalScale={4}
                prefix="$"
                {...form.getInputProps('input_per_mtok')}
              />
              <NumberInput
                label={t('aiConfig.output')}
                min={0}
                decimalScale={4}
                prefix="$"
                {...form.getInputProps('output_per_mtok')}
              />
              <NumberInput
                label={t('aiConfig.cacheWrite')}
                min={0}
                decimalScale={4}
                prefix="$"
                {...form.getInputProps('cache_write_per_mtok')}
              />
              <NumberInput
                label={t('aiConfig.cacheRead')}
                min={0}
                decimalScale={4}
                prefix="$"
                {...form.getInputProps('cache_read_per_mtok')}
              />
            </SimpleGrid>
            <Text size="xs" c="dimmed">
              {t('aiConfig.priceEffective')}
            </Text>
            <Group justify="flex-end">
              <Button type="submit" loading={save.isPending}>
                {t('actions.save')}
              </Button>
            </Group>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
};
