import { Button, Paper, Stack, Tabs, Text, ThemeIcon, Title } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconFileUpload, IconSparkles } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { PageHeader } from '@/shared/ui/PageHeader';
import { emptyPreferences, emptyProfile, useDraft, usePreferences, useProfile } from '../api';
import { CompletenessCard } from '../components/CompletenessCard';
import { HistoryPanel } from '../components/HistoryPanel';
import { ImportFromCvModal } from '../components/ImportFromCvModal';
import { PreferencesForm } from '../components/PreferencesForm';
import { ProfileEditor } from '../components/ProfileEditor';

const Onboarding = ({ onImport, onManual }: { onImport: () => void; onManual: () => void }) => {
  const { t } = useTranslation('profile');
  const ai = useFeature('ai');
  return (
    <Paper withBorder p="xl">
      <Stack align="center" ta="center" maw={520} mx="auto">
        <ThemeIcon size={56} radius="xl" variant="light">
          <IconFileUpload size={28} />
        </ThemeIcon>
        <Title order={3}>{t('onboarding.title')}</Title>
        <Text c="dimmed">{t('onboarding.body')}</Text>
        {ai && (
          <Button leftSection={<IconSparkles size={16} />} onClick={onImport}>
            {t('onboarding.import')}
          </Button>
        )}
        <Button variant={ai ? 'subtle' : 'filled'} onClick={onManual}>
          {t('onboarding.manual')}
        </Button>
      </Stack>
    </Paper>
  );
};

const ProfilePage = () => {
  const { t } = useTranslation('profile');
  const profile = useProfile();
  const draft = useDraft();
  const preferences = usePreferences();
  const [importOpened, importModal] = useDisclosure();
  const ai = useFeature('ai');
  const [manual, manualMode] = useDisclosure();

  if (profile.isLoading || draft.isLoading || preferences.isLoading) return <FullPageLoader />;

  const editing = draft.data?.content ?? profile.data?.content ?? (manual ? emptyProfile() : null);
  const editorKey = draft.data
    ? `draft-${draft.data.source_document_id}`
    : `v-${profile.data?.version ?? 0}`;

  return (
    <Stack>
      <PageHeader
        title={t('title')}
        description={t('subtitle')}
        actions={
          ai && (
            <Button
              variant="light"
              leftSection={<IconSparkles size={16} />}
              onClick={importModal.open}
            >
              {t('actions.importCv')}
            </Button>
          )
        }
      />
      <CompletenessCard />
      <Tabs defaultValue="profile">
        <Tabs.List mb="md">
          <Tabs.Tab value="profile">{t('tabs.profile')}</Tabs.Tab>
          <Tabs.Tab value="preferences">{t('tabs.preferences')}</Tabs.Tab>
          <Tabs.Tab value="history">{t('tabs.history')}</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="profile">
          {editing ? (
            <ProfileEditor
              key={editorKey}
              initial={editing}
              draftDocumentId={draft.data?.source_document_id ?? null}
            />
          ) : (
            <Onboarding onImport={importModal.open} onManual={manualMode.open} />
          )}
        </Tabs.Panel>
        <Tabs.Panel value="preferences">
          <PreferencesForm
            key={JSON.stringify(preferences.data)}
            initial={preferences.data ?? emptyPreferences()}
          />
        </Tabs.Panel>
        <Tabs.Panel value="history">
          <HistoryPanel />
        </Tabs.Panel>
      </Tabs>
      <ImportFromCvModal opened={importOpened} onClose={importModal.close} />
    </Stack>
  );
};

export default ProfilePage;
