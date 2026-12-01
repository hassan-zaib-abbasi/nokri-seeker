import {
  Anchor,
  Badge,
  Breadcrumbs,
  Button,
  Grid,
  Group,
  List,
  Paper,
  SegmentedControl,
  Select,
  SimpleGrid,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from '@mantine/core';
import { IconDeviceFloppy, IconEye } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router';
import { useFeature } from '@/shared/auth/entitlements';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { FullPageLoader } from '@/shared/ui/FullPageLoader';
import { notifySuccess } from '@/shared/ui/notify';
import {
  useDraft,
  useSaveDraft,
  useTemplates,
  useUpdateDraft,
  type CoverLetterContent,
  type CVContent,
  type Draft,
  type FileFormat,
} from '../api';
import { DiffText } from '../components/DiffText';
import { IssuesPanel } from '../components/IssuesPanel';
import { PdfPreview } from '../components/PdfPreview';
import { RefinePanel } from '../components/RefinePanel';

const Compare = ({
  label,
  before,
  after,
  onChange,
}: {
  label: string;
  before: string;
  after: string;
  onChange: (v: string) => void;
}) => {
  const { t } = useTranslation('cv');
  const [editing, setEditing] = useState(false);
  return (
    <SimpleGrid cols={{ base: 1, md: 2 }} spacing="sm">
      <Paper withBorder p="xs">
        <Text size="xs" c="dimmed" mb={4}>
          {label} · {t('review.original')}
        </Text>
        <DiffText before={before} after={after} side="before" />
      </Paper>
      <Paper withBorder p="xs">
        <Group justify="space-between" mb={4}>
          <Text size="xs" c="dimmed">
            {label} · {t('review.tailored')}
          </Text>
          <Anchor size="xs" component="button" onClick={() => setEditing((x) => !x)}>
            {editing ? t('review.showDiff') : t('review.edit')}
          </Anchor>
        </Group>
        {editing ? (
          <Textarea
            autosize
            minRows={1}
            value={after}
            onChange={(e) => onChange(e.currentTarget.value)}
          />
        ) : (
          <DiffText before={before} after={after} side="after" />
        )}
      </Paper>
    </SimpleGrid>
  );
};

const CVReview = ({
  draft,
  content,
  onChange,
}: {
  draft: Draft;
  content: CVContent;
  onChange: (c: CVContent) => void;
}) => {
  const { t } = useTranslation('cv');
  const base = draft.base as CVContent;
  const baseRoles = new Map(base.experience.map((r) => [r.id, r]));
  const baseSkills = base.skills.flatMap((g) => g.items);
  const tailoredSkills = new Set(content.skills.flatMap((g) => g.items));
  return (
    <Stack>
      <Compare
        label={t('review.headline')}
        before={base.person.headline ?? ''}
        after={content.person.headline ?? ''}
        onChange={(v) => onChange({ ...content, person: { ...content.person, headline: v } })}
      />
      <Compare
        label={t('review.summary')}
        before={base.summary ?? ''}
        after={content.summary ?? ''}
        onChange={(v) => onChange({ ...content, summary: v })}
      />
      {content.experience.map((role, roleIndex) => (
        <Stack key={role.id} gap={6}>
          <Text fw={600} size="sm">
            {role.title} · {role.company}
          </Text>
          <Compare
            label={t('review.bullets')}
            before={(baseRoles.get(role.id)?.bullets ?? []).join('\n')}
            after={role.bullets.join('\n')}
            onChange={(v) => {
              const experience = [...content.experience];
              experience[roleIndex] = { ...role, bullets: v.split('\n') };
              onChange({ ...content, experience });
            }}
          />
        </Stack>
      ))}
      <SimpleGrid cols={{ base: 1, md: 2 }} spacing="sm">
        <Paper withBorder p="xs">
          <Text size="xs" c="dimmed" mb={6}>
            {t('review.skills')} · {t('review.original')}
          </Text>
          <Group gap={4}>
            {baseSkills.map((skill) => (
              <Badge
                key={skill}
                variant="light"
                color={tailoredSkills.has(skill) ? 'gray' : 'red'}
                td={tailoredSkills.has(skill) ? undefined : 'line-through'}
              >
                {skill}
              </Badge>
            ))}
          </Group>
        </Paper>
        <Paper withBorder p="xs">
          <Text size="xs" c="dimmed" mb={6}>
            {t('review.skills')} · {t('review.tailored')}
          </Text>
          <Group gap={4}>
            {[...tailoredSkills].map((skill) => (
              <Badge key={skill} variant="light" color="green">
                {skill}
              </Badge>
            ))}
          </Group>
          <Text size="xs" c="dimmed" mt={6}>
            {t('review.skillsHint')}
          </Text>
        </Paper>
      </SimpleGrid>
    </Stack>
  );
};

const LetterReview = ({
  content,
  onChange,
}: {
  content: CoverLetterContent;
  onChange: (c: CoverLetterContent) => void;
}) => {
  const { t } = useTranslation('cv');
  return (
    <Stack>
      <TextInput
        label={t('review.greeting')}
        value={content.greeting}
        onChange={(e) => onChange({ ...content, greeting: e.currentTarget.value })}
      />
      {content.paragraphs.map((p, i) => (
        <Textarea
          key={i}
          label={t('review.paragraph', { n: i + 1 })}
          autosize
          minRows={2}
          value={p}
          onChange={(e) => {
            const paragraphs = [...content.paragraphs];
            paragraphs[i] = e.currentTarget.value;
            onChange({ ...content, paragraphs });
          }}
        />
      ))}
      <TextInput
        label={t('review.closing')}
        value={content.closing}
        onChange={(e) => onChange({ ...content, closing: e.currentTarget.value })}
      />
    </Stack>
  );
};

const clean = (draft: Draft, content: unknown) => {
  if (draft.kind !== 'cv') return content;
  const cv = content as CVContent;
  return {
    ...cv,
    experience: cv.experience.map((r) => ({
      ...r,
      bullets: r.bullets.map((b) => b.trim()).filter(Boolean),
    })),
  };
};

const DraftPage = () => {
  const { draftId = '' } = useParams();
  const draft = useDraft(draftId);
  if (draft.isLoading) return <FullPageLoader />;
  if (!draft.data) return <ErrorAlert error={draft.error} />;
  return <DraftEditor key={draft.data.id} data={draft.data} />;
};

const DraftEditor = ({ data }: { data: Draft }) => {
  const { t } = useTranslation('cv');
  const templates = useTemplates();
  const update = useUpdateDraft();
  const save = useSaveDraft();
  const ai = useFeature('ai');
  const [content, setContent] = useState<unknown>(data.content);
  const [dirty, setDirty] = useState(false);
  const [view, setView] = useState('review');
  const [templateKey, setTemplateKey] = useState<string | null>(null);
  const [format, setFormat] = useState<FileFormat>('pdf');
  const [savedDoc, setSavedDoc] = useState<{ id: string; name: string } | null>(null);

  const kindTemplates = (templates.data ?? []).filter((x) => x.kind === data.kind);
  const selected =
    templateKey ?? kindTemplates.find((x) => x.is_default)?.key ?? kindTemplates[0]?.key ?? null;
  const change = (next: unknown) => {
    setContent(next);
    setDirty(true);
  };
  const persist = async () => {
    if (!dirty) return;
    await update.mutateAsync({ id: data.id, content: clean(data, content) });
    setDirty(false);
  };

  return (
    <Stack>
      <Breadcrumbs>
        <Anchor component={Link} to={`${paths.cvStudio}?tab=drafts`}>
          {t('title')}
        </Anchor>
        <Text>{t(`kinds.${data.kind}`)}</Text>
      </Breadcrumbs>
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={3}>
            {data.job ? `${data.job.title} · ${data.job.company}` : t(`kinds.${data.kind}`)}
          </Title>
          <Group gap={6} mt={4}>
            <Badge variant="light" color={data.status === 'saved' ? 'green' : 'blue'}>
              {t(`drafts.statuses.${data.status}`)}
            </Badge>
            {(data.round ?? 1) > 1 && (
              <Badge variant="light" color="grape">
                {t('refine.round', { n: data.round })}
              </Badge>
            )}
            {data.parent_id && (
              <Anchor component={Link} to={paths.cvDraft(data.parent_id)} size="xs">
                {t('refine.previous')}
              </Anchor>
            )}
            {data.keywords_used.map((k) => (
              <Badge key={k} variant="outline" size="sm">
                {k}
              </Badge>
            ))}
          </Group>
        </div>
        <SegmentedControl
          value={view}
          onChange={(v) => {
            void persist().then(() => setView(v));
          }}
          data={[
            { value: 'review', label: t('review.review') },
            { value: 'preview', label: t('review.preview') },
          ]}
        />
      </Group>
      <Grid>
        <Grid.Col span={{ base: 12, lg: 8 }}>
          {view === 'review' ? (
            data.kind === 'cv' ? (
              <CVReview draft={data} content={content as CVContent} onChange={change} />
            ) : (
              <LetterReview content={content as CoverLetterContent} onChange={change} />
            )
          ) : (
            <PdfPreview
              kind={data.kind}
              templateKey={selected}
              content={clean(data, content)}
              version={data.updated_at}
            />
          )}
        </Grid.Col>
        <Grid.Col span={{ base: 12, lg: 4 }}>
          <Stack>
            <IssuesPanel issues={data.issues} factChecked={data.fact_checked} />
            {ai && <RefinePanel draft={data} dirty={dirty} beforeRefine={persist} />}
            {data.notes.length > 0 && (
              <Paper withBorder p="md">
                <Text fw={500} size="sm" mb={6}>
                  {t('review.notes')}
                </Text>
                <List size="sm" spacing={4}>
                  {data.notes.map((n, i) => (
                    <List.Item key={i}>{n}</List.Item>
                  ))}
                </List>
              </Paper>
            )}
            <Paper withBorder p="md">
              <Stack gap="sm">
                <Select
                  label={t('template')}
                  data={kindTemplates.map((x) => ({ value: x.key, label: x.name }))}
                  value={selected}
                  onChange={setTemplateKey}
                  allowDeselect={false}
                />
                <SegmentedControl
                  value={format}
                  onChange={setFormat}
                  data={[
                    { value: 'pdf', label: 'PDF' },
                    { value: 'docx', label: 'DOCX' },
                  ]}
                />
                <ErrorAlert error={update.error ?? save.error} />
                {dirty && (
                  <Button
                    variant="light"
                    leftSection={<IconEye size={16} />}
                    loading={update.isPending}
                    onClick={() => void persist()}
                  >
                    {t('review.recheck')}
                  </Button>
                )}
                <Button
                  leftSection={<IconDeviceFloppy size={16} />}
                  loading={save.isPending || update.isPending}
                  onClick={() => {
                    void persist().then(() =>
                      save.mutate(
                        { id: data.id, template_key: selected, format },
                        {
                          onSuccess: (result) => {
                            setSavedDoc(result.document);
                            notifySuccess(t('review.saved', { name: result.document.name }));
                          },
                        },
                      ),
                    );
                  }}
                >
                  {t('review.save')}
                </Button>
                <Text size="xs" c="dimmed">
                  {data.application_id ? t('review.attachNote') : t('review.saveNote')}
                </Text>
                {(savedDoc ?? data.document_id) && (
                  <Anchor
                    component={Link}
                    to={paths.document(savedDoc?.id ?? data.document_id ?? '')}
                    size="sm"
                  >
                    {t('review.openDocument')}
                  </Anchor>
                )}
              </Stack>
            </Paper>
          </Stack>
        </Grid.Col>
      </Grid>
    </Stack>
  );
};

export default DraftPage;
