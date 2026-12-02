import { Stack, Tabs } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { useFeature } from '@/shared/auth/entitlements';
import { useSearchParams } from 'react-router';
import { PageHeader } from '@/shared/ui/PageHeader';
import type { JobTarget } from '../api';
import { AtsPanel } from '../components/AtsPanel';
import { BuildPanel } from '../components/BuildPanel';
import { DraftsPanel } from '../components/DraftsPanel';
import { GeneratePanel } from '../components/GeneratePanel';

const TABS = ['build', 'ats', 'tailor', 'cover', 'drafts'] as const;
const AI_TABS: readonly string[] = ['tailor', 'cover'];

const CVStudioPage = () => {
  const { t } = useTranslation('cv');
  const [params, setParams] = useSearchParams();
  const ai = useFeature('ai');
  const tabs = TABS.filter((x) => ai || !AI_TABS.includes(x));
  const tab = tabs.find((x) => x === params.get('tab')) ?? 'build';
  const initial: JobTarget = {
    job_id: params.get('job') ?? undefined,
    application_id: params.get('application') ?? undefined,
  };

  return (
    <Stack>
      <PageHeader title={t('title')} description={t('subtitle')} />
      <Tabs
        value={tab}
        onChange={(value) => {
          const next = new URLSearchParams(params);
          next.set('tab', value ?? 'build');
          setParams(next, { replace: true });
        }}
        keepMounted={false}
      >
        <Tabs.List mb="md">
          {tabs.map((x) => (
            <Tabs.Tab key={x} value={x}>
              {t(`tabs.${x}`)}
            </Tabs.Tab>
          ))}
        </Tabs.List>
        <Tabs.Panel value="build">
          <BuildPanel />
        </Tabs.Panel>
        <Tabs.Panel value="ats">
          <AtsPanel initial={initial} documentId={params.get('document')} />
        </Tabs.Panel>
        {ai && (
          <Tabs.Panel value="tailor">
            <GeneratePanel kind="cv" initial={initial} />
          </Tabs.Panel>
        )}
        {ai && (
          <Tabs.Panel value="cover">
            <GeneratePanel kind="cover_letter" initial={initial} />
          </Tabs.Panel>
        )}
        <Tabs.Panel value="drafts">
          <DraftsPanel />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
};

export default CVStudioPage;
