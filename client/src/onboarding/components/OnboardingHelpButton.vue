<template>
  <ui-tooltip trigger="hover">
    <template #trigger>
      <ui-button
        class="onboarding-help-button"
        quaternary
        circle
        size="small"
        :aria-label="t('onboarding.common.replayPageGuide')"
        @click.stop="replayGuide"
      >
        <template #icon><ui-icon :component="CircleHelp" /></template>
      </ui-button>
    </template>
    {{ t('onboarding.common.replayPageGuide') }}
  </ui-tooltip>
</template>

<script setup lang="ts">
import { CircleHelp } from '@lucide/vue';
import { UiButton, UiIcon, UiTooltip } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { useOnboarding } from '../engine/useOnboarding';

const props = defineProps<{
  sceneId: string;
}>();

const { t } = useI18n();
const { replayPage } = useOnboarding();

function replayGuide(): void {
  replayPage(props.sceneId);
}
</script>

<style scoped>
.onboarding-help-button {
  flex: 0 0 auto;
  color: var(--spark-text-muted);
}

.onboarding-help-button:hover {
  color: var(--spark-primary);
}
</style>
