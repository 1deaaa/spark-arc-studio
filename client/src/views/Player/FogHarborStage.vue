<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { title } from '@/examples/fog-harbor/manifest.json';
import { follow, scenes } from '@/examples/fog-harbor/playback';

const { t } = useI18n();
const steps = defineModel<(number | null)[]>('steps', { required: true });
const emit = defineEmits<{ advance: [choice: number | null] }>();
const run = computed(() => follow(steps.value));
const pos = computed(() => run.value?.position);
const previousChoice = computed(() => {
  for (let i = steps.value.length - 1; i >= 0; i--) {
    if (steps.value[i] !== null) return i;
  }
  return -1;
});
</script>

<template>
  <section class="stage">
    <h1>{{ title }}</h1>
    <div class="sheet">
      <article v-if="pos?.kind === 'line'" aria-live="polite">
        <small>{{ scenes[pos.cursor.scene].scene }}　/　{{ pos.node.speaker }}</small>
        <p><slot :position="pos">{{ pos.node.txt }}</slot></p>
        <div v-if="pos.node.opt?.length" class="actions">
          <button v-for="(option, i) in pos.node.opt" :key="i" @click="emit('advance', i)">{{ option.optn }}</button>
        </div>
        <button v-else class="primary" @click="emit('advance', null)">{{ t('fogHarbor.next') }} →</button>
      </article>
      <h2 v-else>{{ t(pos?.kind === 'end' ? 'fogHarbor.end' : 'fogHarbor.error') }}</h2>
      <p v-if="run?.choices.length">{{ t('fogHarbor.route') }} · {{ run.choices.join(' → ') }}</p>
      <footer class="actions">
        <button :disabled="!steps.length" @click="steps = steps.slice(0, -1)">{{ t('fogHarbor.back') }}</button>
        <button v-if="previousChoice >= 0" @click="steps = steps.slice(0, previousChoice)">{{ t('fogHarbor.previousChoice') }}</button>
        <button @click="steps = []">{{ t('fogHarbor.restart') }}</button>
        <slot name="actions" />
      </footer>
      <slot name="extra" />
    </div>
  </section>
</template>

<style scoped src="./fogHarbor.css"></style>
