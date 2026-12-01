import { Badge, Group, Paper, SimpleGrid, Stack, Text, Title } from '@mantine/core';
import { useTranslation } from 'react-i18next';
import { env } from '@/shared/config/env';
import { Logo } from '@/shared/ui/Logo';
import { StatTile } from '@/shared/ui/StatTile';

const variants = ['target', 'lens'] as const;

const BrandPreviewPage = () => {
  const { t } = useTranslation('brand');
  return (
    <Stack w="100%" maw={880}>
      <Title order={3} ta="center">
        {t('title')}
      </Title>
      <SimpleGrid cols={{ base: 1, sm: 2 }}>
        {variants.map((variant) => (
          <Paper key={variant} withBorder p="xl" radius="lg">
            <Group justify="space-between" mb="lg">
              <Text fw={600}>{t(`options.${variant}`)}</Text>
              {env.logoVariant === variant && <Badge>{t('active')}</Badge>}
            </Group>
            <Logo variant={variant} height={48} />
            <Text c="dimmed" size="sm" mt="md">
              {t(`descriptions.${variant}`)}
            </Text>
          </Paper>
        ))}
      </SimpleGrid>
      <Text c="dimmed" size="sm" ta="center">
        {t('howToChoose')}
      </Text>
      <SimpleGrid cols={{ base: 2, sm: 4 }}>
        <StatTile tone="info" label={t('tones.info')} value="Aa" />
        <StatTile tone="warm" label={t('tones.warm')} value="Aa" />
        <StatTile tone="highlight" label={t('tones.highlight')} value="Aa" />
        <StatTile tone="alert" label={t('tones.alert')} value="Aa" />
      </SimpleGrid>
    </Stack>
  );
};

export default BrandPreviewPage;
