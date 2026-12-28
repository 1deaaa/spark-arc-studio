<template>
  <div class="engine-mobile">
    <h2>{{ t('activityBar.engine') }}</h2>
    <details><summary>{{ t('handoffDesk.title') }}</summary><MCPConnectCard /></details>
    <AgentFlowBlueprint />
    <details><summary>{{ t('components.agentSkillManager.title') }}</summary><AgentSkillManager /></details>
  </div>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import AgentFlowBlueprint from '../../components/lorebook/AgentFlowBlueprint.vue';
import AgentSkillManager from '../../components/settings/AgentSkillManager.vue';
import MCPConnectCard from '../../components/settings/MCPConnectCard.vue';
const { t } = useI18n();
</script>
<style scoped>
.engine-mobile { height:100%; overflow:auto; padding-bottom:80px; }
.engine-mobile :deep(.casting) { height:auto; overflow:visible; }
h2, details { padding:14px 18px; border-bottom:1px solid var(--spark-border); }
summary { cursor:pointer; padding:6px 0; }
</style>
