import { Button, Group, MultiSelect, NumberInput, SimpleGrid, Stack, Text } from '@mantine/core';
import { useForm } from '@mantine/form';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import type { QuotaLimits } from './api';

interface QuotaFormProps {
  initial: QuotaLimits;
  features: string[];
  saving: boolean;
  onSave: (limits: QuotaLimits) => void;
  extraActions?: React.ReactNode;
}

const toNumberOrNull = (value: number | string | null) =>
  value === '' || value === null || Number(value) === 0 ? null : Number(value);

export const QuotaForm = ({ initial, features, saving, onSave, extraActions }: QuotaFormProps) => {
  const { t } = useTranslation('admin');
  const form = useForm<QuotaLimits>({ initialValues: initial });
  const { setValues } = form;
  useEffect(() => {
    setValues(initial);
  }, [initial, setValues]);

  const submit = form.onSubmit((values) => {
    onSave({
      ...values,
      daily_tokens: toNumberOrNull(values.daily_tokens),
      monthly_tokens: toNumberOrNull(values.monthly_tokens),
      daily_cost_usd: toNumberOrNull(values.daily_cost_usd),
      monthly_cost_usd: toNumberOrNull(values.monthly_cost_usd),
    });
  });

  return (
    <form onSubmit={submit}>
      <Stack>
        <SimpleGrid cols={{ base: 1, sm: 2 }}>
          <NumberInput
            label={t('quotas.dailyTokens')}
            min={0}
            thousandSeparator=","
            {...form.getInputProps('daily_tokens')}
          />
          <NumberInput
            label={t('quotas.monthlyTokens')}
            min={0}
            thousandSeparator=","
            {...form.getInputProps('monthly_tokens')}
          />
          <NumberInput
            label={t('quotas.dailyCost')}
            min={0}
            decimalScale={2}
            prefix="$"
            {...form.getInputProps('daily_cost_usd')}
          />
          <NumberInput
            label={t('quotas.monthlyCost')}
            min={0}
            decimalScale={2}
            prefix="$"
            {...form.getInputProps('monthly_cost_usd')}
          />
          <NumberInput
            label={t('quotas.warnRatio')}
            min={0.05}
            max={1}
            step={0.05}
            decimalScale={2}
            {...form.getInputProps('warn_ratio')}
          />
          <MultiSelect
            label={t('quotas.disabledFeatures')}
            data={features}
            searchable
            clearable
            {...form.getInputProps('disabled_features')}
          />
        </SimpleGrid>
        <Text size="xs" c="dimmed">
          {t('quotas.unlimitedHint')}
        </Text>
        <Group justify="flex-end">
          {extraActions}
          <Button type="submit" loading={saving}>
            {t('actions.save')}
          </Button>
        </Group>
      </Stack>
    </form>
  );
};
