<template>
  <div class="view-container">
    <div class="engine-page-heading spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('activityBar.engine') }}</h2>
          <OnboardingHelpButton scene-id="page-engine" />
        </div>
      </div>
    </div>

    <div class="engine-main">
      <AgentFlowBlueprint />
      <ui-tooltip trigger="hover">
        <template #trigger>
          <ui-button
            class="skills-trigger-btn"
            type="primary"
            secondary
            circle
            size="large"
            @click="skillsModalVisible = true"
          >
            <template #icon>
              <ui-icon :component="BrainCircuit" size="20" />
            </template>
          </ui-button>
        </template>
        {{ t('components.agentSkillManager.title') }}
      </ui-tooltip>
    </div>

    <ui-modal
      v-model:show="skillsModalVisible"
      preset="card"
      :title="t('components.agentSkillManager.title')"
      style="width: 680px; max-width: calc(100vw - 48px);"
    >
      <AgentSkillManager />
    </ui-modal>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiIcon, UiModal, UiTooltip } from '@/components/controls';
import { BrainCircuit } from '@lucide/vue';
import AgentFlowBlueprint from '../../components/lorebook/AgentFlowBlueprint.vue';
import AgentSkillManager from '../../components/settings/AgentSkillManager.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';

const { t } = useI18n();
const skillsModalVisible = ref(false);
</script>

<style scoped>
.view-container {
  position: relative;
  height: 100%;
  width: 100%;
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background-color: var(--spark-bg);
  overflow: hidden;
}

.skills-trigger-btn {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 40;
}

.engine-main {
  position: relative;
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

</style>
