<template>
  <section ref="panel" class="shots">
    <strong>{{ t('shots.title') }} · {{ shots.length }}
      <b v-if="orphans.length">{{ t('shots.unbound') }} {{ orphans.length }}</b>
      <b v-if="needsReview">{{ t('shots.review') }} {{ needsReview }}</b>
    </strong>
    <div class="timeline" :aria-label="t('shots.title')">
      <button v-for="(row, index) in rows" :key="row.id" :aria-pressed="current === index" :title="row.text"
        @click="emit('seek', index)">
        <LockKeyhole v-if="locks.includes(row.id)" :size="12" :aria-label="t('frameLock.fixed')" /> {{ index + 1 }}
        <span v-for="key in tracks" :key="key" :class="[key, { on: bound.get(row.id)?.[key] }]"></span>
      </button>
    </div>
    <div v-if="row" ref="frame" tabindex="-1" class="focus">
      <p>{{ row.text }}</p>
      <button :disabled="busy || (!activeLock && protectedFrames.length >= 128)"
        :aria-pressed="activeLock" @click="toggleLock">
        <LockKeyhole :size="14" /> {{ t(activeLock ? 'frameLock.release' : 'frameLock.protect') }}
      </button>
    </div>
    <p v-if="row && !activeLock && locks.includes(row.id)">{{ t('frameLock.pending') }}</p>
    <p v-else-if="activeLock">{{ t('frameLock.help') }}</p>
    <button class="warning" v-if="blocked >= 0" @click="emit('seek',blocked)">{{ t('frameLock.blocked',{n:blocked+1}) }}</button>
    <slot v-if="row" :row="row" />
    <p v-if="shot && shot.caption !== row?.text" class="warning">
      {{ t('shots.was') }} {{ shot.caption }}
      <button :disabled="busy" @click="update({ ...shot, caption: row!.text })">{{ t('shots.accept') }}</button>
    </p>
    <ExcerptImageBoard v-if="row" :rehearsal="rehearsal" :project="project" ref="board" :rows="rows" :current="current" :shots="shots" :busy="busy"
      :locks="locks" :fork="fork" :assets="images" @seek="emit('seek',$event)" :base="payload?.assetBaseUrl" @change="applyBoard">
      <ArtHandoff :project="project" :kinds="['background']" :scene="sceneText" :pictures="pictures" />
      <LocalFrameProof v-if="project" :key="project" :busy="busy" @upload="uploadCandidate" v-slot="{ src, focus }">
        <ImageTrial v-if="rehearsal && localPlan" :rehearsal="rehearsal" :rows="rows" :current="current"
          :locks="locks" :original="frames" :proposed="localPlan.shots" track="bg"
          :local="{ id:localId, url:src, focus }" />
      </LocalFrameProof>
    </ExcerptImageBoard>
    <p v-if="dangling.length" class="warning">{{ t('shots.missing') }} · {{ dangling.join(' · ') }}</p>
    <details v-if="row">
      <summary>{{ t('frameLock.tracks') }}</summary>
      <div class="tracks">
        <label v-for="key in tracks" :key="key">
          <span :class="key">{{ t(`shots.${key}`) }}</span>
          <select :value="shot?.[key] || ''" :disabled="busy || (!shot && shots.length >= 128)"
            @change="selectCue(key, $event.target as HTMLSelectElement)">
            <option value="">{{ t('shots.inherit') }}</option>
            <option v-if="key !== 'bg'" value="clear">{{ t('shots.clear') }}</option>
            <option v-if="missing(key)" :value="shot?.[key] || ''">{{ t('shots.missing') }} · {{ shot?.[key] }}</option>
            <option v-for="asset in choices[key]" :key="asset.id" :value="asset.id">{{ asset.title || asset.id }}</option>
          </select>
        </label>
      </div>
      <input ref="picker" hidden type="file" accept="image/png,image/jpeg,image/webp" @change="pick" />
      <button v-if="row" class="upload" :disabled="busy || (!shot && shots.length >= 128)" @click="picker?.click()">{{ t('shots.upload') }}</button>
    </details>
    <p v-if="error" role="alert">{{ t('shots.failed') }}</p>
    <p v-else-if="payload && !tracks.some(k => choices[k].length)">{{ t('shots.empty') }}</p>
    <p v-if="orphans.length">{{ t('shots.reconnect') }}</p>
    <div v-for="orphan in orphans" :key="shots.indexOf(orphan)" class="orphan" :data-detached="shots.indexOf(orphan)" tabindex="-1">
      <strong>{{ orphan.caption }}</strong>
      <small>{{ describe(orphan) }}</small>
      <button :disabled="busy || !!shot || !row" @click="bind(orphan)">{{ t('shots.bind') }}</button>
      <button :disabled="busy" @click="remove(orphan)">{{ t('shots.remove') }}</button>
    </div>
  </section>
</template>

<script setup lang="ts">
import LocalFrameProof from './LocalFrameProof.vue';
import ArtHandoff from '@/components/share/ArtHandoff.vue';
import { LockKeyhole } from '@lucide/vue';
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { sceneArtReferences } from '@/utils/sceneArtReferences';
import { excerptFrames, planExcerptImage, excerptArtSource, affectedLock, describeShot, shotTracks, type ExcerptShot, type ShotKey } from '@/services/excerptScene';
import ImageTrial, {type ImageRehearsal} from './ImageTrial.vue';
import { newRequestId } from '@/utils/requestId';
import ExcerptImageBoard from './ExcerptImageBoard.vue';
import { indexPresentationAssets, presentationAssetUrl } from '@/utils/playerPresentation';
import type { FrameFocus, PresentationPayload } from '@/services/presentationService';

const props = defineProps<{
  rehearsal?:ImageRehearsal;
  storedLocks:number[]; shots: ExcerptShot[]; rows: { id: number; text: string }[]; current: number;
  project?:string; busy: boolean; fork: boolean; payload?: PresentationPayload; error: boolean;
}>();
const emit = defineEmits<{ seek: [index: number]; change: [shots: ExcerptShot[]]; upload: [file: File, row: number, candidate: boolean, focus?: FrameFocus] }>();
const { t } = useI18n();
// 本机候选只传给试演，不注册到素材清单，也不交给应用与保存入口。
const localId = computed(() => 'preview-' + newRequestId());
const frames = computed(() => excerptFrames(props.rows,props.shots));
const localPlan = computed(() => planExcerptImage(props.rows,props.shots,props.current,'bg',localId.value));
const protectedFrames = defineModel<number[]>('protectedFrames',{required:true});
const locks = computed(()=>[...new Set([...props.storedLocks,...protectedFrames.value])]);
const blocked = ref(-1);
watch([locks,()=>props.current,()=>props.shots],()=>{blocked.value=-1;});
const activeLock = computed(()=>!!row.value && protectedFrames.value.includes(row.value.id));
function toggleLock() {
  if (!row.value || props.busy) return;
  const id = row.value.id;
  protectedFrames.value = activeLock.value ? protectedFrames.value.filter(line=>line!==id) : [...protectedFrames.value,id];
}
const picker = ref<HTMLInputElement>();
const board = ref<InstanceType<typeof ExcerptImageBoard>>();
function applyBoard(shots: ExcerptShot[]) {
  if (updateShots(shots)) emit('seek', props.current);
}
function updateShots(shots:ExcerptShot[]) {
  blocked.value = affectedLock(props.rows,props.shots,shots,locks.value);
  if (blocked.value >= 0) return false;
  emit('change',shots);
  return true;
}
function uploadCandidate(file: File, focus?: FrameFocus) {
  if (row.value && !props.busy) emit('upload', file, row.value.id, true, focus);
}
function pick() {
  const input = picker.value;
  const file = input?.files?.[0];
  if (input) input.value = '';
  if (file && row.value && !props.busy) emit('upload', file, row.value.id, false);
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
const images = computed(() => [...choices.value.bg, ...choices.value.illustration, ...choices.value.sprite]
  .filter(asset => asset.id !== 'clear' && presentationAssetUrl(asset, props.payload?.assetBaseUrl)));
const bound = computed(() => new Map(props.shots.map(item => [item.line, item])));
const orphans = computed(() => props.shots.filter(item => item.line === null));
const needsReview = computed(() => props.rows.filter(item => {
  const cue = bound.value.get(item.id);
  return cue && cue.caption !== item.text;
}).length);
const row = computed(() => props.rows[props.current]);
const sceneText = computed(() => ({
  nodeText: row.value?.text ?? '',
  nearbyDialogue: props.rows.slice(Math.max(0,props.current - 2),props.current).map(line => line.text),
}));
const pictures = computed(() => {
  if (!props.project || !props.payload || props.error) return [];
  const source = excerptArtSource(props.rows, props.shots, props.current);
  return sceneArtReferences(assets.value, { ...source, sprite:'', cast:[] }, props.project);
});
const shot = computed(() => row.value && bound.value.get(row.value.id));

const dangling = computed(()=>!props.payload ? [] : [...new Set(props.shots.flatMap(s=>tracks.flatMap(key=>{
  const id=s[key];
  return id && id!=='clear' && !resolve.value(id,shotTracks[key]) ? [id] : [];
})))]);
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
  return updateShots(keep);
}
function selectCue(key:ShotKey, input:HTMLSelectElement) {
  if (!setCue(key,input.value)) input.value = shot.value?.[key] || '';
}
function setCue(key: ShotKey, value: string) {
  if (!row.value) return false;
  const next = shot.value ?? { line: row.value.id, caption: row.value.text };
  const changed = update({ ...next, [key]: value || null });
  if (changed) emit('seek', props.current);
  return changed;
}
const frame=ref<HTMLElement>();
const panel=ref<HTMLElement>();
function focusDetached(index:number) {
  panel.value?.querySelector<HTMLElement>('[data-detached="'+index+'"]')?.focus();
}
defineExpose({ focusDetached, focusFrame: () => frame.value?.focus(), selectCandidate: (id: string) => board.value?.select(id), setBackground: (id: string) => setCue('bg', id) });
function bind(item: ExcerptShot) {
  if (!row.value || shot.value) return;
  const line = row.value.id;
  if (updateShots(props.shots.map(s => s === item ? { ...s, line } : s))) emit('seek', props.current);
}
function remove(item: ExcerptShot) {
  emit('change', props.shots.filter(s => s !== item));
}
</script>

<style scoped>
.orphan:focus,.focus:focus {outline:1px dashed var(--spark-revision-mark);outline-offset:3px;scroll-margin-block:16px}
.shots { min-width:0; font-size:14px; overflow-wrap:anywhere; }
.focus { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }
.focus button { display:flex; align-items:center; gap:6px; }
.focus button[aria-pressed=true] { color:var(--spark-revision-mark); background:var(--action-paper); }
details { padding:10px 0; border-block:1px solid var(--spark-revision-rule); }
summary { cursor:pointer; color:var(--spark-revision-mark); }
.tracks { margin-top:12px; }
.timeline svg { display:inline; }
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
