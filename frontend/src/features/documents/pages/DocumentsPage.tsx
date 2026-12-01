import {
  Badge,
  Button,
  Group,
  Pagination,
  Paper,
  SegmentedControl,
  Stack,
  Table,
  Text,
  TextInput,
  ThemeIcon,
} from '@mantine/core';
import { useDebouncedValue, useDisclosure } from '@mantine/hooks';
import { IconFileText, IconSearch, IconUpload } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { formatBytes } from '@/shared/files/download';
import { formatDateTime } from '@/shared/lib/format';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { DOCUMENT_KINDS, useDocuments, type DocumentItem, type DocumentKind } from '../api';
import { DocumentMenu } from '../components/DocumentMenu';
import { UploadModal } from '../components/UploadModal';

const ALL = 'all';

const DocumentsPage = () => {
  const { t } = useTranslation('documents');
  const navigate = useNavigate();
  const [uploadOpened, uploadModal] = useDisclosure();
  const [versionOf, setVersionOf] = useState<DocumentItem | undefined>();
  const [kind, setKind] = useState<string>(ALL);
  const [search, setSearch] = useState('');
  const [debounced] = useDebouncedValue(search, 300);
  const [page, setPage] = useState(1);
  const documents = useDocuments({
    page,
    kind: kind === ALL ? undefined : (kind as DocumentKind),
    search: debounced || undefined,
  });
  const totalPages = documents.data
    ? Math.ceil(documents.data.total / documents.data.page_size)
    : 0;

  const openUpload = (target?: DocumentItem) => {
    setVersionOf(target);
    uploadModal.open();
  };

  return (
    <Stack>
      <PageHeader
        title={t('title')}
        description={t('subtitle')}
        actions={
          <Button leftSection={<IconUpload size={16} />} onClick={() => openUpload()}>
            {t('upload.title')}
          </Button>
        }
      />
      <Group justify="space-between">
        <SegmentedControl
          value={kind}
          onChange={(value) => {
            setKind(value);
            setPage(1);
          }}
          data={[
            { value: ALL, label: t('kinds.all') },
            ...DOCUMENT_KINDS.map((value) => ({ value, label: t(`kinds.${value}`) })),
          ]}
        />
        <TextInput
          placeholder={t('search')}
          leftSection={<IconSearch size={16} />}
          value={search}
          onChange={(e) => {
            setSearch(e.currentTarget.value);
            setPage(1);
          }}
          w={260}
        />
      </Group>
      <ErrorAlert error={documents.error} />
      <Paper withBorder>
        <Table.ScrollContainer minWidth={720}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('fields.name')}</Table.Th>
                <Table.Th>{t('fields.kind')}</Table.Th>
                <Table.Th>{t('fields.version')}</Table.Th>
                <Table.Th>{t('fields.size')}</Table.Th>
                <Table.Th>{t('fields.updated')}</Table.Th>
                <Table.Th w={48} />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {documents.data?.items.map((doc) => (
                <Table.Tr
                  key={doc.id}
                  style={{ cursor: 'pointer' }}
                  onClick={() => void navigate(paths.document(doc.id))}
                >
                  <Table.Td>
                    <Group gap="sm" wrap="nowrap">
                      <ThemeIcon variant="light" size="md">
                        <IconFileText size={16} />
                      </ThemeIcon>
                      <div>
                        <Text fw={500} size="sm">
                          {doc.name}
                        </Text>
                        <Text size="xs" c="dimmed">
                          .{doc.extension} · {t(`sources.${doc.source}`)}
                        </Text>
                      </div>
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    <Badge variant="light">{t(`kinds.${doc.kind}`)}</Badge>
                  </Table.Td>
                  <Table.Td>v{doc.version}</Table.Td>
                  <Table.Td>{formatBytes(doc.size)}</Table.Td>
                  <Table.Td>{formatDateTime(doc.updated_at)}</Table.Td>
                  <Table.Td>
                    <DocumentMenu doc={doc} onNewVersion={() => openUpload(doc)} />
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        {documents.data?.items.length === 0 && (
          <Stack align="center" p="xl" gap="xs">
            <Text fw={500}>{t('empty.title')}</Text>
            <Text c="dimmed" size="sm">
              {t('empty.body')}
            </Text>
            <Button mt="sm" leftSection={<IconUpload size={16} />} onClick={() => openUpload()}>
              {t('upload.title')}
            </Button>
          </Stack>
        )}
      </Paper>
      {totalPages > 1 && (
        <Group justify="flex-end">
          <Pagination value={page} onChange={setPage} total={totalPages} />
        </Group>
      )}
      <UploadModal
        key={versionOf?.id ?? 'new'}
        opened={uploadOpened}
        onClose={uploadModal.close}
        versionOf={versionOf}
      />
    </Stack>
  );
};

export default DocumentsPage;
