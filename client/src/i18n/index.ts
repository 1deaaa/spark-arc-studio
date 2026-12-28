import { createI18n } from 'vue-i18n';
import zhCN from './locales/zh-CN';
import onboardingZhCN from '../onboarding/i18n/onboarding.zh-CN';
import {
  DEFAULT_LOCALE,
  LOCALE_QUERY_PARAM,
  LOCALE_SOURCE_STORAGE_KEY,
  LOCALE_STORAGE_KEY,
  isPersistentLocaleSource,
  normalizeLocale,
  type LocaleSource,
  type AppLocale,
} from './types';

export type LocaleMessages = typeof zhCN;

function resolveInitialLocale(): AppLocale {
  if (typeof window === 'undefined') {
    return DEFAULT_LOCALE;
  }

  try {
    const source = localStorage.getItem(LOCALE_SOURCE_STORAGE_KEY);
    const stored = localStorage.getItem(LOCALE_STORAGE_KEY);
    const fromQuery = new URL(window.location.href).searchParams.get(LOCALE_QUERY_PARAM);
    if (fromQuery) {
      if (stored && source === 'manual') {
        return normalizeLocale(stored);
      }
      const normalized = normalizeLocale(fromQuery);
      localStorage.setItem(LOCALE_STORAGE_KEY, normalized);
      localStorage.setItem(LOCALE_SOURCE_STORAGE_KEY, 'launcher');
      return normalized;
    }

    if (stored && isPersistentLocaleSource(source)) {
      return normalizeLocale(stored);
    }
  } catch {
    // ignore
  }

  const fromNavigator = navigator.languages?.[0] || navigator.language;
  return normalizeLocale(fromNavigator);
}

export const i18n = createI18n({
  legacy: false,
  locale: resolveInitialLocale(),
  // 保留显式回退决策：zh→zh-CN, ja→ja-JP, en→en-US, ko→ko-KR
  fallbackLocale: {
    zh: ['zh-CN'],
    ja: ['ja-JP'],
    en: ['en-US'],
    ko: ['ko-KR'],
    default: ['zh-CN'],
  },
  // 仅在开发环境启用告警，避免生产环境日志噪音
  fallbackWarn: import.meta.env.DEV,
  missingWarn: import.meta.env.DEV,
  messages: {},
});

const registered = new Set<AppLocale>();

function register(locale:AppLocale, messages:LocaleMessages, onboarding:Record<string,unknown>) {
  const complete={...messages,...onboarding};
  i18n.global.setLocaleMessage(locale,complete);
  i18n.global.setLocaleMessage(locale.split('-')[0],complete);
  registered.add(locale);
}

// 中文始终可用。其余语言的界面和引导作为一次切换同时生效。
register('zh-CN',zhCN,onboardingZhCN);
const loaders={
  'en-US':()=>Promise.all([import('./locales/en-US'),import('../onboarding/i18n/onboarding.en-US')]),
  'ja-JP':()=>Promise.all([import('./locales/ja-JP'),import('../onboarding/i18n/onboarding.ja-JP')]),
  'ko-KR':()=>Promise.all([import('./locales/ko-KR'),import('../onboarding/i18n/onboarding.ko-KR')]),
};
export async function ensureLocale(locale:AppLocale) {
  if (locale==='zh-CN' || registered.has(locale))return;
  const [messages,onboarding]=await loaders[locale]();
  register(locale,messages.default,onboarding.default);
}

export function setI18nLocale(locale: AppLocale, source: LocaleSource = 'manual'): void {
  i18n.global.locale.value = locale;

  if (typeof document !== 'undefined') {
    document.documentElement.lang = locale;
  }

  if (typeof window !== 'undefined') {
    try {
      localStorage.setItem(LOCALE_STORAGE_KEY, locale);
      localStorage.setItem(LOCALE_SOURCE_STORAGE_KEY, source);
    } catch {
      // ignore
    }
  }
}
