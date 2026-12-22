<template>
  <details v-if="receipt" class="delivery-receipt">
    <summary>{{ t(`delivery.${receipt.kind}`) }}</summary>
    <div v-for="revision in receipt.versions" :key="revision">
      {{ t('delivery.version') }} <code>{{ revision }}</code>
    </div>
    <div v-if="receipt.writes.length">{{ t('delivery.tools') }} · {{ receipt.writes.join(' · ') }}</div>
    <div v-for="child in receipt.children" :key="child">{{ t('delivery.child') }} <code>{{ child }}</code></div>
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { deliveryReceipt } from '@/services/taskDelivery';

const props = defineProps<{ metadata?: Record<string, unknown> }>();
const { t } = useI18n();
const receipt = computed(() => deliveryReceipt(props.metadata));
</script>

<style scoped>
.delivery-receipt { font-size: 0.9em; max-width: 100%; overflow-wrap: anywhere; }
summary { cursor: pointer; padding-block: 6px; }
</style>
