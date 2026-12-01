import {
  Alert,
  Button,
  Code,
  Group,
  Modal,
  Paper,
  Radio,
  Stack,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { Dropzone } from '@mantine/dropzone';
import { IconInfoCircle, IconPhoto, IconUpload } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { PlanView } from '@/shared/auth/entitlements';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { usePaymentInfo, useRequestUpgrade } from '../api';
import { formatPrice } from '../format';

const ACCEPT = { 'image/png': [], 'image/jpeg': [], 'image/webp': [], 'application/pdf': [] };

export const UpgradeModal = ({ plan, onClose }: { plan: PlanView; onClose: () => void }) => {
  const { t } = useTranslation('billing');
  const info = usePaymentInfo();
  const submit = useRequestUpgrade();
  const [method, setMethod] = useState<string | null>(null);
  const [reference, setReference] = useState('');
  const [note, setNote] = useState('');
  const [proof, setProof] = useState<File | null>(null);
  const chosen = info.data?.methods.find((m) => m.name === method);
  const ready = Boolean(method && reference.trim().length >= 3 && proof);

  return (
    <Modal opened onClose={onClose} size="lg" title={t('upgrade.title', { plan: plan.name })}>
      <Stack>
        <Paper withBorder p="sm">
          <Group justify="space-between">
            <Text fw={600}>{plan.name}</Text>
            <Text fw={700}>{formatPrice(plan, t('free'))}</Text>
          </Group>
          <Text size="xs" c="dimmed">
            {plan.duration_days ? t('perDays', { count: plan.duration_days }) : t('forever')}
          </Text>
        </Paper>
        {info.data && (
          <Alert variant="light" icon={<IconInfoCircle size={18} />}>
            {info.data.instructions}
          </Alert>
        )}
        <Radio.Group label={t('upgrade.method')} value={method} onChange={setMethod} withAsterisk>
          <Stack gap="xs" mt="xs">
            {info.data?.methods.map((m) => (
              <Radio key={m.name} value={m.name} label={m.name} />
            ))}
          </Stack>
        </Radio.Group>
        {chosen && (
          <Code block style={{ whiteSpace: 'pre-wrap' }}>
            {chosen.details}
          </Code>
        )}
        <TextInput
          label={t('upgrade.reference')}
          description={t('upgrade.referenceHint')}
          withAsterisk
          value={reference}
          onChange={(e) => setReference(e.currentTarget.value)}
        />
        <Dropzone
          onDrop={(files) => setProof(files[0] ?? null)}
          accept={ACCEPT}
          maxFiles={1}
          maxSize={5 * 1024 * 1024}
        >
          <Group justify="center" gap="sm" mih={90} style={{ pointerEvents: 'none' }}>
            <Dropzone.Accept>
              <IconUpload size={32} />
            </Dropzone.Accept>
            <Dropzone.Idle>
              <IconPhoto size={32} />
            </Dropzone.Idle>
            <div>
              <Text size="sm" fw={500}>
                {proof ? proof.name : t('upgrade.drop')}
              </Text>
              <Text size="xs" c="dimmed">
                {t('upgrade.dropHint')}
              </Text>
            </div>
          </Group>
        </Dropzone>
        <Textarea
          label={t('upgrade.note')}
          autosize
          minRows={2}
          value={note}
          onChange={(e) => setNote(e.currentTarget.value)}
        />
        <ErrorAlert error={submit.error} />
        <Group justify="flex-end">
          <Button variant="subtle" onClick={onClose}>
            {t('upgrade.cancel')}
          </Button>
          <Button
            disabled={!ready}
            loading={submit.isPending}
            onClick={() => {
              if (!method || !proof) return;
              submit.mutate(
                {
                  plan_key: plan.key,
                  payment_method: method,
                  transaction_ref: reference,
                  note,
                  proof,
                },
                {
                  onSuccess: () => {
                    notifySuccess(t('upgrade.sent'));
                    onClose();
                  },
                },
              );
            }}
          >
            {t('upgrade.submit')}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
};
