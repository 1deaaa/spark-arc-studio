<template>
  <details class="shots" :open="orphans.length > 0 || needsReview > 0">
    <summary>{{ t('shots.title') }} · {{ shots.length }}
      <b v-if="orphans.length">{{ t('shots.unbound') }} {{ orphans.length }}</b>
      <b v-if="needsReview">{{ t('shots.review') }} {{ needsReview }}</b>
    </summary>
    <div class="timeline" :aria-label="t('shots.title')">
      <button v-for="(row, index) in rows" :key="row.id" :aria-pressed="current === index" :title="row.text"
        @click="emit('seek', index)">
        {{ index + 1 }}
        <span v-for="key in tracks" :key="key" :class="[key, { on: bound.get(row.id)?.[key] }]"></span>
      </button>
    </div>
    <p v-if="row">{{ row.text }}</p>
    <p v-if="shot && shot.caption !== row?.text" class="warning">
      {{ t('shots.was') }} {{ shot.caption }}
      <button :disabled="busy" @click="update({ ...shot, caption: row!.text })">{{ t('shots.accept') }}</button>
    </p>
    <ExcerptImageBoard v-if="row" ref="board" :rows="rows" :current="current" :shots="shots" :busy="busy"
      :fork="fork" :assets="images" :base="payload?.assetBaseUrl" @change="applyBoard">
      <button class="upload" :disabled="busy" @click="candidatePicker?.click()">{{ t('frameBoard.upload') }}</button>
      <input ref="candidatePicker" hidden type="file" accept="image/png,image/jpeg,image/webp" @change="pick(true)" />
    </ExcerptImageBoard>
    <div v-if="row" class="tracks">
      <label v-for="key in tracks" :key="key">
        <span :class="key">{{ t(`shots.${key}`) }}</span>
        <select :value="shot?.[key] || ''" :disabled="busy || (!shot && shots.length >= 128)"
          @change="setCue(key, ($event.target as HTMLSelectElement).value)">
          <option value="">{{ t('shots.inherit') }}</option>
          <option v-if="key !== 'bg'" value="clear">{{ t('shots.clear') }}</option>
          <option v-if="missing(key)" :value="shot?.[key] || ''">{{ t('shots.missing') }} · {{ shot?.[key] }}</option>
          <option v-for="asset in choices[key]" :key="asset.id" :value="asset.id">{{ asset.title || asset.id }}</option>
        </select>
      </label>
    </div>
    <input ref="picker" hidden type="file" accept="image/png,image/jpeg,image/webp" @change="pick(false)" />
    <button v-if="row" class="upload" :disabled="busy || (!shot && shots.length >= 128)" @click="picker?.click()">{{ t('shots.upload') }}</button>
    <p v-if="error" role="alert">{{ t('shots.failed') }}</p>
    <p v-else-if="payload && !tracks.some(k => choices[k].length)">{{ t('shots.empty') }}</p>
    <p v-if="orphans.length">{{ t('shots.reconnect') }}</p>
    <div v-for="orphan in orphans" :key="shots.indexOf(orphan)" class="orphan">
      <strong>{{ orphan.caption }}</strong>
      <small>{{ describe(orphan) }}</small>
      <button :disabled="busy || !!shot || !row" @click="bind(orphan)">{{ t('shots.bind') }}</button>
      <button :disabled="busy" @click="remove(orphan)">{{ t('shots.remove') }}</button>
    </div>
  </details>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { describeShot, shotTracks, type ExcerptShot, type ShotKey } from '@/services/excerptScene';
import ExcerptImageBoard from './ExcerptImageBoard.vue';
import { indexPresentationAssets, presentationAssetUrl } from '@/utils/playerPresentation';
import type { PresentationPayload } from '@/services/presentationService';

const props = defineProps<{
  shots: ExcerptShot[]; rows: { id: number; text: string }[]; current: number;
  busy: boolean; fork: boolean; payload?: PresentationPayload; error: boolean;
}>();
const emit = defineEmits<{ seek: [index: number]; change: [shots: ExcerptShot[]]; upload: [file: File, row: number, candidate: boolean] }>();
const { t } = useI18n();
const picker = ref<HTMLInputElement>();
const board = ref<InstanceType<typeof ExcerptImageBoard>>();
const candidatePicker = ref<HTMLInputElement>();
function applyBoard(shots: ExcerptShot[]) {
  emit('change', shots);
  emit('seek', props.current);
}
function pick(candidate: boolean) {
  const input = candidate ? candidatePicker.value : picker.value;
  const file = input?.files?.[0];
  if (input) input.value = '';
  if (file && row.value && !props.busy) emit('upload', file, row.value.id, candidate);
}
const tracks = Object.keys(shotTracks) as ShotKey[];
const assets = computed(() => props.payload?.manifest?.assets ?? {});
const resolve = computed(() => indexPresentationAssets(assets.value));
const choices = computed(() => {
  const list = Object.values(assets.value);
  const options = (key: ShotKey) => list.filter(a => a && /^[\p{L}\p{N}_.-]{1,128}$/u.test(a.id)
    && resolve.value(a.id, shotTracks[key]) === a);
  return { bg: options('bg'), sprite: options('sprite'), illustration: options('illustration') };
});
const images = computed(() => [...choices.value.bg, ...choices.value.illustration]
  .filter(asset => asset.id !== 'clear' && presentationAssetUrl(asset, props.payload?.assetBaseUrl)));
const bound = computed(() => new Map(props.shots.map(item => [item.line, item])));
const orphans = computed(() => props.shots.filter(item => item.line === null));
const needsReview = computed(() => props.rows.filter(item => {
  const cue = bound.value.get(item.id);
  return cue && cue.caption !== item.text;
}).length);
const row = computed(() => props.rows[props.current]);
const shot = computed(() => row.value && bound.value.get(row.value.id));

function missing(key: ShotKey) {
  const id = shot.value?.[key];
  return id && id !== 'clear' && !choices.value[key].some(a => a.id === id);
}
function describe(item: ExcerptShot) {
  return describeShot(item, resolve.value);
}
function update(next: ExcerptShot) {
  const keep = props.shots.filter(item => item !== shot.value);
  if (tracks.some(key => next[key])) keep.push(next);
  emit('change', keep);
}
function setCue(key: ShotKey, value: string) {
  if (!row.value) return;
  const next = shot.value ?? { line: row.value.id, caption: row.value.text };
  update({ ...next, [key]: value || null });
  emit('seek', props.current);
}
defineExpose({ selectCandidate: (id: string) => board.value?.select(id), setBackground: (id: string) => setCue('bg', id) });
function bind(item: ExcerptShot) {
  if (!row.value || shot.value) return;
  const line = row.value.id;
  emit('change', props.shots.map(s => s === item ? { ...s, line } : s));
  emit('seek', props.current);
}
function remove(item: ExcerptShot) {
  emit('change', props.shots.filter(s => s !== item));
}
</script>

<style scoped>
.shots { background: color-mix(in srgb, var(--spark-text) 4%, var(--spark-revision-paper)); border-radius: 10px; padding: 12px; font-size: 13px; }
summary { cursor: pointer; font-weight: 600; }
b, .warning, [role=alert] { color: var(--spark-revision-cut); }
.timeline { display: flex; gap: 4px; margin-top: 12px; overflow: auto; padding-bottom: 4px; }
button, select { color: inherit; background: var(--spark-revision-paper); font: inherit; border: 1px solid var(--spark-revision-rule); padding: 6px 8px; border-radius: 5px; cursor: pointer; }
.upload { margin-top: 8px; }
button:disabled { opacity: .5; cursor: default; }
.timeline button { flex: 1 0 38px; max-width: 72px; }
.timeline button[aria-pressed=true] { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
.timeline span { display: block; height: 4px; background: var(--spark-revision-rule); margin-top: 3px; border-radius: 2px; }
.bg { --track: var(--spark-stage-blue); }
.sprite { --track: var(--spark-stage-lilac); }
.illustration { --track: var(--spark-stage-rose); }
.timeline .on { background: var(--track); }
.tracks, .orphan { display: grid; gap: 6px; }
.tracks label { display: grid; grid-template-columns: 1fr 2fr; align-items: center; gap: 6px; }
.tracks span { border-inline-start: 4px solid var(--track); padding-inline-start: 6px; }
select { min-width: 0; width: 100%; }
.orphan { grid-template-columns: 1fr 1fr; margin-top: 12px; }
.orphan strong, .orphan small { grid-column: 1 / -1; }
p { margin: 8px 0; }
</style>
