<template>
  <div class="settings-section language-settings">
    <h3>{{ t('settings.language.title') }}</h3>
    <p class="section-desc">{{ t('settings.language.description') }}</p>

    <ui-form label-placement="left" label-width="90">
      <ui-form-item :label="t('settings.language.label')">
        <ui-select
          v-model:value="selectedLocale"
          :options="localeOptions"
          :consistent-menu-width="false"
        />
      </ui-form-item>
    </ui-form>

    <ui-text depth="3" class="helper-text">{{ t('settings.language.helper') }}</ui-text>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { UiForm, UiFormItem, UiSelect, UiText } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { useLocaleStore } from '../stores/localeStore';
import type { AppLocale } from '@/i18n/types';

const { t } = useI18n();
const localeStore = useLocaleStore();

const selectedLocale = computed({
  get: () => localeStore.locale,
  set: (value: AppLocale) => {
    localeStore.setLocale(value);
  },
});

const localeOptions = computed(() => [
  { label: t('locale.zh-CN'), value: 'zh-CN' },
  { label: t('locale.en-US'), value: 'en-US' },
  { label: t('locale.ja-JP'), value: 'ja-JP' },
  { label: t('locale.ko-KR'), value: 'ko-KR' },
]);
</script>

<style scoped>
.settings-section {
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: var(--spark-radius);
  padding: var(--spark-panel-padding);
  margin-bottom: 20px;
}

.settings-section h3 {
  margin: 0 0 8px 0;
  font-size: var(--spark-fs-h3);
  color: var(--spark-primary);
}

.section-desc {
  color: var(--spark-text-muted);
  margin-bottom: 16px;
  font-size: var(--spark-fs-base);
  line-height: 1.5;
}

.helper-text {
  display: block;
  margin-top: 8px;
}

:global(html.viewport-mobile .language-settings) {
  padding: 4px 6px;
  margin-bottom: 8px;
  background: transparent;
  border: none;
  border-radius: var(--spark-radius);
}

@media (max-width: 480px) {
  .settings-section {
    padding: 4px 4px;
  }
}
</style>
