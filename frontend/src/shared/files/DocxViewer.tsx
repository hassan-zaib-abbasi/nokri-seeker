import { Paper, Text } from '@mantine/core';
import { renderAsync } from 'docx-preview';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

export const DocxViewer = ({ blob }: { blob: Blob }) => {
  const { t } = useTranslation('documents');
  const container = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const target = container.current;
    if (!target) return;
    target.innerHTML = '';
    renderAsync(blob, target, undefined, { inWrapper: true, ignoreLastRenderedPageBreak: true })
      .then(() => {
        setFailed(false);
      })
      .catch(() => {
        setFailed(true);
      });
  }, [blob]);

  return (
    <Paper withBorder style={{ overflow: 'auto', maxHeight: '75vh' }}>
      {failed && (
        <Text c="red" p="md">
          {t('viewer.loadFailed')}
        </Text>
      )}
      <div ref={container} />
    </Paper>
  );
};
