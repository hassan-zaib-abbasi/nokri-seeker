import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';
import { ActionIcon, Center, Group, Loader, Paper, Stack, Text } from '@mantine/core';
import { useElementSize } from '@mantine/hooks';
import { IconZoomIn, IconZoomOut } from '@tabler/icons-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Document, Page, pdfjs } from 'react-pdf';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

const ZOOM_STEP = 0.15;
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 2.5;

export const PdfViewer = ({ blob }: { blob: Blob }) => {
  const { t } = useTranslation('documents');
  const { ref, width } = useElementSize();
  const [pages, setPages] = useState(0);
  const [zoom, setZoom] = useState(1);
  const file = useMemo(() => blob, [blob]);

  return (
    <Stack gap="xs" ref={ref}>
      <Group justify="space-between">
        <Text size="sm" c="dimmed">
          {pages ? t('viewer.pages', { count: pages }) : ''}
        </Text>
        <Group gap={4}>
          <ActionIcon
            variant="subtle"
            aria-label={t('viewer.zoomOut')}
            onClick={() => {
              setZoom((z) => Math.max(ZOOM_MIN, z - ZOOM_STEP));
            }}
          >
            <IconZoomOut size={18} />
          </ActionIcon>
          <Text size="sm" w={48} ta="center">
            {Math.round(zoom * 100)}%
          </Text>
          <ActionIcon
            variant="subtle"
            aria-label={t('viewer.zoomIn')}
            onClick={() => {
              setZoom((z) => Math.min(ZOOM_MAX, z + ZOOM_STEP));
            }}
          >
            <IconZoomIn size={18} />
          </ActionIcon>
        </Group>
      </Group>
      <Document
        file={file}
        onLoadSuccess={(doc) => {
          setPages(doc.numPages);
        }}
        loading={
          <Center p="xl">
            <Loader />
          </Center>
        }
        error={<Text c="red">{t('viewer.loadFailed')}</Text>}
      >
        <Stack align="center" gap="md">
          {Array.from({ length: pages }, (_, index) => (
            <Paper key={index} shadow="xs" withBorder style={{ overflow: 'hidden' }}>
              <Page pageNumber={index + 1} width={Math.max(width - 24, 200) * zoom} />
            </Paper>
          ))}
        </Stack>
      </Document>
    </Stack>
  );
};
