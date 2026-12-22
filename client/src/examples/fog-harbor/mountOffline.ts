import { createApp, h, type Component } from 'vue';
import { createI18n } from 'vue-i18n';
import zh from '@/i18n/locales/zh-CN';
import en from '@/i18n/locales/en-US';
import ja from '@/i18n/locales/ja-JP';
import ko from '@/i18n/locales/ko-KR';

const labels = { 'zh-CN': '简体中文', 'en-US': 'English', 'ja-JP': '日本語', 'ko-KR': '한국어' };
const messages = {
  'zh-CN': { fogHarbor: zh.fogHarbor },
  'en-US': { fogHarbor: en.fogHarbor },
  'ja-JP': { fogHarbor: ja.fogHarbor },
  'ko-KR': { fogHarbor: ko.fogHarbor },
};
type Locale = keyof typeof labels;
const locale = (Object.keys(labels) as Locale[]).find(key => key.startsWith(navigator.language.split('-')[0])) ?? 'zh-CN';
const i18n = createI18n({ legacy: false, locale, messages });
document.documentElement.lang = locale;

function navigation() {
  return h('select', {
    value: i18n.global.locale.value,
    'aria-label': 'Language',
    onChange(event: Event) {
      const selected = (event.target as HTMLSelectElement).value as Locale;
      i18n.global.locale.value = selected;
      document.documentElement.lang = selected;
    },
  }, Object.entries(labels).map(([value, label]) => h('option', { value }, label)));
}

export function mountOffline(page: Component) {
  createApp({ render: () => h(page, {}, { navigation }) })
    .use(i18n)
    .component('RouterLink', { render: () => null })
    .mount('#app');
}
