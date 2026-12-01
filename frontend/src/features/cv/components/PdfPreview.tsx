import { Center, Loader, Paper } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { Suspense } from 'react';
import { PdfViewer } from '@/shared/files/PdfViewer';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { fetchPreview, type DraftKind } from '../api';

interface PdfPreviewProps {
  kind: DraftKind;
  templateKey: string | null;
  content?: unknown;
  version: string;
}

const Waiting = () => (
  <Paper withBorder p="xl">
    <Center>
      <Loader />
    </Center>
  </Paper>
);

export const PdfPreview = ({ kind, templateKey, content, version }: PdfPreviewProps) => {
  const preview = useQuery({
    queryKey: ['cv', 'preview', kind, templateKey, version],
    queryFn: () => fetchPreview(kind, templateKey, content),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });
  if (preview.error) return <ErrorAlert error={preview.error} />;
  if (!preview.data) return <Waiting />;
  return (
    <Suspense fallback={<Waiting />}>
      <PdfViewer blob={preview.data} />
    </Suspense>
  );
};
