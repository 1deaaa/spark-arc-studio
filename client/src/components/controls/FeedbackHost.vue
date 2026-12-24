<script setup lang="ts">
import { ref } from 'vue';
import { prompts, notices, useMessage } from './feedback';
import UiModal from './UiModal.vue';
const Render = ({ value }) => (typeof value === 'function' ? value() : value);
const waiting = ref(new Set<number>());
async function answer(id: number, key: string) {
  const prompt = prompts.get(id);
  if (!prompt || waiting.value.has(id)) return;
  waiting.value.add(id);
  try {
    const fn = prompt[key] ?? (key === 'onClose' ? prompt.onNegativeClick : null);
    if ((await fn?.()) !== false) prompts.delete(id);
  } catch (e) {
    useMessage().error(String(e));
  } finally {
    waiting.value.delete(id);
  }
}
</script>
<template>
  <div aria-live="polite" class="ui-notices">
    <TransitionGroup name="note">
      <button v-for="[id, n] in notices" :key="id" :class="'tone-' + n.tone" @click="notices.delete(id)">
        <Render :value="n.content" />
      </button>
    </TransitionGroup>
  </div>
  <UiModal
    v-for="[id, p] in prompts"
    :key="id"
    show
    preset="dialog"
    :title="p.title"
    :positive-text="p.positiveText"
    :negative-text="p.negativeText"
    :closable="p.closable"
    :mask-closable="p.maskClosable"
    :close-on-esc="p.closeOnEsc"
    @positive-click="answer(id, 'onPositiveClick')"
    @negative-click="answer(id, 'onNegativeClick')"
    @mask-click="answer(id, 'onClose')"
  >
    <div style="white-space: pre-wrap"><Render :value="p.content" /></div>
    <template v-if="p.action" #action><Render :value="p.action" /></template>
  </UiModal>
</template>
