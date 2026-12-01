import { Button, Grid, Group, Select, Stack, Text } from '@mantine/core';
import { IconFileTypeDocx, IconFileTypePdf } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useBuild, useTemplates, type FileFormat } from '../api';
import { PdfPreview } from './PdfPreview';

export const BuildPanel = () => {
  const { t } = useTranslation('cv');
  const templates = useTemplates();
  const build = useBuild();
  const cvTemplates = (templates.data ?? []).filter((x) => x.kind === 'cv');
  const [templateKey, setTemplateKey] = useState<string | null>(null);
  const selected =
    templateKey ?? cvTemplates.find((x) => x.is_default)?.key ?? cvTemplates[0]?.key ?? null;

  const save = (format: FileFormat) =>
    build.mutate(
      { template_key: selected, format },
      { onSuccess: (doc) => notifySuccess(t('build.saved', { name: doc.name })) },
    );

  return (
    <Grid>
      <Grid.Col span={{ base: 12, md: 4 }}>
        <Stack>
          <Text size="sm" c="dimmed">
            {t('build.hint')}
          </Text>
          <Select
            label={t('template')}
            data={cvTemplates.map((x) => ({ value: x.key, label: x.name }))}
            value={selected}
            onChange={setTemplateKey}
            allowDeselect={false}
            description={cvTemplates.find((x) => x.key === selected)?.description}
          />
          <ErrorAlert error={build.error} />
          <Group grow>
            <Button
              leftSection={<IconFileTypePdf size={16} />}
              loading={build.isPending}
              onClick={() => save('pdf')}
            >
              {t('build.savePdf')}
            </Button>
            <Button
              variant="light"
              leftSection={<IconFileTypeDocx size={16} />}
              loading={build.isPending}
              onClick={() => save('docx')}
            >
              {t('build.saveDocx')}
            </Button>
          </Group>
          <Text size="xs" c="dimmed">
            {t('build.profileNote')} <Link to={paths.profile}>{t('build.editProfile')}</Link>
          </Text>
        </Stack>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 8 }}>
        {selected && <PdfPreview kind="cv" templateKey={selected} version="profile" />}
      </Grid.Col>
    </Grid>
  );
};
