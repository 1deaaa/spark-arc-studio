<template>
  <aside class="proof" role="alert">
    <strong>{{ t('reviewDesk.profileConflict', { name: current.name }) }}</strong>
    <p>{{ current.content || t('reviewDesk.emptyProfile') }}</p>
    <div>
      <button type="button" @click="$emit('latest')">{{ t('reviewDesk.useLatest') }}</button>
      <button type="button" @click="$emit('merge')">{{ t('reviewDesk.saveMyVersion') }}</button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import type { ProfileBase } from '@/services/storyService';
defineProps<{ current: ProfileBase }>();
defineEmits<{ latest: []; merge: [] }>();
const { t } = useI18n();
</script>

<style scoped>
.proof {
  padding: 12px 16px;
  border-inline-start: 2px solid var(--spark-primary);
  background: linear-gradient(105deg, color-mix(in oklab, var(--spark-primary) 9%, transparent), transparent);
  font-size: 14px;
  overflow-wrap: anywhere;
}
.proof p { white-space: pre-wrap; max-height: 22dvh; overflow: auto; margin: 8px 0; line-height: 1.7; }
.proof div { display: flex; gap: 8px 16px; flex-wrap: wrap; }
button { font: inherit; color: var(--action-ink); padding: 6px 0; cursor: pointer; }
button:hover, button:focus-visible { text-decoration: underline; text-underline-offset: 4px; }
</style>
