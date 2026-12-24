<template>
  <div class="view-container">
    <div class="panel-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('settings.title') }}</h2>
          <OnboardingHelpButton scene-id="page-settings" />
        </div>
        <p class="spark-desktop-subtitle">{{ t('settings.subtitle') }}</p>
      </div>
    </div>

    <div class="settings-columns">
      <nav class="sections" :aria-label="t('settings.title')">
        <button
          v-for="(section, i) in sections"
          :key="section"
          :data-section="'settings-' + i"
          :aria-pressed="active === i"
          @click="active = i"
        >
          <PaperMotif :name="['style', 'engine', 'structure', 'synopsis'][i]" />{{ t(section) }}
        </button>
        <UiButton quaternary @click="replayOnboarding">{{ t('onboarding.common.restartGuide') }}</UiButton>
      </nav>
      <div v-show="active === 0" class="settings-col settings-col--right">
        <AppearanceSettings /><LanguageSettings />
      </div>
      <div v-show="active === 1" class="settings-col settings-col--middle"><AIManager /></div>
      <div v-show="active === 2" class="settings-col settings-col--left">
        <ModelUsageManager /><SemanticSearchCard />
      </div>
      <div v-show="active === 3" class="settings-col">
        <SystemNoticeBoard /><AdminConfigPanel v-if="isAdmin" />
      </div>
    </div>
  </div>
</template>
<script setup lang="ts">
import AppearanceSettings from '../../components/settings/AppearanceSettings.vue';
import AIManager from '../../components/settings/AIManager.vue';
import ModelUsageManager from '../../components/settings/ModelUsageManager.vue';
import SemanticSearchCard from '../../components/settings/SemanticSearchCard.vue';
import SystemNoticeBoard from '../../components/settings/SystemNoticeBoard.vue';
import AdminConfigPanel from '../../components/settings/AdminConfigPanel.vue';
import LanguageSettings from '../../components/settings/LanguageSettings.vue';
import { useSettingsLogic } from '../../composables/useSettingsLogic';
import { ref, onMounted } from 'vue';
import { fetchWithAuth } from '../../services/api';
import { useI18n } from 'vue-i18n';
import { useOnboarding } from '../../onboarding';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';

const { aiStore } = useSettingsLogic();
import PaperMotif from '@/components/share/PaperMotif.vue';
import { UiButton } from '@/components/controls';
const active = ref(0);
const sections = [
  'settings.appearance.title',
  'components.aiManager.title',
  'components.modelUsageManager.title',
  'components.systemNoticeBoard.title',
];
const isAdmin = ref(false);
const { t } = useI18n();
const { resetAll, trigger } = useOnboarding();

function replayOnboarding() {
  resetAll();
  trigger('desktop-workspace');
}

async function checkAdmin() {
  try {
    const res = await fetchWithAuth('/api/user/info');
    if (res.ok) {
      const data = await res.json();
      if (data.success && data.user && data.user.is_admin) {
        isAdmin.value = true;
      }
    }
  } catch (e) {
    console.error(e);
  }
}

onMounted(() => {
  checkAdmin();
});
</script>

<style scoped>
.view-container {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  overflow: hidden;
}
.settings-columns {
  display: grid;
  grid-template-columns: clamp(202px, 17vw, 246px) minmax(0, 1fr);
  min-height: 0;
  flex: 1;
}
.sections {
  display: flex;
  flex-direction: column;
  padding: 24px 14px;
  gap: 8px;
  border-right: 1px solid var(--spark-border);
  overflow: auto;
}
.sections button {
  display: flex;
  text-align: left;
  gap: 12px;
  align-items: center;
  padding: 9px;
  border-radius: 7px;
  color: var(--ink);
}
.sections button:hover,
.sections button[aria-pressed='true'] {
  background: linear-gradient(90deg, var(--soft), transparent);
  color: var(--spark-primary);
}
.sections button:last-child {
  margin-top: auto;
}
@media (max-width: 1320px) {
  .sections {
    padding-inline: 10px;
  }
  .sections button {
    padding-inline: 6px;
    gap: 7px;
    font-size: 14px;
  }
  .sections .motif {
    width: 26px;
    height: 26px;
  }
}
.settings-col {
  padding: 26px clamp(24px, 4vw, 82px);
  overflow: auto;
  min-width: 0;
  animation: paper-in 0.32s var(--ease-paper);
}
.settings-col :deep(.settings-section) {
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 12px 0 32px;
  max-width: 960px;
  margin: 0 auto;
}
.settings-col :deep(.settings-section + .settings-section) {
  border-top: 1px solid var(--spark-border);
  padding-top: 28px;
}
.settings-col :deep(h3) {
  font-size: 20px;
  font-weight: 400;
  color: var(--ink);
}
.settings-col :deep(.appearance-rows) {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 285px), 1fr));
  gap: 20px;
}
.settings-col :deep(.color-block) {
  padding: 20px;
  background: linear-gradient(145deg, var(--soft), var(--paper));
  border-radius: 8px;
}
</style>
