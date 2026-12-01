import type { MantineColorsTuple } from '@mantine/core';

export const brandScales = {
  navy: [
    '#EEF2FB',
    '#D9E1F5',
    '#B3C3EA',
    '#8BA3DE',
    '#6585D2',
    '#4467C2',
    '#1F3A8C',
    '#1A3178',
    '#152864',
    '#0F1E4C',
  ],
  amber: [
    '#FFF7E6',
    '#FEEBC4',
    '#FDD98F',
    '#FBC65A',
    '#F8B53A',
    '#F5A623',
    '#E0921A',
    '#BE7A13',
    '#9A620E',
    '#764A08',
  ],
} satisfies Record<string, MantineColorsTuple>;

/** Categorical series in fixed order; validated for CVD separation on both chart surfaces. */
export const chartSeries: Record<'light' | 'dark', readonly string[]> = {
  light: ['#2A78D6', '#EB6834', '#1BAF7A', '#EDA100', '#E87BA4', '#4A3AA7'],
  dark: ['#3987E5', '#D95926', '#199E70', '#C98500', '#D55181', '#9085E9'],
};

export const chartChrome: Record<'light' | 'dark', { grid: string; axis: string; cursor: string }> =
  {
    light: { grid: '#EEF0F3', axis: '#6B7280', cursor: '#9CA3AF' },
    dark: { grid: '#232B3D', axis: '#9AA3B5', cursor: '#4B5563' },
  };

export interface SemanticTokens {
  bg: string;
  surface: string;
  surfaceMuted: string;
  border: string;
  text: string;
  textMuted: string;
  primary: string;
  onPrimary: string;
  accent: string;
  onAccent: string;
  success: string;
  danger: string;
  tileInfoBg: string;
  tileInfoFg: string;
  tileWarmBg: string;
  tileWarmFg: string;
  tileHighlightBg: string;
  tileHighlightFg: string;
  tileAlertBg: string;
  tileAlertFg: string;
  logoPrimary: string;
  logoAccent: string;
  buttonShadow: string;
}

export const semanticTokens: Record<'light' | 'dark', SemanticTokens> = {
  light: {
    bg: '#F7F8FA',
    surface: '#FFFFFF',
    surfaceMuted: '#F1F3F7',
    border: '#E5E7EB',
    text: '#1F2937',
    textMuted: '#6B7280',
    primary: '#1F3A8C',
    onPrimary: '#FFFFFF',
    accent: '#F5A623',
    onAccent: '#1F2937',
    success: '#34A853',
    danger: '#E53935',
    tileInfoBg: '#DCEBFA',
    tileInfoFg: '#1F3A8C',
    tileWarmBg: '#FDEAD6',
    tileWarmFg: '#9A3B12',
    tileHighlightBg: '#FDF5CF',
    tileHighlightFg: '#7A4A00',
    tileAlertBg: '#FCE1E1',
    tileAlertFg: '#9B1C1C',
    logoPrimary: '#1F3A8C',
    logoAccent: '#F5A623',
    buttonShadow: '0 1px 2px rgba(17, 24, 39, 0.12), 0 1px 3px rgba(17, 24, 39, 0.08)',
  },
  dark: {
    bg: '#0F1420',
    surface: '#161C2B',
    surfaceMuted: '#1C2335',
    border: '#2A3245',
    text: '#E6E9F0',
    textMuted: '#9AA3B5',
    primary: '#7C9BFF',
    onPrimary: '#0F1420',
    accent: '#FFB84D',
    onAccent: '#0F1420',
    success: '#5BD17A',
    danger: '#FF6B66',
    tileInfoBg: '#1B2A4A',
    tileInfoFg: '#A9C4FF',
    tileWarmBg: '#3A2418',
    tileWarmFg: '#FFB892',
    tileHighlightBg: '#3A3214',
    tileHighlightFg: '#F5D77A',
    tileAlertBg: '#3D1C1F',
    tileAlertFg: '#FF9C9C',
    logoPrimary: '#A9C4FF',
    logoAccent: '#FFB84D',
    buttonShadow: '0 1px 2px rgba(0, 0, 0, 0.4)',
  },
};

const toCssVarName = (key: string) => `--ns-${key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`;

export const cssVar = (key: keyof SemanticTokens) => `var(${toCssVarName(key)})`;

export const toCssVariables = (tokens: SemanticTokens): Record<string, string> =>
  Object.fromEntries(Object.entries(tokens).map(([key, value]) => [toCssVarName(key), value]));
