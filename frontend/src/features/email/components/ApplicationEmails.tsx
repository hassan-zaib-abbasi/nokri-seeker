import { ActionIcon, Anchor, Badge, Button, Group, Menu, Stack, Text } from '@mantine/core';
import {
  IconChevronDown,
  IconInbox,
  IconMail,
  IconMailOpened,
  IconPencil,
  IconSparkles,
  IconTrash,
} from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { Link } from 'react-router';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { notifyError, notifySuccess } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import {
  useAccount,
  useCheckReplies,
  useCreateMessage,
  useDeleteMessage,
  useDraftWithAI,
  useMessages,
  type EmailMessage,
} from '../api';
import { EmailComposer } from './EmailComposer';

const STATUS_COLORS: Record<EmailMessage['status'], string> = {
  draft: 'gray',
  sent: 'blue',
  failed: 'red',
  received: 'green',
};

interface ApplicationEmailsProps {
  applicationId: string;
  defaultAttachments: string[];
}

export const ApplicationEmails = ({
  applicationId,
  defaultAttachments,
}: ApplicationEmailsProps) => {
  const { t } = useTranslation('email');
  const errorMessage = useErrorMessage();
  const account = useAccount();
  const messages = useMessages(applicationId);
  const create = useCreateMessage();
  const draft = useDraftWithAI();
  const remove = useDeleteMessage();
  const check = useCheckReplies();
  const ai = useFeature('ai');
  const [openId, setOpenId] = useState<string | null>(null);
  const items = messages.data ?? [];
  const open = items.find((m) => m.id === openId);
  const hasSent = items.some((m) => m.status === 'sent');
  const lastRecipient = items.find((m) => m.direction === 'out' && m.to.length)?.to[0];

  if (!account.data) {
    return (
      <Text size="sm" c="dimmed">
        {t('drawer.noAccount')}{' '}
        <Anchor component={Link} to={`${paths.connections}?tab=email`} size="sm">
          {t('drawer.connect')}
        </Anchor>
      </Text>
    );
  }

  const aiDraft = (kind: 'application' | 'follow_up') =>
    draft.mutate(
      { application_id: applicationId, kind, recipient: lastRecipient },
      { onSuccess: (m) => setOpenId(m.id), onError: (e) => notifyError(errorMessage(e)) },
    );

  return (
    <Stack gap="xs">
      <Group gap="xs">
        <Menu position="bottom-start">
          <Menu.Target>
            <Button
              size="xs"
              variant="light"
              loading={draft.isPending || create.isPending}
              leftSection={<IconMail size={14} />}
              rightSection={<IconChevronDown size={12} />}
            >
              {t('drawer.newEmail')}
            </Button>
          </Menu.Target>
          <Menu.Dropdown>
            {ai && (
              <>
                <Menu.Item
                  leftSection={<IconSparkles size={14} />}
                  onClick={() => aiDraft('application')}
                >
                  {t('drawer.aiApplication')}
                </Menu.Item>
                <Menu.Item
                  leftSection={<IconSparkles size={14} />}
                  disabled={!hasSent}
                  onClick={() => aiDraft('follow_up')}
                >
                  {t('drawer.aiFollowUp')}
                </Menu.Item>
              </>
            )}
            <Menu.Item
              leftSection={<IconPencil size={14} />}
              onClick={() =>
                create.mutate(
                  {
                    application_id: applicationId,
                    kind: 'application',
                    to: lastRecipient ? [lastRecipient] : [],
                    subject: '',
                    body: '',
                    attachment_ids: defaultAttachments,
                  },
                  { onSuccess: (m) => setOpenId(m.id) },
                )
              }
            >
              {t('drawer.blank')}
            </Menu.Item>
          </Menu.Dropdown>
        </Menu>
        <Button
          size="xs"
          variant="subtle"
          leftSection={<IconInbox size={14} />}
          loading={check.isPending}
          disabled={!hasSent || !account.data.imap_enabled}
          onClick={() =>
            check.mutate(applicationId, {
              onSuccess: (r) =>
                notifySuccess(
                  r.new_replies
                    ? t('drawer.replies', { count: r.new_replies })
                    : t('drawer.noReplies'),
                ),
              onError: (e) => notifyError(errorMessage(e)),
            })
          }
        >
          {t('drawer.checkReplies')}
        </Button>
      </Group>
      {items.map((m) => (
        <Group key={m.id} justify="space-between" wrap="nowrap" gap="xs">
          <Group
            gap={8}
            wrap="nowrap"
            style={{ minWidth: 0, cursor: 'pointer' }}
            onClick={() => setOpenId(m.id)}
          >
            {m.direction === 'in' ? <IconMailOpened size={16} /> : <IconMail size={16} />}
            <div style={{ minWidth: 0 }}>
              <Text size="sm" fw={500} lineClamp={1}>
                {m.subject || t('composer.noSubject')}
              </Text>
              <Text size="xs" c="dimmed" lineClamp={1}>
                {m.direction === 'in' ? m.from_address : m.to.map((r) => r.email).join(', ')} ·{' '}
                {formatDateTime(m.sent_at ?? m.received_at ?? m.updated_at)}
              </Text>
            </div>
          </Group>
          <Group gap={4} wrap="nowrap" style={{ flexShrink: 0 }}>
            <Badge size="xs" color={STATUS_COLORS[m.status]} variant="light">
              {t(`statuses.${m.status}`)}
            </Badge>
            {m.status !== 'sent' && m.status !== 'received' && (
              <ActionIcon
                size="sm"
                variant="subtle"
                color="red"
                aria-label={t('drawer.delete')}
                onClick={() => remove.mutate(m.id)}
              >
                <IconTrash size={14} />
              </ActionIcon>
            )}
          </Group>
        </Group>
      ))}
      {items.length === 0 && (
        <Text size="xs" c="dimmed">
          {t('drawer.empty')}
        </Text>
      )}
      {open && <EmailComposer key={open.id} message={open} onClose={() => setOpenId(null)} />}
    </Stack>
  );
};
