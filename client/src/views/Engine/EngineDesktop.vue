<template>
  <div class="view-container">
    <div class="engine-page-heading spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('activityBar.engine') }}</h2>
          <OnboardingHelpButton scene-id="page-engine" />
        </div>
      </div>
      <div class="actions">
        <ui-button @click="externalVisible = true"><Send :size="16" />{{ t('handoffDesk.title') }}</ui-button>
        <ui-button class="skills-trigger-btn" @click="skillsModalVisible = true"><BrainCircuit :size="17" />{{ t('components.agentSkillManager.title') }}</ui-button>
      </div>
    </div>
    <ui-modal v-model:show="externalVisible" preset="card" :title="t('handoffDesk.title')"
      style="width: 640px; max-width: calc(100vw - 28px); max-height: 90dvh; overflow:auto">
      <MCPConnectCard v-if="externalVisible" />
    </ui-modal>
    <div class="engine-main">
      <AgentFlowBlueprint />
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
import { UiButton, UiModal } from '@/components/controls';
import MCPConnectCard from '@/components/settings/MCPConnectCard.vue';
import { BrainCircuit, Send } from '@lucide/vue';
import AgentFlowBlueprint from '../../components/lorebook/AgentFlowBlueprint.vue';
import AgentSkillManager from '../../components/settings/AgentSkillManager.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';

const { t } = useI18n();
const externalVisible = ref(false);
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

.engine-page-heading { justify-content: space-between; flex-wrap:wrap; height:auto; }
.actions { display:flex; gap:6px; flex-wrap:wrap; }

.engine-main {
  position: relative;
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

</style>
