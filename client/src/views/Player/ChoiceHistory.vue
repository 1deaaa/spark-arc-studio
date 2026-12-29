<template>
  <dialog ref="panel" aria-labelledby="fork-title" @click.self="panel?.close()">
    <section>
      <header>
        <h2 id="fork-title"><GitFork :size="20" />{{ t('forks.title') }}</h2>
        <button type="button" :aria-label="t('playtest.close')" @click="panel?.close()"><X :size="19"/></button>
      </header>
      <p>{{ t('forks.hint') }}</p>
      <div v-if="recording" class="record">
        {{ t('choiceTrail.active') }}
        <button type="button" @click="emit('clear')">{{ t('choiceTrail.clear') }}</button>
      </div>
      <ol reversed>
        <li v-for="(row, index) in reversed" :key="index">
          <button type="button" :disabled="recording" @click="choose(entries.length - index - 1)">
            <small>{{ row.scene }}</small>
            <span v-if="row.question">{{ row.question }}</span>
            <strong><CornerDownRight :size="16" />{{ row.answer || t('forks.number',{n:row.via+1}) }}</strong>
          </button>
        </li>
      </ol>
    </section>
  </dialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { CornerDownRight, GitFork, X } from '@lucide/vue';
import { useI18n } from 'vue-i18n';

const props = defineProps<{
  entries: {scene:string;question:string;answer:string;via:number}[];
  recording: boolean;
}>();
const emit = defineEmits<{ return:[index:number]; clear:[] }>();
const { t } = useI18n();
const panel = ref<HTMLDialogElement>();
const reversed = computed(() => props.entries.slice().reverse());
function choose(index:number) {
  if (props.recording) return;
  panel.value?.close();
  emit('return',index);
}
defineExpose({ open() {
  panel.value?.showModal();
  if (panel.value) panel.value.scrollTop = 0;
} });
</script>

<style scoped>
dialog {
  margin:auto; width:min(29rem,92vw); max-height:80dvh; overflow:auto; overscroll-behavior:contain;
  padding:0; border:1px solid var(--accent-glow); border-radius:18px 9px 22px 10px;
  color:var(--text-color); background:var(--bg-color); font:inherit;
}
dialog::backdrop { background:color-mix(in srgb,var(--bg-color) 78%,transparent); }
section { padding:1rem 1.2rem; background:radial-gradient(ellipse at 6% 0%,var(--accent-glow),transparent 17rem); }
header, h2, .record { display:flex; gap:.5rem; align-items:center; justify-content:space-between; }
h2 { font:inherit; font-size:1.2em; margin:0; }
p { margin:.35rem 0 .85rem; font-size:.9em; line-height:1.6; }
button { background:none; font:inherit; color:inherit; border:0; min-height:42px; min-width:42px; cursor:pointer; }
button:focus-visible { outline:2px solid var(--accent-color); outline-offset:2px; }
button:disabled { opacity:.6; cursor:default; }
ol { margin:0; padding-inline-start:1.7em; }
li::marker { color:var(--accent-color); font-variant-numeric:tabular-nums; }
li button { width:100%; padding:.7rem .45rem; line-height:1.65; text-align:start;
  border-top:1px solid var(--accent-glow); overflow-wrap:anywhere; }
li button:enabled:hover { background:linear-gradient(102deg,var(--accent-glow),transparent); }
small, span, strong { display:block; }
small, strong, .record button { color:color-mix(in srgb,var(--accent-color) 62%,var(--text-color)); }
strong svg { display:inline; vertical-align:middle; margin-inline-end:.45em; }
</style>
