import { Badge, Button, Group, Modal, Paper, Stack, Table, Text } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconEye, IconPlus, IconUpload } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { FileViewer } from '@/shared/files/FileViewer';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { PageHeader } from '@/shared/ui/PageHeader';
import { templatePreviewUrl, useTemplates, type DocumentTemplate } from '../templates/api';
import { TemplateEditor } from '../templates/TemplateEditor';
import { UploadDocxTemplateModal } from '../templates/UploadDocxTemplateModal';

const TemplatesPage = () => {
  const { t } = useTranslation('admin');
  const templates = useTemplates();
  const [editing, setEditing] = useState<string | null>(null);
  const [editorOpened, editor] = useDisclosure();
  const [uploadOpened, uploadModal] = useDisclosure();
  const [previewing, setPreviewing] = useState<DocumentTemplate | null>(null);

  const openEditor = (id: string | null) => {
    setEditing(id);
    editor.open();
  };

  return (
    <Stack>
      <PageHeader
        title={t('templates.title')}
        description={t('templates.subtitle')}
        actions={
          <>
            <Button
              variant="light"
              leftSection={<IconUpload size={16} />}
              onClick={uploadModal.open}
            >
              {t('templates.uploadDocx')}
            </Button>
            <Button leftSection={<IconPlus size={16} />} onClick={() => openEditor(null)}>
              {t('templates.new')}
            </Button>
          </>
        }
      />
      <ErrorAlert error={templates.error} />
      <Paper withBorder>
        <Table.ScrollContainer minWidth={760}>
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>{t('templates.name')}</Table.Th>
                <Table.Th>{t('templates.kind')}</Table.Th>
                <Table.Th>{t('templates.engine')}</Table.Th>
                <Table.Th>{t('fields.updatedAt')}</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {templates.data?.map((template) => (
                <Table.Tr key={template.id}>
                  <Table.Td>
                    <Group gap="xs">
                      <Text fw={500} size="sm">
                        {template.name}
                      </Text>
                      {template.is_default && <Badge size="xs">{t('templates.default')}</Badge>}
                      {!template.active && (
                        <Badge size="xs" color="gray">
                          {t('templates.inactive')}
                        </Badge>
                      )}
                    </Group>
                    <Text size="xs" c="dimmed">
                      {template.key} · v{template.version}
                    </Text>
                  </Table.Td>
                  <Table.Td>{t(`templates.kinds.${template.kind}`)}</Table.Td>
                  <Table.Td>
                    <Badge variant="outline">{template.engine}</Badge>
                  </Table.Td>
                  <Table.Td>{formatDateTime(template.updated_at)}</Table.Td>
                  <Table.Td>
                    <Group gap="xs" justify="flex-end">
                      <Button
                        size="xs"
                        variant="subtle"
                        leftSection={<IconEye size={14} />}
                        onClick={() => {
                          setPreviewing(template);
                        }}
                      >
                        {t('templates.preview')}
                      </Button>
                      <Button size="xs" variant="light" onClick={() => openEditor(template.id)}>
                        {t('templates.edit')}
                      </Button>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Paper>
      <TemplateEditor templateId={editing} opened={editorOpened} onClose={editor.close} />
      <UploadDocxTemplateModal opened={uploadOpened} onClose={uploadModal.close} />
      <Modal
        opened={Boolean(previewing)}
        onClose={() => {
          setPreviewing(null);
        }}
        title={previewing?.name}
        size="xl"
      >
        {previewing && (
          <FileViewer
            key={`${previewing.id}-${previewing.version}`}
            url={templatePreviewUrl(previewing.id)}
            params={{ format: 'pdf', v: previewing.version }}
            extension="pdf"
          />
        )}
      </Modal>
    </Stack>
  );
};

export default TemplatesPage;
