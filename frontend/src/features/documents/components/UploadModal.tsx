import '@mantine/dropzone/styles.css';
import { Button, Group, Modal, Select, Stack, Text } from '@mantine/core';
import { Dropzone } from '@mantine/dropzone';
import { IconFileUpload, IconUpload, IconX } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatBytes } from '@/shared/files/download';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { DOCUMENT_KINDS, useUpload, type DocumentItem, type DocumentKind } from '../api';

const ACCEPT = {
  'application/pdf': ['.pdf'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'text/plain': ['.txt'],
  'text/markdown': ['.md'],
};

interface UploadModalProps {
  opened: boolean;
  onClose: () => void;
  onUploaded?: (doc: DocumentItem) => void;
  defaultKind?: DocumentKind;
  /** Uploading into an existing group creates a new version. */
  versionOf?: DocumentItem;
}

export const UploadModal = ({
  opened,
  onClose,
  onUploaded,
  defaultKind = 'cv',
  versionOf,
}: UploadModalProps) => {
  const { t } = useTranslation('documents');
  const upload = useUpload();
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState<DocumentKind>(versionOf?.kind ?? defaultKind);

  const close = () => {
    setFile(null);
    upload.reset();
    onClose();
  };

  const submit = () => {
    if (!file) return;
    upload.mutate(
      { file, kind, groupId: versionOf?.group_id },
      {
        onSuccess: (doc) => {
          notifySuccess(t('upload.done'));
          onUploaded?.(doc);
          close();
        },
      },
    );
  };

  return (
    <Modal
      opened={opened}
      onClose={close}
      title={versionOf ? t('upload.newVersionOf', { name: versionOf.name }) : t('upload.title')}
    >
      <Stack>
        <ErrorAlert error={upload.error} />
        <Dropzone
          onDrop={(files) => {
            setFile(files[0] ?? null);
          }}
          accept={ACCEPT}
          multiple={false}
          radius="md"
        >
          <Group justify="center" gap="md" mih={120} style={{ pointerEvents: 'none' }}>
            <Dropzone.Accept>
              <IconUpload size={36} />
            </Dropzone.Accept>
            <Dropzone.Reject>
              <IconX size={36} />
            </Dropzone.Reject>
            <Dropzone.Idle>
              <IconFileUpload size={36} />
            </Dropzone.Idle>
            <div>
              <Text fw={500}>{file ? file.name : t('upload.drop')}</Text>
              <Text size="sm" c="dimmed">
                {file ? formatBytes(file.size) : t('upload.hint')}
              </Text>
            </div>
          </Group>
        </Dropzone>
        {!versionOf && (
          <Select
            label={t('fields.kind')}
            data={DOCUMENT_KINDS.map((value) => ({ value, label: t(`kinds.${value}`) }))}
            value={kind}
            allowDeselect={false}
            onChange={(value) => {
              if (value) setKind(value);
            }}
          />
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={close}>
            {t('actions.cancel')}
          </Button>
          <Button onClick={submit} disabled={!file} loading={upload.isPending}>
            {t('upload.submit')}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
};
