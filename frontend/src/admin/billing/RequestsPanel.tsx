import {
  Badge,
  Button,
  Center,
  Group,
  Image,
  Loader,
  Modal,
  NumberInput,
  Paper,
  SegmentedControl,
  SimpleGrid,
  Stack,
  Table,
  Text,
  Textarea,
} from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { PlanRequest } from '@/shared/auth/entitlements';
import { fetchBlob } from '@/shared/files/download';
import { PdfViewer } from '@/shared/files/PdfViewer';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useDecide, usePlanRequests, type RequestFilter } from './api';

const STATUS_COLORS: Record<PlanRequest['status'], string> = {
  pending: 'yellow',
  approved: 'green',
  rejected: 'red',
  cancelled: 'gray',
};

const Proof = ({ request }: { request: PlanRequest }) => {
  const proof = useQuery({
    queryKey: ['admin', 'billing', 'proof', request.id],
    queryFn: () => fetchBlob(`/admin/billing/requests/${request.id}/proof`),
    staleTime: Infinity,
  });
  const url = useMemo(() => (proof.data ? URL.createObjectURL(proof.data) : null), [proof.data]);
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  if (proof.error) return <ErrorAlert error={proof.error} />;
  if (!proof.data || !url)
    return (
      <Center p="xl">
        <Loader />
      </Center>
    );
  return request.proof_mime === 'application/pdf' ? (
    <PdfViewer blob={proof.data} />
  ) : (
    <Image src={url} alt={request.proof_name} radius="sm" fit="contain" mah={520} />
  );
};

const ReviewModal = ({ request, onClose }: { request: PlanRequest; onClose: () => void }) => {
  const { t } = useTranslation('admin');
  const decide = useDecide();
  const [note, setNote] = useState('');
  const [days, setDays] = useState<number>(request.duration_days);
  const pending = request.status === 'pending';
  const act = (approve: boolean) =>
    decide.mutate(
      { id: request.id, approve, note, durationDays: approve ? days : undefined },
      {
        onSuccess: () => {
          notifySuccess(approve ? t('billing.approved') : t('billing.rejected'));
          onClose();
        },
      },
    );
  return (
    <Modal opened onClose={onClose} size="xl" title={t('billing.review')}>
      <SimpleGrid cols={{ base: 1, md: 2 }}>
        <Proof request={request} />
        <Stack gap="xs">
          <Text size="sm">
            <b>{t('billing.user')}:</b> {request.user_email ?? request.user_id}
          </Text>
          <Text size="sm">
            <b>{t('billing.plan')}:</b> {request.plan_name}
          </Text>
          <Text size="sm">
            <b>{t('billing.amount')}:</b> {request.currency}{' '}
            {new Intl.NumberFormat().format(request.amount)}
          </Text>
          <Text size="sm">
            <b>{t('billing.method')}:</b> {request.payment_method}
          </Text>
          <Text size="sm">
            <b>{t('billing.reference')}:</b> {request.transaction_ref}
          </Text>
          <Text size="sm">
            <b>{t('billing.sent')}:</b> {formatDateTime(request.created_at)}
          </Text>
          {request.note && (
            <Text size="sm">
              <b>{t('billing.userNote')}:</b> {request.note}
            </Text>
          )}
          {!pending && (
            <Text size="sm">
              <b>{t('billing.decision')}:</b> {t(`billing.statuses.${request.status}`)}
              {request.admin_note ? ` - ${request.admin_note}` : ''}
              {request.decided_by ? ` (${request.decided_by})` : ''}
            </Text>
          )}
          {pending && (
            <>
              <NumberInput
                label={t('billing.duration')}
                description={t('billing.durationHint')}
                min={0}
                value={days}
                onChange={(v) => setDays(Number(v) || 0)}
              />
              <Textarea
                label={t('billing.note')}
                description={t('billing.noteHint')}
                autosize
                minRows={2}
                value={note}
                onChange={(e) => setNote(e.currentTarget.value)}
              />
              <ErrorAlert error={decide.error} />
              <Group justify="flex-end" mt="sm">
                <Button
                  variant="light"
                  color="red"
                  disabled={!note.trim()}
                  loading={decide.isPending && !decide.variables.approve}
                  onClick={() => act(false)}
                >
                  {t('billing.reject')}
                </Button>
                <Button
                  color="green"
                  loading={decide.isPending && decide.variables.approve}
                  onClick={() => act(true)}
                >
                  {t('billing.approve')}
                </Button>
              </Group>
            </>
          )}
        </Stack>
      </SimpleGrid>
    </Modal>
  );
};

export const RequestsPanel = () => {
  const { t } = useTranslation('admin');
  const [status, setStatus] = useState<RequestFilter>('pending');
  const requests = usePlanRequests(status);
  const [open, setOpen] = useState<PlanRequest | null>(null);
  const items = requests.data ?? [];
  return (
    <Stack>
      <SegmentedControl
        w="fit-content"
        value={status}
        onChange={setStatus}
        data={(['pending', 'approved', 'rejected', 'all'] as const).map((s) => ({
          value: s,
          label: t(`billing.filters.${s}`),
        }))}
      />
      <ErrorAlert error={requests.error} />
      <Paper withBorder>
        <Table.ScrollContainer minWidth={820}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('billing.sent')}</Table.Th>
                <Table.Th>{t('billing.user')}</Table.Th>
                <Table.Th>{t('billing.plan')}</Table.Th>
                <Table.Th>{t('billing.amount')}</Table.Th>
                <Table.Th>{t('billing.method')}</Table.Th>
                <Table.Th>{t('billing.status')}</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {items.map((r) => (
                <Table.Tr key={r.id}>
                  <Table.Td>{formatDateTime(r.created_at)}</Table.Td>
                  <Table.Td>{r.user_email ?? r.user_id}</Table.Td>
                  <Table.Td>{r.plan_name}</Table.Td>
                  <Table.Td>
                    {r.currency} {new Intl.NumberFormat().format(r.amount)}
                  </Table.Td>
                  <Table.Td>
                    <Text size="sm">{r.payment_method}</Text>
                    <Text size="xs" c="dimmed">
                      {r.transaction_ref}
                    </Text>
                  </Table.Td>
                  <Table.Td>
                    <Badge color={STATUS_COLORS[r.status]} variant="light">
                      {t(`billing.statuses.${r.status}`)}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    <Button size="xs" variant="light" onClick={() => setOpen(r)}>
                      {r.status === 'pending' ? t('billing.review') : t('billing.view')}
                    </Button>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {items.length === 0 && (
          <Text c="dimmed" ta="center" p="lg" size="sm">
            {t('billing.noRequests')}
          </Text>
        )}
      </Paper>
      {open && <ReviewModal key={open.id} request={open} onClose={() => setOpen(null)} />}
    </Stack>
  );
};
