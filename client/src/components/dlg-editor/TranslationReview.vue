<template>
  <details class="translation">
    <summary>{{ t('retakes.exchange') }}</summary>
    <small>{{ t('retakes.rules') }}</small>
    <button type="button" :disabled="disabled" @click="exportForm">{{ t('retakes.template') }}</button>
    <button type="button" :disabled="disabled" @click="picker?.click()">{{ t('retakes.import') }}</button>
    <input ref="picker" type="file" accept="application/json,.json" hidden @change="read" />
    <p v-if="error" role="alert">{{ t('retakes.invalid') }}</p>
    <template v-if="suggestions.length">
      <small>{{ t('retakes.confirm') }}</small>
      <label v-for="{id, row, edit} in suggestions" :key="id">
        <input type="checkbox" v-model="selected" :value="id" :disabled="disabled" />
        <span>
          <b>{{ row.language }} · {{ recordingTrackTitle(row.track,t) }} · {{ (row.index ?? 0)+1 }}</b>
          <del>{{ row.previousSpeaker }} {{ row.previous }}</del>
          <span>{{ row.speaker }} {{ row.source }}</span>
          <del v-if="row.translation">{{ row.translation }}</del>
          <ins>{{ edit.translation }}</ins>
          <small v-if="row.recording">{{ t('retakes.voice') }}</small>
        </span>
      </label>
      <button type="button" :disabled="disabled || !selected.length || selected.length>512" @click="accept">
        {{ t('retakes.apply',{n:selected.length}) }}
      </button>
      <button type="button" :disabled="disabled" @click="clear">{{ t('common.cancel') }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import { ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { downloadBlob } from '@/utils/downloadBlob';
import { maxSheetBytes, recordingTrackTitle, returnedTranslations, translationForm,
  type Retake, type TranslationRequest } from '@/services/recordingSheet';
import type { SavedExcerpt } from '@/services/excerptDrafts';

const props = defineProps<{ item: SavedExcerpt; rows: Retake[]; disabled: boolean }>();
const emit = defineEmits<{ accept: [request: TranslationRequest] }>();
const { t } = useI18n();
const picker = ref<HTMLInputElement>();
const suggestions = shallowRef<ReturnType<typeof returnedTranslations>>([]);
const selected = ref<string[]>([]);
const error = ref(false);
let generation = 0;

function clear() {
  generation++;
  selected.value = [];
  suggestions.value = [];
  error.value = false;
}
watch([() => props.item, () => props.rows], clear);
function exportForm() {
  const data = translationForm(props.item, props.rows);
  downloadBlob(new Blob([JSON.stringify(data, null, 2)], { type:'application/json' }), 'SparkArc.translations.json');
}
async function read() {
  const input = picker.value;
  const file = input?.files?.[0];
  if (!file || !input || props.disabled) return;
  input.value = '';
  clear();
  const token = generation;
  try {
    if (file.size > maxSheetBytes) throw new Error('size');
    const text = await file.text();
    if (token === generation) suggestions.value = returnedTranslations(text, props.item, props.rows);
  } catch {
    if (token === generation) error.value = true;
  }
}
function accept() {
  const approved = new Set(selected.value);
  const edits = suggestions.value.filter(s => approved.has(s.id)).map(s => s.edit);
  if (!props.disabled && edits.length && edits.length <= 512) {
    emit('accept',{ action:'translations', excerpt:props.item.id, edits });
  }
}
</script>

<style scoped>
.translation { border-block:1px solid var(--spark-revision-rule); padding-block:6px; margin-block:8px; }
button, summary { cursor:pointer; color:var(--spark-revision-mark); padding-block:6px; }
button { margin-inline-end:16px; }
label { display:flex; align-items:flex-start; gap:10px; margin-block:10px; cursor:pointer; }
input { accent-color:var(--spark-revision-mark); margin-top:6px; }
span, small, del, ins { display:block; white-space:pre-wrap; }
small, del { color:var(--spark-text-muted); }
ins { color:var(--spark-revision-mark); text-decoration:none; }
</style>
