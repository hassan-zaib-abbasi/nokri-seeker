import {
  Anchor,
  Badge,
  Breadcrumbs,
  Button,
  Group,
  Paper,
  Stack,
  Table,
  Tabs,
  Text,
  Title,
} from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconDownload } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useParams } from 'react-router';
import { downloadFile, formatBytes } from '@/shared/files/download';
import { FileViewer } from '@/shared/files/FileViewer';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifyError } from '@/shared/ui/notify';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { documentContentUrl, useDocument, useParsed, useVersions } from '../api';
import { DocumentMenu } from '../components/DocumentMenu';
import { UploadModal } from '../components/UploadModal';

const DocumentPage = () => {
  const { documentId = '' } = useParams();
  const { t } = useTranslation('documents');
  const navigate = useNavigate();
  const errorMessage = useErrorMessage();
  const [tab, setTab] = useState<string | null>('preview');
  const [uploadOpened, uploadModal] = useDisclosure();
  const doc = useDocument(documentId);
  const versions = useVersions(documentId, tab === 'versions');
  const parsed = useParsed(documentId, tab === 'content');

  if (doc.isLoading) return <FullPageLoader />;
  if (!doc.data) return <ErrorAlert error={doc.error} />;
  const current = doc.data;

  return (
    <Stack>
      <Breadcrumbs>
        <Anchor component={Link} to={paths.documents}>
          {t('title')}
        </Anchor>
        <Text>{current.name}</Text>
      </Breadcrumbs>
      <Group justify="space-between">
        <Group gap="sm">
          <Title order={3}>{current.name}</Title>
          <Badge variant="light">{t(`kinds.${current.kind}`)}</Badge>
          <Badge variant="outline">v{current.version}</Badge>
        </Group>
        <Group gap="xs">
          <Button
            variant="light"
            leftSection={<IconDownload size={16} />}
            onClick={() => {
              downloadFile(documentContentUrl(current.id), `${current.name}.${current.extension}`, {
                download: true,
              }).catch((error: unknown) => notifyError(errorMessage(error)));
            }}
          >
            {t('actions.download')}
          </Button>
          <DocumentMenu
            doc={current}
            conversionTargets={current.conversion_targets}
            onNewVersion={uploadModal.open}
            onDeleted={() => void navigate(paths.documents)}
          />
        </Group>
      </Group>
      <Text size="sm" c="dimmed">
        .{current.extension} · {formatBytes(current.size)}
        {current.pages ? ` · ${t('viewer.pages', { count: current.pages })}` : ''} ·{' '}
        {formatDateTime(current.created_at)}
      </Text>
      <Tabs value={tab} onChange={setTab}>
        <Tabs.List>
          <Tabs.Tab value="preview">{t('tabs.preview')}</Tabs.Tab>
          <Tabs.Tab value="content">{t('tabs.content')}</Tabs.Tab>
          <Tabs.Tab value="versions">{t('tabs.versions')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="preview" pt="md">
          <FileViewer url={documentContentUrl(current.id)} extension={current.extension} />
        </Tabs.Panel>
        <Tabs.Panel value="content" pt="md">
          <ErrorAlert error={parsed.error} />
          <Stack gap="sm">
            {parsed.data?.ocr_used && <Badge color="amber">{t('content.ocr')}</Badge>}
            {parsed.data?.sections.map((section, index) => (
              <Paper key={index} withBorder p="md">
                {section.heading && (
                  <Text fw={600} mb={4}>
                    {section.heading}
                  </Text>
                )}
                <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
                  {section.content}
                </Text>
              </Paper>
            ))}
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="versions" pt="md">
          <Paper withBorder>
            <Table verticalSpacing="sm">
              <Table.Tbody>
                {versions.data?.map((version) => (
                  <Table.Tr key={version.id}>
                    <Table.Td>
                      <Badge variant={version.is_latest ? 'filled' : 'outline'}>
                        v{version.version}
                      </Badge>
                    </Table.Td>
                    <Table.Td>
                      {version.name}.{version.extension}
                    </Table.Td>
                    <Table.Td>{formatBytes(version.size)}</Table.Td>
                    <Table.Td>{formatDateTime(version.created_at)}</Table.Td>
                    <Table.Td>
                      {version.id !== current.id && (
                        <Anchor component={Link} to={paths.document(version.id)} size="sm">
                          {t('actions.open')}
                        </Anchor>
                      )}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Paper>
        </Tabs.Panel>
      </Tabs>
      <UploadModal
        opened={uploadOpened}
        onClose={uploadModal.close}
        versionOf={current}
        onUploaded={(created) => void navigate(paths.document(created.id))}
      />
    </Stack>
  );
};

export default DocumentPage;
