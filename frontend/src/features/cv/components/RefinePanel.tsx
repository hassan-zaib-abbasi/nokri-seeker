import {
  Badge,
  Button,
  Checkbox,
  Chip,
  Group,
  List,
  Paper,
  Stack,
  Text,
  Textarea,
} from '@mantine/core';
import { IconSparkles } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { paths } from '@/shared/routing/paths';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { useRefineDraft, type Draft } from '../api';

const QUICK = ['shorter', 'metrics', 'keywords', 'leadership', 'technical'] as const;

interface RefinePanelProps {
  draft: Draft;
  dirty: boolean;
  /** Saves unsaved edits so the next round starts from what the user sees. */
  beforeRefine: () => Promise<void>;
}

export const RefinePanel = ({ draft, dirty, beforeRefine }: RefinePanelProps) => {
  const { t } = useTranslation('cv');
  const navigate = useNavigate();
  const refine = useRefineDraft();
  const [feedback, setFeedback] = useState('');
  const [trusted, setTrusted] = useState(false);
  const history = draft.feedback ?? [];
  const facts = new Set(draft.trusted_facts ?? []);

  const addQuick = (text: string) =>
    setFeedback((current) =>
      current.includes(text) ? current : [current.trim(), text].filter(Boolean).join('. '),
    );

  return (
    <Paper withBorder p="md">
      <Stack gap="sm">
        <Text fw={500} size="sm">
          {t('refine.title')}
        </Text>
        <Text size="xs" c="dimmed">
          {t('refine.hint')}
        </Text>
        {history.length > 0 && (
          <div>
            <Text size="xs" fw={500} mb={4}>
              {t('refine.history')}
            </Text>
            <List size="xs" spacing={2} type="ordered">
              {history.map((f, i) => (
                <List.Item key={i}>
                  {f}{' '}
                  {facts.has(f) && (
                    <Badge size="xs" variant="light" color="teal">
                      {t('refine.trustedBadge')}
                    </Badge>
                  )}
                </List.Item>
              ))}
            </List>
          </div>
        )}
        <Group gap={6}>
          {QUICK.map((key) => (
            <Chip
              key={key}
              size="xs"
              variant="outline"
              checked={false}
              onChange={() => addQuick(t(`refine.quick.${key}`))}
            >
              {t(`refine.quick.${key}`)}
            </Chip>
          ))}
        </Group>
        <Textarea
          label={t('refine.label')}
          placeholder={t('refine.placeholder')}
          autosize
          minRows={3}
          maxLength={1000}
          value={feedback}
          onChange={(e) => setFeedback(e.currentTarget.value)}
        />
        <Checkbox
          size="xs"
          label={t('refine.trust')}
          description={t('refine.trustHint')}
          checked={trusted}
          onChange={(e) => setTrusted(e.currentTarget.checked)}
        />
        {dirty && (
          <Text size="xs" c="dimmed">
            {t('refine.unsaved')}
          </Text>
        )}
        <ErrorAlert error={refine.error} />
        <Button
          variant="light"
          leftSection={<IconSparkles size={16} />}
          loading={refine.isPending}
          disabled={!feedback.trim()}
          onClick={() => {
            void beforeRefine().then(() =>
              refine.mutate(
                { id: draft.id, feedback: feedback.trim(), trust_feedback: trusted },
                { onSuccess: (next) => void navigate(paths.cvDraft(next.id)) },
              ),
            );
          }}
        >
          {t('refine.button')}
        </Button>
        {refine.isPending && (
          <Text size="xs" c="dimmed">
            {t('refine.wait')}
          </Text>
        )}
      </Stack>
    </Paper>
  );
};
