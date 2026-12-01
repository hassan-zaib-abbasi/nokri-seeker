import {
  Badge,
  Button,
  Checkbox,
  Group,
  Modal,
  NumberInput,
  Paper,
  SimpleGrid,
  Stack,
  Switch,
  Table,
  TagsInput,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { useForm } from '@mantine/form';
import { IconPlus } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { PlanView } from '@/shared/auth/entitlements';
import { formatNumber } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useAdminPlans, useFeatureCatalog, useSavePlan, type PlanInput } from './api';

const EMPTY: PlanInput = {
  name: '',
  description: '',
  price: 0,
  duration_days: 30,
  features: [],
  daily_tokens: null,
  monthly_tokens: null,
  daily_cost_usd: null,
  monthly_cost_usd: null,
  highlights: [],
  is_default: false,
  active: true,
  sort_order: 10,
};

const withoutMeta = (plan: PlanView): PlanInput => {
  const input: Partial<PlanView> = { ...plan };
  delete input.key;
  delete input.currency;
  delete input.updated_at;
  return input as PlanInput;
};

const toNullable = (v: string | number) => (v === '' ? null : Number(v));

const PlanForm = ({ plan, onClose }: { plan: PlanView | null; onClose: () => void }) => {
  const { t } = useTranslation('admin');
  const catalog = useFeatureCatalog();
  const save = useSavePlan();
  const isNew = plan === null;
  const [key, setKey] = useState(plan?.key ?? '');
  const form = useForm<PlanInput>({
    initialValues: plan ? withoutMeta(plan) : EMPTY,
    validate: { name: (v) => (v.trim() ? null : t('billing.required')) },
  });
  const validKey = /^[a-z0-9_-]{2,40}$/.test(key);
  return (
    <Modal opened onClose={onClose} size="lg" title={isNew ? t('billing.newPlan') : plan.name}>
      <form
        onSubmit={form.onSubmit((values) =>
          save.mutate(
            { key, isNew, plan: values },
            {
              onSuccess: () => {
                notifySuccess(t('billing.planSaved'));
                onClose();
              },
            },
          ),
        )}
      >
        <Stack>
          <SimpleGrid cols={2}>
            <TextInput
              label={t('billing.planKey')}
              description={t('billing.planKeyHint')}
              value={key}
              disabled={!isNew}
              error={isNew && key && !validKey ? t('billing.planKeyInvalid') : undefined}
              onChange={(e) => setKey(e.currentTarget.value.toLowerCase())}
            />
            <TextInput label={t('billing.planName')} withAsterisk {...form.getInputProps('name')} />
          </SimpleGrid>
          <Textarea
            label={t('billing.description')}
            autosize
            minRows={2}
            {...form.getInputProps('description')}
          />
          <SimpleGrid cols={3}>
            <NumberInput label={t('billing.price')} min={0} {...form.getInputProps('price')} />
            <NumberInput
              label={t('billing.durationDays')}
              description={t('billing.durationDaysHint')}
              min={0}
              {...form.getInputProps('duration_days')}
            />
            <NumberInput label={t('billing.sortOrder')} {...form.getInputProps('sort_order')} />
          </SimpleGrid>
          <Checkbox.Group
            label={t('billing.features')}
            value={form.values.features}
            onChange={(v) => form.setFieldValue('features', v)}
          >
            <Stack gap={6} mt="xs">
              {catalog.data?.map((f) => (
                <Checkbox key={f.key} value={f.key} label={f.name} description={f.description} />
              ))}
            </Stack>
          </Checkbox.Group>
          <SimpleGrid cols={2}>
            <NumberInput
              label={t('billing.dailyTokens')}
              description={t('billing.blankUnlimited')}
              min={0}
              thousandSeparator=","
              value={form.values.daily_tokens ?? ''}
              onChange={(v) => form.setFieldValue('daily_tokens', toNullable(v))}
            />
            <NumberInput
              label={t('billing.monthlyTokens')}
              description={t('billing.blankUnlimited')}
              min={0}
              thousandSeparator=","
              value={form.values.monthly_tokens ?? ''}
              onChange={(v) => form.setFieldValue('monthly_tokens', toNullable(v))}
            />
            <NumberInput
              label={t('billing.dailyCost')}
              description={t('billing.blankUnlimited')}
              min={0}
              decimalScale={2}
              value={form.values.daily_cost_usd ?? ''}
              onChange={(v) => form.setFieldValue('daily_cost_usd', toNullable(v))}
            />
            <NumberInput
              label={t('billing.monthlyCost')}
              description={t('billing.blankUnlimited')}
              min={0}
              decimalScale={2}
              value={form.values.monthly_cost_usd ?? ''}
              onChange={(v) => form.setFieldValue('monthly_cost_usd', toNullable(v))}
            />
          </SimpleGrid>
          <TagsInput
            label={t('billing.highlights')}
            description={t('billing.highlightsHint')}
            {...form.getInputProps('highlights')}
          />
          <Group>
            <Switch
              label={t('billing.active')}
              {...form.getInputProps('active', { type: 'checkbox' })}
            />
            <Switch
              label={t('billing.isDefault')}
              description={t('billing.isDefaultHint')}
              {...form.getInputProps('is_default', { type: 'checkbox' })}
            />
          </Group>
          <ErrorAlert error={save.error} />
          <Group justify="flex-end">
            <Button type="submit" loading={save.isPending} disabled={isNew && !validKey}>
              {t('actions.save')}
            </Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  );
};

export const PlansPanel = () => {
  const { t } = useTranslation('admin');
  const plans = useAdminPlans();
  const catalog = useFeatureCatalog();
  const [editing, setEditing] = useState<PlanView | 'new' | null>(null);
  const name = (key: string) => catalog.data?.find((f) => f.key === key)?.name ?? key;
  const limit = (v: number | null) => (v === null ? '∞' : formatNumber(v));
  return (
    <Stack>
      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={16} />} onClick={() => setEditing('new')}>
          {t('billing.newPlan')}
        </Button>
      </Group>
      <ErrorAlert error={plans.error} />
      <Paper withBorder>
        <Table.ScrollContainer minWidth={860}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('billing.planName')}</Table.Th>
                <Table.Th>{t('billing.price')}</Table.Th>
                <Table.Th>{t('billing.features')}</Table.Th>
                <Table.Th>{t('billing.tokensDayMonth')}</Table.Th>
                <Table.Th>{t('billing.status')}</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {plans.data?.map((p) => (
                <Table.Tr key={p.key} style={{ cursor: 'pointer' }} onClick={() => setEditing(p)}>
                  <Table.Td>
                    <Text fw={500} size="sm">
                      {p.name}
                    </Text>
                    <Text size="xs" c="dimmed">
                      {p.key}
                    </Text>
                  </Table.Td>
                  <Table.Td>
                    {p.currency} {new Intl.NumberFormat().format(p.price)}
                    <Text size="xs" c="dimmed">
                      {p.duration_days
                        ? t('billing.days', { count: p.duration_days })
                        : t('billing.noExpiry')}
                    </Text>
                  </Table.Td>
                  <Table.Td>
                    <Group gap={4}>
                      {p.features.map((f) => (
                        <Badge key={f} size="xs" variant="light">
                          {name(f)}
                        </Badge>
                      ))}
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    {limit(p.daily_tokens)} / {limit(p.monthly_tokens)}
                  </Table.Td>
                  <Table.Td>
                    <Group gap={4}>
                      {p.is_default && <Badge size="xs">{t('billing.default')}</Badge>}
                      <Badge size="xs" variant="outline" color={p.active ? 'green' : 'gray'}>
                        {p.active ? t('billing.active') : t('billing.inactive')}
                      </Badge>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Paper>
      {editing && (
        <PlanForm
          key={editing === 'new' ? 'new' : editing.key}
          plan={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </Stack>
  );
};
