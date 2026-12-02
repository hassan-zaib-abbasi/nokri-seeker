import {
  Anchor,
  Badge,
  Button,
  Divider,
  Drawer,
  Group,
  Select,
  Stack,
  Text,
  Textarea,
  TextInput,
  Timeline,
  Title,
} from '@mantine/core';
import { DateTimePicker } from '@mantine/dates';
import { modals } from '@mantine/modals';
import { IconBell, IconExternalLink, IconNotes, IconTrash } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { Link } from 'react-router';
import { formatDateTime } from '@/shared/lib/format';
import { CVActions } from '@/features/cv';
import { ApplicationEmails } from '@/features/email';
import { paths } from '@/shared/routing/paths';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifySuccess } from '@/shared/ui/notify';
import {
  STATUSES,
  useAddNote,
  useAddReminder,
  useApplication,
  useDeleteApplication,
  useReminders,
  useSetApplicationCv,
  useSetStatus,
  useUpdateReminder,
} from '../api';
import { useCvOptions } from './useCvNames';

interface ApplicationDrawerProps {
  applicationId: string | null;
  onClose: () => void;
}

export const ApplicationDrawer = ({ applicationId, onClose }: ApplicationDrawerProps) => {
  const { t } = useTranslation('applications');
  const application = useApplication(applicationId);
  const reminders = useReminders(applicationId ?? undefined);
  const setStatus = useSetStatus();
  const addNote = useAddNote();
  const addReminder = useAddReminder();
  const updateReminder = useUpdateReminder();
  const remove = useDeleteApplication();
  const setCv = useSetApplicationCv();
  const cvs = useCvOptions();
  const studio = useFeature('cv_studio');
  const email = useFeature('email');
  const [note, setNote] = useState('');
  const [reminderTitle, setReminderTitle] = useState('');
  const [reminderAt, setReminderAt] = useState<string | null>(null);
  const [reminderKind, setReminderKind] = useState<'interview' | 'custom'>('interview');
  const data = application.data;

  const confirmDelete = () => {
    if (!data) return;
    modals.openConfirmModal({
      title: t('drawer.deleteTitle'),
      children: t('drawer.deleteBody', { title: data.job.title }),
      labels: { confirm: t('actions.delete'), cancel: t('actions.cancel') },
      confirmProps: { color: 'red' },
      onConfirm: () => remove.mutate(data.id, { onSuccess: onClose }),
    });
  };

  return (
    <Drawer
      opened={Boolean(applicationId)}
      onClose={onClose}
      position="right"
      size="lg"
      title={t('drawer.title')}
    >
      {!data ? (
        <FullPageLoader />
      ) : (
        <Stack>
          <div>
            <Title order={4}>{data.job.title}</Title>
            <Text c="dimmed">
              {data.job.company}
              {data.job.location ? ` · ${data.job.location}` : ''}
            </Text>
            <Group gap="xs" mt="xs">
              {data.job.url && (
                <Anchor href={data.job.url} target="_blank" rel="noopener noreferrer" size="sm">
                  <IconExternalLink size={14} /> {t('drawer.posting')}
                </Anchor>
              )}
              {data.job_id && (
                <Anchor component={Link} to={paths.job(data.job_id)} size="sm">
                  {t('drawer.jobDetails')}
                </Anchor>
              )}
              {data.match_score !== null && (
                <Badge variant="outline">{t('card.match', { score: data.match_score })}</Badge>
              )}
            </Group>
          </div>
          <Group>
            {studio && <CVActions applicationId={data.id} jobId={data.job_id} size="xs" />}
            {data.cover_letter_document_id && (
              <Anchor component={Link} to={paths.document(data.cover_letter_document_id)} size="sm">
                {t('drawer.coverLetter')}
              </Anchor>
            )}
          </Group>
          <Group align="flex-end" wrap="nowrap">
            <Select
              style={{ flex: 1 }}
              label={t('drawer.cvUsed')}
              placeholder={t('drawer.cvUnknown')}
              data={cvs.options}
              value={data.cv_document_id}
              searchable
              allowDeselect={false}
              nothingFoundMessage={t('drawer.noCvs')}
              onChange={(value) =>
                value &&
                setCv.mutate(
                  { id: data.id, cvDocumentId: value },
                  { onSuccess: () => notifySuccess(t('drawer.cvSaved')) },
                )
              }
            />
            {data.cv_document_id && (
              <Button component={Link} to={paths.document(data.cv_document_id)} variant="default">
                {t('drawer.openCv')}
              </Button>
            )}
          </Group>
          <Select
            label={t('drawer.status')}
            data={STATUSES.map((s) => ({ value: s, label: t(`statuses.${s}`) }))}
            value={data.status}
            allowDeselect={false}
            onChange={(value) => value && setStatus.mutate({ id: data.id, status: value })}
          />
          <Divider label={t('drawer.reminders')} labelPosition="left" />
          {reminders.data?.map((r) => (
            <Group key={r.id} justify="space-between">
              <div>
                <Text size="sm" fw={500}>
                  <IconBell size={14} /> {r.title}
                </Text>
                <Text size="xs" c="dimmed">
                  {t(`reminderKinds.${r.kind}`)} · {formatDateTime(r.due_at)}
                </Text>
              </div>
              <Group gap={4}>
                <Button
                  size="xs"
                  variant="light"
                  onClick={() => updateReminder.mutate({ id: r.id, status: 'done' })}
                >
                  {t('actions.done')}
                </Button>
                <Button
                  size="xs"
                  variant="subtle"
                  color="gray"
                  onClick={() => updateReminder.mutate({ id: r.id, status: 'dismissed' })}
                >
                  {t('actions.dismiss')}
                </Button>
              </Group>
            </Group>
          ))}
          <Group align="flex-end" gap="xs">
            <Select
              w={130}
              label={t('drawer.kind')}
              value={reminderKind}
              allowDeselect={false}
              data={['interview', 'custom'].map((k) => ({
                value: k,
                label: t(`reminderKinds.${k}`),
              }))}
              onChange={(v) => v && setReminderKind(v as 'interview' | 'custom')}
            />
            <TextInput
              style={{ flex: 1 }}
              label={t('drawer.reminderTitle')}
              value={reminderTitle}
              onChange={(e) => setReminderTitle(e.currentTarget.value)}
            />
            <DateTimePicker
              w={190}
              label={t('drawer.when')}
              value={reminderAt}
              onChange={setReminderAt}
            />
            <Button
              disabled={!reminderTitle.trim() || !reminderAt}
              loading={addReminder.isPending}
              onClick={() => {
                if (!reminderAt) return;
                addReminder.mutate(
                  {
                    applicationId: data.id,
                    kind: reminderKind,
                    title: reminderTitle,
                    due_at: new Date(reminderAt).toISOString(),
                  },
                  {
                    onSuccess: () => {
                      setReminderTitle('');
                      setReminderAt(null);
                      notifySuccess(t('drawer.reminderAdded'));
                    },
                  },
                );
              }}
            >
              {t('actions.add')}
            </Button>
          </Group>
          {email && (
            <>
              <Divider label={t('drawer.emails')} labelPosition="left" />
              <ApplicationEmails
                applicationId={data.id}
                defaultAttachments={[data.cv_document_id, data.cover_letter_document_id].filter(
                  (x): x is string => Boolean(x),
                )}
              />
            </>
          )}
          <Divider label={t('drawer.notes')} labelPosition="left" />
          {data.notes.map((n) => (
            <Text key={n.id} size="sm">
              <IconNotes size={14} /> {n.text}{' '}
              <Text span size="xs" c="dimmed">
                · {formatDateTime(n.created_at)}
              </Text>
            </Text>
          ))}
          <Group align="flex-end" gap="xs">
            <Textarea
              style={{ flex: 1 }}
              autosize
              minRows={1}
              placeholder={t('drawer.notePlaceholder')}
              value={note}
              onChange={(e) => setNote(e.currentTarget.value)}
            />
            <Button
              disabled={!note.trim()}
              loading={addNote.isPending}
              onClick={() =>
                addNote.mutate({ id: data.id, text: note }, { onSuccess: () => setNote('') })
              }
            >
              {t('actions.add')}
            </Button>
          </Group>
          <Divider label={t('drawer.timeline')} labelPosition="left" />
          <Timeline active={data.timeline.length} bulletSize={16} lineWidth={2}>
            {[...data.timeline].reverse().map((event, index) => (
              <Timeline.Item
                key={`${event.at}-${index}`}
                title={
                  event.status
                    ? t(`statuses.${event.status}`)
                    : t(`events.${event.kind}`, event.kind)
                }
              >
                {event.note && <Text size="sm">{event.note}</Text>}
                <Text size="xs" c="dimmed">
                  {formatDateTime(event.at)}
                </Text>
              </Timeline.Item>
            ))}
          </Timeline>
          <Group justify="flex-end">
            <Button
              variant="subtle"
              color="red"
              leftSection={<IconTrash size={16} />}
              onClick={confirmDelete}
            >
              {t('actions.delete')}
            </Button>
          </Group>
        </Stack>
      )}
    </Drawer>
  );
};
