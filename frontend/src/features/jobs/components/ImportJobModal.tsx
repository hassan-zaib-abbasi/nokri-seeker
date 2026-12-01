import {
  Alert,
  Button,
  FileInput,
  Group,
  Modal,
  Stack,
  Tabs,
  Text,
  Textarea,
  TextInput,
} from '@mantine/core';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { useNavigate } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useImportFile, useImportText } from '../api';

export const ImportJobModal = ({ opened, onClose }: { opened: boolean; onClose: () => void }) => {
  const { t } = useTranslation('jobs');
  const navigate = useNavigate();
  const importText = useImportText();
  const importFile = useImportFile();
  const ai = useFeature('ai');
  const [text, setText] = useState('');
  const [url, setUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);

  return (
    <Modal opened={opened} onClose={onClose} title={t('import.title')} size="lg">
      <Tabs defaultValue={ai ? 'text' : 'file'}>
        <Tabs.List mb="md">
          {ai && <Tabs.Tab value="text">{t('import.paste')}</Tabs.Tab>}
          <Tabs.Tab value="file">{t('import.file')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="text">
          <Stack>
            <Text size="sm" c="dimmed">
              {t('import.pasteHint')}
            </Text>
            <ErrorAlert error={importText.error} />
            <TextInput
              label={t('import.url')}
              placeholder="https://www.linkedin.com/jobs/view/..."
              value={url}
              onChange={(e) => setUrl(e.currentTarget.value)}
            />
            <Textarea
              label={t('import.text')}
              autosize
              minRows={8}
              maxRows={18}
              value={text}
              onChange={(e) => setText(e.currentTarget.value)}
            />
            <Group justify="flex-end">
              <Button
                loading={importText.isPending}
                disabled={text.trim().length < 40}
                onClick={() =>
                  importText.mutate(
                    { text, url: url.trim() || null },
                    {
                      onSuccess: (job) => {
                        notifySuccess(t('import.done'));
                        onClose();
                        void navigate(paths.job(job.id));
                      },
                    },
                  )
                }
              >
                {t('import.parse')}
              </Button>
            </Group>
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="file">
          <Stack>
            <Text size="sm" c="dimmed">
              {t('import.fileHint')}
            </Text>
            <ErrorAlert error={importFile.error} />
            {importFile.data && (
              <Alert color={importFile.data.errors.length ? 'amber' : 'green'} variant="light">
                {t('import.fileDone', {
                  count: importFile.data.imported,
                  errors: importFile.data.errors.length,
                })}
              </Alert>
            )}
            <FileInput
              label={t('import.chooseFile')}
              accept=".csv,.json"
              value={file}
              onChange={setFile}
            />
            <Group justify="flex-end">
              <Button
                loading={importFile.isPending}
                disabled={!file}
                onClick={() => file && importFile.mutate(file)}
              >
                {t('import.upload')}
              </Button>
            </Group>
          </Stack>
        </Tabs.Panel>
      </Tabs>
    </Modal>
  );
};
