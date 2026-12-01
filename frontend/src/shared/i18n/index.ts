import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import { env } from '@/shared/config/env';

type Resources = Record<string, Record<string, Record<string, unknown>>>;

const localeModules = import.meta.glob<{ default: Record<string, unknown> }>('./locales/*/*.json', {
  eager: true,
});

const resources = Object.entries(localeModules).reduce<Resources>((acc, [path, module]) => {
  const match = /\.\/locales\/([^/]+)\/([^/]+)\.json$/.exec(path);
  if (!match) return acc;
  const [, language = '', namespace = ''] = match;
  if (!env.supportedLanguages.includes(language)) return acc;
  acc[language] = { ...acc[language], [namespace]: module.default };
  return acc;
}, {});

void i18n.use(initReactI18next).init({
  resources,
  lng: env.defaultLanguage,
  fallbackLng: env.defaultLanguage,
  supportedLngs: env.supportedLanguages,
  defaultNS: 'common',
  interpolation: { escapeValue: false },
});

export default i18n;
