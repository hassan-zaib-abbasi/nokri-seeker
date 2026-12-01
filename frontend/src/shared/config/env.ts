const read = (key: string): string => {
  const value = (import.meta.env as Record<string, string | undefined>)[key];
  if (value === undefined || value === '') {
    throw new Error(`Missing required env value ${key}. See frontend/.env.example`);
  }
  return value;
};

const readOptional = (key: string): string =>
  (import.meta.env as Record<string, string | undefined>)[key] ?? '';

const list = (value: string): string[] =>
  value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);

export const env = {
  appName: read('VITE_APP_NAME'),
  apiBaseUrl: read('VITE_API_BASE_URL'),
  supportedLanguages: list(read('VITE_SUPPORTED_LANGUAGES')),
  defaultLanguage: read('VITE_DEFAULT_LANGUAGE'),
  disabledFeatures: new Set(list(readOptional('VITE_DISABLED_FEATURES'))),
  tokenRefreshLeewaySeconds: Number(read('VITE_TOKEN_REFRESH_LEEWAY_SECONDS')),
  logoVariant: read('VITE_LOGO_VARIANT') as 'target' | 'lens',
} as const;
