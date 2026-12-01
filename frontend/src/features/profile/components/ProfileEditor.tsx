import { Alert, Button, Group, Stack } from '@mantine/core';
import { IconDeviceFloppy, IconSparkles } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifySuccess } from '@/shared/ui/notify';
import { useDiscardDraft, useSaveProfile, type ProfileContent } from '../api';
import { toApi, useProfileForm } from '../form';
import { BasicsSection } from './BasicsSection';
import { ExperienceSection } from './ExperienceSection';
import { EducationSection, ExtrasSection, ProjectsSection } from './MoreSections';
import { SkillsSection } from './SkillsSection';

interface ProfileEditorProps {
  initial: ProfileContent;
  draftDocumentId: string | null;
}

export const ProfileEditor = ({ initial, draftDocumentId }: ProfileEditorProps) => {
  const { t } = useTranslation('profile');
  const form = useProfileForm(initial);
  const save = useSaveProfile();
  const discard = useDiscardDraft();

  return (
    <form
      onSubmit={form.onSubmit((values) => {
        save.mutate(
          { content: toApi(values), source_document_id: draftDocumentId },
          { onSuccess: () => notifySuccess(t('saved')) },
        );
      })}
    >
      <Stack>
        {draftDocumentId && (
          <Alert
            color="amber"
            variant="light"
            icon={<IconSparkles size={18} />}
            title={t('draft.title')}
          >
            <Group justify="space-between">
              {t('draft.body')}
              <Button
                size="xs"
                variant="subtle"
                color="gray"
                loading={discard.isPending}
                onClick={() => discard.mutate()}
              >
                {t('draft.discard')}
              </Button>
            </Group>
          </Alert>
        )}
        <ErrorAlert error={save.error} />
        <BasicsSection form={form} />
        <SkillsSection form={form} />
        <ExperienceSection form={form} />
        <EducationSection form={form} />
        <ProjectsSection form={form} />
        <ExtrasSection form={form} />
        <Group justify="flex-end" pos="sticky" bottom={16}>
          <Button
            type="submit"
            size="md"
            leftSection={<IconDeviceFloppy size={18} />}
            loading={save.isPending}
          >
            {draftDocumentId ? t('actions.approve') : t('actions.save')}
          </Button>
        </Group>
      </Stack>
    </form>
  );
};
