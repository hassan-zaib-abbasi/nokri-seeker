import { Center, Code, Loader, ScrollArea, Text } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { DocxViewer } from './DocxViewer';
import { fetchBlob } from './download';
import { PdfViewer } from './PdfViewer';

interface FileViewerProps {
  url: string;
  extension: string;
  params?: object;
}

const TextViewer = ({ blob }: { blob: Blob }) => {
  const text = useQuery({
    queryKey: ['blob-text', blob.size, blob.type],
    queryFn: () => blob.text(),
  });
  return (
    <ScrollArea.Autosize mah="75vh">
      <Code block>{text.data ?? ''}</Code>
    </ScrollArea.Autosize>
  );
};

export const FileViewer = ({ url, extension, params }: FileViewerProps) => {
  const { t } = useTranslation('documents');
  const file = useQuery({
    queryKey: ['file-blob', url, params],
    queryFn: () => fetchBlob(url, params),
    staleTime: Infinity,
  });

  if (file.isLoading) {
    return (
      <Center p="xl">
        <Loader />
      </Center>
    );
  }
  if (!file.data) return <ErrorAlert error={file.error} />;
  if (extension === 'pdf') return <PdfViewer blob={file.data} />;
  if (extension === 'docx') return <DocxViewer blob={file.data} />;
  if (['txt', 'md', 'html'].includes(extension)) return <TextViewer blob={file.data} />;
  return <Text c="dimmed">{t('viewer.unsupported')}</Text>;
};
