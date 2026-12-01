import { useComputedColorScheme } from '@mantine/core';
import { chartChrome, chartSeries, semanticTokens } from '@/shared/theme/tokens';

export const useChartTheme = () => {
  const scheme = useComputedColorScheme('light');
  return {
    series: chartSeries[scheme],
    chrome: chartChrome[scheme],
    surface: semanticTokens[scheme].surface,
    text: semanticTokens[scheme].text,
    muted: semanticTokens[scheme].textMuted,
    border: semanticTokens[scheme].border,
  };
};

/** Color follows the entity, not its rank: same key -> same slot across filters. */
export const colorForKey = (
  key: string,
  orderedKeys: readonly string[],
  series: readonly string[],
) => {
  const index = orderedKeys.indexOf(key);
  return series[(index < 0 ? 0 : index) % series.length] ?? series[0] ?? '';
};
