<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { inspectTrace } from '@/examples/fog-harbor/workshop';

const props = defineProps<{ steps: (number | null)[]; line: string }>();
const emit = defineEmits<{ replay: [steps: (number | null)[]] }>();
const { t } = useI18n();
const opened = ref(false);
const selected = ref(0);
const history = computed(() => opened.value ? inspectTrace(props.steps, props.line) : []);
watch(history, rows => { selected.value = Math.max(0, rows.length - 1); });
const entry = computed(() => history.value[selected.value]);
const keys = ['player', 'nanxing', 'key'] as const;
function state(value?: boolean) {
  return t(value === undefined ? 'fogHarbor.wait' : value ? 'fogHarbor.yes' : 'fogHarbor.no');
}
</script>

<template>
  <details @toggle="opened = ($event.target as HTMLDetailsElement).open">
    <summary>{{ t('fogHarbor.trace') }}</summary>
    <div v-if="entry">
      <select v-model.number="selected" :aria-label="t('fogHarbor.trace')">
        <option v-for="(item, i) in history" :key="i" :value="i">
          {{ i + 1 }} · {{ item.scene }} · {{ t('fogHarbor.visit', { n: item.visit }) }} · {{ item.text.slice(0, 28) }}
        </option>
      </select>
      <p>{{ entry.text }}</p>
      <p v-if="entry.choice">{{ t('fogHarbor.route') }} · {{ entry.choice }}</p>
      <p v-if="entry.target">→ {{ entry.target }}</p>
      <p v-if="entry.background">{{ t('fogHarbor.background') }} · {{ entry.background }}</p>
      <p v-if="entry.actions.length">{{ t('fogHarbor.simulated') }} · {{ entry.actions.join(', ') }}</p>
      <ul>
        <li v-for="key in keys" :key="key">
          {{ t(`fogHarbor.${key}`) }} · {{ state(entry.before[key]) }} → {{ state(entry.after[key]) }}
        </li>
      </ul>
      <button :disabled="selected === steps.length" @click="emit('replay', steps.slice(0, selected))">
        {{ t('fogHarbor.fromHere') }}
      </button>
    </div>
  </details>
</template>

<style scoped>
summary { cursor: pointer; color: #97e1d5; }
select { margin-top: 12px; max-width: 100%; padding: 8px; font: inherit; }
button { color: inherit; background: transparent; border: 1px solid #b8dbdf77; border-radius: 8px; padding: 8px 12px; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; }
</style>
