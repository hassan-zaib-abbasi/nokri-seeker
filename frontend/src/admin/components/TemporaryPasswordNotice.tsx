import { ActionIcon, Alert, Code, CopyButton, Group, Text, Tooltip } from '@mantine/core';
import { IconCheck, IconCopy, IconKey } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';

export const TemporaryPasswordNotice = ({ password }: { password: string }) => {
  const { t } = useTranslation('admin');
  return (
    <Alert
      color="amber"
      variant="light"
      icon={<IconKey size={18} />}
      title={t('tempPassword.title')}
    >
      <Text size="sm" mb="xs">
        {t('tempPassword.body')}
      </Text>
      <Group gap="xs">
        <Code fz="md">{password}</Code>
        <CopyButton value={password}>
          {({ copied, copy }) => (
            <Tooltip label={copied ? t('tempPassword.copied') : t('tempPassword.copy')}>
              <ActionIcon variant="subtle" onClick={copy} aria-label={t('tempPassword.copy')}>
                {copied ? <IconCheck size={16} /> : <IconCopy size={16} />}
              </ActionIcon>
            </Tooltip>
          )}
        </CopyButton>
      </Group>
    </Alert>
  );
};
