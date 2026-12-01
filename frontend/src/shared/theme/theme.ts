import { Button, createTheme, Paper, Title, type CSSVariablesResolver } from '@mantine/core';
import { brandScales, cssVar, semanticTokens, toCssVariables } from './tokens';

const FONT_STACK = "Poppins, 'Segoe UI', Roboto, system-ui, -apple-system, sans-serif";

export const theme = createTheme({
  colors: brandScales,
  primaryColor: 'navy',
  primaryShade: { light: 6, dark: 4 },
  fontFamily: FONT_STACK,
  fontSizes: { xs: '0.75rem', sm: '0.8125rem', md: '0.875rem', lg: '1rem', xl: '1.125rem' },
  headings: {
    fontFamily: FONT_STACK,
    fontWeight: '500',
    sizes: {
      h1: { fontSize: '1.5rem', lineHeight: '1.3' },
      h2: { fontSize: '1.25rem', lineHeight: '1.35' },
      h3: { fontSize: '1.125rem', lineHeight: '1.4' },
      h4: { fontSize: '1rem', lineHeight: '1.45' },
      h5: { fontSize: '0.9375rem', lineHeight: '1.5' },
      h6: { fontSize: '0.875rem', lineHeight: '1.5' },
    },
  },
  defaultRadius: 'md',
  radius: { xs: '4px', sm: '6px', md: '8px', lg: '10px', xl: '14px' },
  cursorType: 'pointer',
  components: {
    Button: Button.extend({
      defaultProps: { radius: 'sm', size: 'sm' },
      styles: (_theme, props) => ({
        root: {
          fontWeight: 500,
          boxShadow: (props.variant ?? 'filled') === 'filled' ? cssVar('buttonShadow') : 'none',
        },
        label: { letterSpacing: '0.01em' },
      }),
    }),
    Paper: Paper.extend({ defaultProps: { radius: 'md' } }),
    Title: Title.extend({ styles: { root: { color: cssVar('text') } } }),
  },
});

export const cssVariablesResolver: CSSVariablesResolver = () => ({
  variables: {},
  light: {
    ...toCssVariables(semanticTokens.light),
    '--mantine-color-body': semanticTokens.light.bg,
    '--mantine-color-text': semanticTokens.light.text,
    '--mantine-color-dimmed': semanticTokens.light.textMuted,
    '--mantine-color-default-border': semanticTokens.light.border,
  },
  dark: {
    ...toCssVariables(semanticTokens.dark),
    '--mantine-color-body': semanticTokens.dark.bg,
    '--mantine-color-text': semanticTokens.dark.text,
    '--mantine-color-dimmed': semanticTokens.dark.textMuted,
    '--mantine-color-default-border': semanticTokens.dark.border,
  },
});
