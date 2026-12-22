<template>
  <details v-if="receipt" class="delivery-receipt">
    <summary>{{ t(`delivery.${receipt.kind}`) }}</summary>
    <div v-for="revision in receipt.versions" :key="revision">
      {{ t('delivery.version') }} <code>{{ revision }}</code>
    </div>
    <div v-if="receipt.writes.length">{{ t('delivery.tools') }} · {{ receipt.writes.join(' · ') }}</div>
    <div v-for="child in receipt.children" :key="child">{{ t('delivery.child') }} <code>{{ child }}</code></div>
    <button v-for="id in receipt.proposals" :key="id" type="button" :title="id" @click="emit('review', id)">
      {{ t('reviewDesk.title') }} · {{ id.slice(7, 15) }} →
    </button>
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { deliveryReceipt } from '@/services/taskDelivery';

const emit = defineEmits<{ review: [id: string] }>();
const props = defineProps<{ metadata?: Record<string, unknown> }>();
const { t } = useI18n();
const receipt = computed(() => deliveryReceipt(props.metadata));
</script>

<style scoped>
.delivery-receipt { font-size: 0.9em; max-width: 100%; overflow-wrap: anywhere; }
button { cursor: pointer; color: var(--spark-primary); border: 1px solid currentColor; border-radius: 6px; padding: 7px 10px; margin: 4px; background: transparent; }
summary { cursor: pointer; padding-block: 6px; }
</style>
