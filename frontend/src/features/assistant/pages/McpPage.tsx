import {
  ActionIcon,
  Alert,
  Badge,
  Button,
  Code,
  CopyButton,
  Group,
  Modal,
  Paper,
  SegmentedControl,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
  Tooltip,
} from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconCheck, IconCopy, IconKey, IconPlus, IconTrash } from '@tabler/icons-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/shared/lib/format';
import { ErrorAlert } from '@/shared/ui/ErrorAlert';
import { notifyError } from '@/shared/ui/notify';
import { PageHeader } from '@/shared/ui/PageHeader';
import { useErrorMessage } from '@/shared/ui/useErrorMessage';
import { useCreateKey, useMcpInfo, useMcpKeys, useRevokeKey, type Scope } from '../api';

const Copy = ({ value }: { value: string }) => {
  const { t } = useTranslation('assistant');
  return (
    <CopyButton value={value}>
      {({ copied, copy }) => (
        <Tooltip label={copied ? t('mcp.copied') : t('mcp.copy')}>
          <ActionIcon variant="subtle" onClick={copy}>
            {copied ? <IconCheck size={16} /> : <IconCopy size={16} />}
          </ActionIcon>
        </Tooltip>
      )}
    </CopyButton>
  );
};

const Snippet = ({ label, value }: { label: string; value: string }) => (
  <Stack gap={4}>
    <Group justify="space-between">
      <Text size="sm" fw={500}>
        {label}
      </Text>
      <Copy value={value} />
    </Group>
    <Code block fz="xs">
      {value}
    </Code>
  </Stack>
);

const McpPage = () => {
  const { t } = useTranslation('assistant');
  const errorMessage = useErrorMessage();
  const info = useMcpInfo();
  const keys = useMcpKeys();
  const create = useCreateKey();
  const revoke = useRevokeKey();
  const [opened, modal] = useDisclosure();
  const [name, setName] = useState('Claude Code');
  const [scope, setScope] = useState<Scope>('write');
  const [token, setToken] = useState<string | null>(null);

  const endpoint = info.data?.endpoint ?? '';
  const shown = token ?? 'nsk_YOUR_KEY';
  const claudeCode = `claude mcp add --transport http nokri-seeker ${endpoint} --header "Authorization: Bearer ${shown}"`;
  const desktop = JSON.stringify(
    {
      mcpServers: {
        'nokri-seeker': {
          command: 'npx',
          args: ['-y', 'mcp-remote', endpoint, '--header', `Authorization: Bearer ${shown}`],
        },
      },
    },
    null,
    2,
  );

  const closeModal = () => {
    modal.close();
    setToken(null);
  };

  return (
    <Stack>
      <PageHeader
        title={t('mcp.title')}
        description={t('mcp.subtitle')}
        actions={
          <Button leftSection={<IconPlus size={16} />} onClick={modal.open}>
            {t('mcp.newKey')}
          </Button>
        }
      />
      <ErrorAlert error={info.error ?? keys.error} />
      <Paper withBorder p="md">
        <Group justify="space-between">
          <div>
            <Text size="sm" c="dimmed">
              {t('mcp.endpoint')}
            </Text>
            <Code>{endpoint}</Code>
          </div>
          <Copy value={endpoint} />
        </Group>
      </Paper>

      <Title order={4}>{t('mcp.keys')}</Title>
      <Paper withBorder>
        <Table verticalSpacing="sm">
          <Table.Tbody>
            {keys.data?.map((key) => (
              <Table.Tr key={key.id} opacity={key.revoked ? 0.5 : 1}>
                <Table.Td>
                  <Group gap="xs">
                    <IconKey size={16} />
                    <Text fw={500} size="sm">
                      {key.name}
                    </Text>
                    <Code>{key.prefix}…</Code>
                  </Group>
                </Table.Td>
                <Table.Td>
                  <Badge variant="light" color={key.scope === 'write' ? 'blue' : 'gray'}>
                    {key.scope === 'write' ? t('mcp.scopeWrite') : t('mcp.scopeRead')}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  <Text size="xs" c="dimmed">
                    {key.last_used_at
                      ? t('mcp.lastUsed', { when: formatDateTime(key.last_used_at) })
                      : t('mcp.neverUsed')}
                  </Text>
                </Table.Td>
                <Table.Td w={120} ta="right">
                  {key.revoked ? (
                    <Badge color="gray">{t('mcp.revoked')}</Badge>
                  ) : (
                    <Button
                      size="xs"
                      variant="subtle"
                      color="red"
                      leftSection={<IconTrash size={14} />}
                      onClick={() => {
                        if (window.confirm(t('mcp.confirmRevoke'))) revoke.mutate(key.id);
                      }}
                    >
                      {t('mcp.revoke')}
                    </Button>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {keys.data?.length === 0 && (
          <Text c="dimmed" size="sm" p="md" ta="center">
            {t('mcp.emptyKeys')}
          </Text>
        )}
      </Paper>

      <Title order={4}>{t('mcp.connect')}</Title>
      <Paper withBorder p="md">
        <Stack>
          <Snippet label={t('mcp.claudeCode')} value={claudeCode} />
          <Snippet label={t('mcp.claudeDesktop')} value={desktop} />
        </Stack>
      </Paper>

      <Title order={4}>{t('mcp.tools')}</Title>
      <Paper withBorder>
        <Table verticalSpacing="xs">
          <Table.Tbody>
            {info.data?.tools.map((tool) => (
              <Table.Tr key={tool.name} opacity={tool.available ? 1 : 0.5}>
                <Table.Td w={220}>
                  <Code>{tool.name}</Code>
                </Table.Td>
                <Table.Td>
                  <Text size="sm">{tool.description}</Text>
                </Table.Td>
                <Table.Td w={200}>
                  <Group gap={4}>
                    {tool.write && (
                      <Badge size="xs" variant="light">
                        {t('mcp.write')}
                      </Badge>
                    )}
                    {tool.destructive && (
                      <Badge size="xs" variant="light" color="orange">
                        {t('mcp.destructive')}
                      </Badge>
                    )}
                    {!tool.available && (
                      <Badge size="xs" variant="light" color="gray">
                        {t('mcp.unavailable')}
                      </Badge>
                    )}
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Paper>

      <Modal opened={opened} onClose={closeModal} title={t('mcp.newKey')}>
        {token ? (
          <Stack>
            <Alert color="yellow">{t('mcp.tokenOnce')}</Alert>
            <Group wrap="nowrap">
              <Code style={{ flex: 1, wordBreak: 'break-all' }}>{token}</Code>
              <Copy value={token} />
            </Group>
            <Snippet label={t('mcp.claudeCode')} value={claudeCode} />
          </Stack>
        ) : (
          <Stack>
            <TextInput
              label={t('mcp.name')}
              value={name}
              onChange={(e) => setName(e.currentTarget.value)}
            />
            <div>
              <Text size="sm" fw={500} mb={4}>
                {t('mcp.scope')}
              </Text>
              <SegmentedControl
                fullWidth
                value={scope}
                onChange={(value) => setScope(value)}
                data={[
                  { value: 'write', label: t('mcp.scopeWrite') },
                  { value: 'read', label: t('mcp.scopeRead') },
                ]}
              />
            </div>
            <Group justify="flex-end">
              <Button
                loading={create.isPending}
                disabled={!name.trim()}
                onClick={() =>
                  create.mutate(
                    { name: name.trim(), scope },
                    {
                      onSuccess: (created) => setToken(created.token),
                      onError: (error) => notifyError(errorMessage(error)),
                    },
                  )
                }
              >
                {t('mcp.create')}
              </Button>
            </Group>
          </Stack>
        )}
      </Modal>
    </Stack>
  );
};

export default McpPage;
