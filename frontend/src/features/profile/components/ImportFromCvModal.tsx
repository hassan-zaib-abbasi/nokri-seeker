import { Alert, Button, Group, Loader, Modal, Radio, Stack, Text } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconSparkles, IconUpload } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useDocuments } from '@/features/documents/api';
import { UploadModal } from '@/features/documents/components/UploadModal';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useExtract } from '../api';

export const ImportFromCvModal = ({
  opened,
  onClose,
}: {
  opened: boolean;
  onClose: () => void;
}) => {
  const { t } = useTranslation('profile');
  const cvs = useDocuments({ kind: 'cv', page_size: 50 });
  const extract = useExtract();
  const [picked, setPicked] = useState<string | null>(null);
  const [uploadOpened, upload] = useDisclosure();
  const selected = picked ?? cvs.data?.items[0]?.id ?? null;

  const run = () => {
    extract.mutate(selected, { onSuccess: onClose });
  };

  return (
    <>
      <Modal opened={opened && !uploadOpened} onClose={onClose} title={t('import.title')} size="lg">
        <Stack>
          <Text size="sm" c="dimmed">
            {t('import.body')}
          </Text>
          <ErrorAlert error={extract.error} />
          {cvs.data?.items.length === 0 && <Alert variant="light">{t('import.noCv')}</Alert>}
          <Radio.Group value={selected} onChange={setPicked}>
            <Stack gap="xs">
              {cvs.data?.items.map((doc) => (
                <Radio
                  key={doc.id}
                  value={doc.id}
                  label={`${doc.name}.${doc.extension} · v${doc.version}`}
                  description={formatDateTime(doc.updated_at)}
                />
              ))}
            </Stack>
          </Radio.Group>
          {extract.isPending && (
            <Group gap="sm">
              <Loader size="sm" />
              <Text size="sm">{t('import.working')}</Text>
            </Group>
          )}
          <Group justify="space-between">
            <Button variant="subtle" leftSection={<IconUpload size={16} />} onClick={upload.open}>
              {t('import.uploadNew')}
            </Button>
            <Button
              leftSection={<IconSparkles size={16} />}
              disabled={!selected}
              loading={extract.isPending}
              onClick={run}
            >
              {t('import.extract')}
            </Button>
          </Group>
        </Stack>
      </Modal>
      <UploadModal
        opened={uploadOpened}
        onClose={upload.close}
        defaultKind="cv"
        onUploaded={(doc) => {
          setPicked(doc.id);
        }}
      />
    </>
  );
};
