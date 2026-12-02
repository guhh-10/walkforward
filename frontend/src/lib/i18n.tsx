import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import en from '../locales/en.json';
import id from '../locales/id.json';
import { createFormatters, type Formatters } from './format';
import { useWorkspace } from './workspace';

export type Language = 'en' | 'id';

/** Languages offered in Settings. English is always the default. */
export const LANGUAGES: { value: Language; labelKey: string }[] = [
  { value: 'en', labelKey: 'settings.language.options.en' },
  { value: 'id', labelKey: 'settings.language.options.id' },
];

/** BCP 47 tags the Intl date and number formatters are built from. */
const INTL_LOCALES: Record<Language, string> = { en: 'en-US', id: 'id-ID' };

/** Only an explicit choice is remembered; the browser locale is never read. */
const STORAGE_KEY = 'walkforward.lang';

type MessageNode = string | { [key: string]: MessageNode };
type Messages = Record<string, MessageNode>;

const CATALOG: Record<Language, Messages> = {
  en: en as Messages,
  id: id as Messages,
};

export type TranslationParams = Record<string, string | number>;
export type TFunction = (key: string, params?: TranslationParams) => string;

/** Walks a dotted key such as `transactions.column.amount`. */
function lookup(messages: Messages, key: string): MessageNode | undefined {
  let node: MessageNode | undefined = messages;
  for (const part of key.split('.')) {
    if (typeof node !== 'object') return undefined;
    node = node[part];
  }
  return node;
}

/**
 * Picks the string for a key. Plural entries are objects keyed by CLDR category
 * (`one`, `other`, …) and are selected from the `count` parameter.
 */
function selectForm(
  messages: Messages,
  key: string,
  language: Language,
  params: TranslationParams | undefined,
): string | undefined {
  const node = lookup(messages, key);
  if (typeof node === 'string') return node;
  if (typeof node !== 'object') return undefined;
  const category = new Intl.PluralRules(INTL_LOCALES[language]).select(Number(params?.count ?? 0));
  const form = node[category] ?? node.other ?? node.one;
  return typeof form === 'string' ? form : undefined;
}

/** Substitutes `{{name}}` placeholders; numbers follow the active locale. */
function interpolate(
  template: string,
  params: TranslationParams | undefined,
  language: Language,
): string {
  if (!params) return template;
  const numbers = new Intl.NumberFormat(INTL_LOCALES[language]);
  return template.replace(/\{\{(\w+)\}\}/g, (match, name: string) => {
    const value = params[name];
    if (value === undefined) return match;
    return typeof value === 'number' ? numbers.format(value) : value;
  });
}

/** Resolves a key against the active language, then English, then the key itself. */
export function translate(language: Language, key: string, params?: TranslationParams): string {
  const template =
    selectForm(CATALOG[language], key, language, params) ??
    selectForm(CATALOG.en, key, language, params);
  return template === undefined ? key : interpolate(template, params, language);
}

interface I18nContextValue {
  language: Language;
  setLanguage: (language: Language) => void;
  t: TFunction;
  format: Formatters;
}

const I18nContext = createContext<I18nContextValue | null>(null);

function storedLanguage(): Language {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === 'en' || saved === 'id') return saved;
  } catch {
    // Storage may be unavailable; fall through to the default below.
  }
  return 'en';
}

/** Provides the active language, its translator, and its date/number formatters. */
export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(storedLanguage);
  // The money symbol follows the workspace setting (USD by default).
  const { currency } = useWorkspace();

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Persisting is best-effort; the switch still applies for this session.
    }
  }, []);

  const value = useMemo<I18nContextValue>(
    () => ({
      language,
      setLanguage,
      t: (key, params) => translate(language, key, params),
      format: createFormatters(INTL_LOCALES[language], currency),
    }),
    [language, setLanguage, currency],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error('useI18n must be used inside an I18nProvider');
  return value;
}

/** The translator on its own. */
export function useT(): TFunction {
  return useI18n().t;
}

/** The date and number formatters on their own. */
export function useFormat(): Formatters {
  return useI18n().format;
}
