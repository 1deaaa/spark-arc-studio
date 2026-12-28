import { defineStore } from 'pinia';
import { computed } from 'vue';
import { ensureLocale, i18n, setI18nLocale } from '@/i18n';
import bus from '@/eventBus';
import { DEFAULT_LOCALE, LOCALE_SOURCE_STORAGE_KEY, normalizeLocale, type LocaleSource } from '@/i18n/types';

export const useLocaleStore = defineStore('locale', () => {
  const locale=computed(()=>normalizeLocale(i18n.global.locale.value));
  let request=0;

  async function setLocale(value:string) {
    const next=normalizeLocale(value);
    const ticket=++request;
    try {
      await ensureLocale(next);
      if(ticket===request)setI18nLocale(next,'manual');
    } catch {
      if(ticket===request)bus.emit('toast',{type:'error',message:i18n.global.t('loadingArt.languageFailed')});
    }
  }

  async function initialize() {
    const ticket=++request;
    let source:LocaleSource='auto';
    try {
      const stored=localStorage.getItem(LOCALE_SOURCE_STORAGE_KEY);
      if(stored==='manual'||stored==='launcher')source=stored;
    } catch {
      // 受限浏览器仍可在本次会话切换语言。
    }
    const initial=locale.value;
    try {
      await ensureLocale(initial);
      if(ticket===request)setI18nLocale(initial,source);
      return true;
    } catch {
      if(ticket!==request)return true;
      // 首启无法获取语言包时保留上次偏好，联网后仍可按原语言启动。
      i18n.global.locale.value=DEFAULT_LOCALE;
      document.documentElement.lang=DEFAULT_LOCALE;
      return false;
    }
  }
  return {locale,setLocale,initialize};
});
