import {
  Alert,
  Button,
  Checkbox,
  Group,
  List,
  Modal,
  MultiSelect,
  SimpleGrid,
  Stack,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { IconAlertTriangle, IconSend } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useDocuments } from '@/features/documents';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useSendMessage, useUpdateMessage, type EmailMessage } from '../api';

interface EmailComposerProps {
  message: EmailMessage;
  onClose: () => void;
}

export const EmailComposer = ({ message, onClose }: EmailComposerProps) => {
  const { t } = useTranslation('email');
  const documents = useDocuments({ page_size: 100 });
  const update = useUpdateMessage();
  const send = useSendMessage();
  const [toName, setToName] = useState(message.to[0]?.name ?? '');
  const [toEmail, setToEmail] = useState(message.to[0]?.email ?? '');
  const [subject, setSubject] = useState(message.subject);
  const [body, setBody] = useState(message.body);
  const [attachments, setAttachments] = useState<string[]>(message.attachment_ids);
  const [confirming, setConfirming] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const editable = message.status === 'draft' || message.status === 'failed';
  const docOptions = (documents.data?.items ?? [])
    .filter((d) => d.kind === 'cv' || d.kind === 'cover_letter')
    .map((d) => ({ value: d.id, label: `${d.name}.${d.extension}` }));
  const attachmentNames = attachments.map(
    (id) => docOptions.find((o) => o.value === id)?.label ?? id,
  );
  const validEmail = /^\S+@\S+\.\S+$/.test(toEmail);

  const persist = () =>
    update.mutateAsync({
      id: message.id,
      to: validEmail ? [{ name: toName, email: toEmail }] : [],
      subject,
      body,
      attachment_ids: attachments,
    });

  const doSend = async () => {
    await persist();
    const sent = await send.mutateAsync(message.id);
    if (sent.status === 'sent') {
      notifySuccess(t('composer.sent', { to: toEmail }));
      onClose();
    } else {
      setConfirming(false);
    }
  };

  if (!editable) {
    return (
      <Modal opened onClose={onClose} size="lg" title={message.subject || t('composer.noSubject')}>
        <Stack gap="xs">
          <Text size="sm" c="dimmed">
            {message.direction === 'in'
              ? t('composer.from', {
                  name: message.from_name || message.from_address,
                  email: message.from_address,
                })
              : t('composer.to', { email: message.to.map((r) => r.email).join(', ') })}
          </Text>
          <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
            {message.body}
          </Text>
        </Stack>
      </Modal>
    );
  }

  return (
    <Modal opened onClose={onClose} size="xl" title={t(`kinds.${message.kind}`)}>
      {!confirming ? (
        <Stack>
          {message.status === 'failed' && (
            <Alert color="red" variant="light" icon={<IconAlertTriangle size={18} />}>
              {t('composer.failed', { error: message.error })}
            </Alert>
          )}
          {message.issues.length > 0 && (
            <Alert
              color="yellow"
              variant="light"
              icon={<IconAlertTriangle size={18} />}
              title={t('composer.issues')}
            >
              <List size="sm">
                {message.issues.map((i, n) => (
                  <List.Item key={n}>{i.message}</List.Item>
                ))}
              </List>
            </Alert>
          )}
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <TextInput
              label={t('composer.toName')}
              value={toName}
              onChange={(e) => setToName(e.currentTarget.value)}
            />
            <TextInput
              label={t('composer.toEmail')}
              withAsterisk
              value={toEmail}
              error={toEmail && !validEmail ? t('validation.email') : undefined}
              onChange={(e) => setToEmail(e.currentTarget.value)}
            />
          </SimpleGrid>
          <TextInput
            label={t('composer.subject')}
            value={subject}
            onChange={(e) => setSubject(e.currentTarget.value)}
          />
          <Textarea
            label={t('composer.body')}
            description={t('composer.signatureNote')}
            autosize
            minRows={8}
            value={body}
            onChange={(e) => setBody(e.currentTarget.value)}
          />
          <MultiSelect
            label={t('composer.attachments')}
            data={docOptions}
            value={attachments}
            onChange={setAttachments}
            maxValues={5}
            searchable
            placeholder={t('composer.attachmentsPlaceholder')}
          />
          <ErrorAlert error={update.error ?? send.error} />
          <Group justify="flex-end">
            <Button
              variant="light"
              loading={update.isPending}
              onClick={() => void persist().then(() => notifySuccess(t('composer.saved')))}
            >
              {t('composer.saveDraft')}
            </Button>
            <Button
              leftSection={<IconSend size={16} />}
              disabled={!validEmail || !subject.trim() || !body.trim()}
              onClick={() => {
                setAgreed(false);
                setConfirming(true);
              }}
            >
              {t('composer.review')}
            </Button>
          </Group>
        </Stack>
      ) : (
        <Stack>
          <Text fw={600}>{t('composer.confirmTitle')}</Text>
          <List size="sm" spacing={4}>
            <List.Item>{t('composer.confirmTo', { email: toEmail })}</List.Item>
            <List.Item>{t('composer.confirmSubject', { subject })}</List.Item>
            <List.Item>
              {attachmentNames.length
                ? t('composer.confirmAttachments', { names: attachmentNames.join(', ') })
                : t('composer.confirmNoAttachments')}
            </List.Item>
          </List>
          <Checkbox
            label={t('composer.consent')}
            checked={agreed}
            onChange={(e) => setAgreed(e.currentTarget.checked)}
          />
          <ErrorAlert error={update.error ?? send.error} />
          <Group justify="flex-end">
            <Button variant="subtle" onClick={() => setConfirming(false)}>
              {t('composer.back')}
            </Button>
            <Button
              leftSection={<IconSend size={16} />}
              disabled={!agreed}
              loading={send.isPending || update.isPending}
              onClick={() => void doSend()}
            >
              {t('composer.send')}
            </Button>
          </Group>
        </Stack>
      )}
    </Modal>
  );
};
