<template>
  <details v-if="project" class="art-note">
    <summary><Palette :size="15" />{{ t('handoffDesk.art') }} · {{ t('handoffDesk.title') }}</summary>
    <select v-if="kinds.length > 1" v-model="selection" :aria-label="t('handoffDesk.artType')">
      <option v-for="key in kinds" :key="key" :value="key">{{ t('handoffDesk.kinds.' + key) }}</option>
    </select>
    <p>{{ t('handoffDesk.artLead') }}</p>
    <textarea v-if="prompt === undefined" v-model="draft" maxlength="4000" rows="2"
      :placeholder="t('handoffDesk.ask')" :aria-label="t('handoffDesk.ask')" />
    <details v-show="!standalone" v-if="available.length" class="excerpts">
      <summary>{{ t('handoffDesk.scene.select') }} · {{ selected.length + contextLines.length }}</summary>
      <small>{{ t('handoffDesk.scene.guide') }}</small>
      <div v-for="field in available" :key="field">
        <label>
          <input type="checkbox" v-model="selected" :value="field" />
          {{ t('handoffDesk.scene.' + field) }}
        </label>
        <template v-if="selected.includes(field)">
          <textarea v-model="drafts[field]" rows="2" :aria-label="t('handoffDesk.scene.' + field)"
            :maxlength="limits[field]" />
          <small v-if="(scene?.[field]?.length ?? 0) > limits[field]">{{ t('handoffDesk.scene.shortened') }}</small>
        </template>
      </div>
      <div v-for="(line,index) in nearby" :key="index">
        <label>
          <input type="checkbox" v-model="contextLines" :value="index" />
          {{ t('handoffDesk.scene.prior', { n:nearby.length-index }) }}
        </label>
        <textarea v-if="contextLines.includes(index)" v-model="nearby[index]" maxlength="500" rows="2"
          :aria-label="t('handoffDesk.scene.prior', { n:nearby.length-index })" />
        <small v-else class="sample">{{ line }}</small>
        <small v-if="(scene?.nearbyDialogue?.[index]?.length ?? 0) > 500">{{ t('handoffDesk.scene.shortened') }}</small>
      </div>
    </details>
    <details ref="picker" v-show="!standalone" v-if="!textOnly && (choices.length || branchUncertain)" class="excerpts">
      <summary>{{ t('handoffDesk.scene.pictures') }} · {{ orderedPictures.length }}</summary>
      <small v-if="branchUncertain">{{ t('handoffDesk.scene.fork') }}</small>
      <small v-if="choices.length">{{ t('handoffDesk.scene.order') }}</small>
      <div class="pictures">
        <button v-for="picture in choices" :key="picture.assetId" :data-picture="picture.assetId" type="button"
          :aria-pressed="picked.includes(picture.assetId)"
          :disabled="!picked.includes(picture.assetId) && orderedPictures.length + (references?.length ?? 0) >= 10"
          @click="togglePicture(picture.assetId)">
          <img loading="lazy" :src="picture.thumbnail" alt="" />
          <span>{{ t('artProof.' + picture.role) }} · {{ picture.title }}</span>
          <b v-if="picked.includes(picture.assetId)">{{ picked.indexOf(picture.assetId) + 1 }}</b>
        </button>
      </div>
    </details>
    <small v-if="description" class="scope">{{ t(standalone ? 'handoffDesk.standaloneScope' : 'handoffDesk.projectScope') }}</small>
    <div class="buttons">
      <button type="button" :disabled="!description" @click="copy"><Copy :size="14" />
        {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
      </button>
      <button type="button" :aria-expanded="expanded" @click="expanded = !expanded">{{ t('handoffDesk.preview') }}</button>
    </div>
    <label v-if="expanded || standalone" class="independent">
      <input type="checkbox" v-model="standalone" />
      {{ t('handoffDesk.standalone') }}
    </label>
    <textarea v-if="expanded" rows="7" readonly :value="brief" @focus="selectText" :aria-label="t('handoffDesk.preview')" />
    <ArtProof v-if="description && !standalone" v-model:text-only="textOnly" :project="project" :jobs="[job]">
      <template #revise="{ id }">
        <button v-if="picked.includes(id)" type="button" @click="revisit(id)">{{ t('artProof.revisit') }}</button>
      </template>
    </ArtProof>
    <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Copy, Palette } from '@lucide/vue';
import type { PresentationReferenceDescriptor } from '@/services/presentationService';
import type { ScenePicture } from '@/utils/sceneArtReferences';
import { useBriefCopy } from '@/composables/useBriefCopy';
import ArtProof from './ArtProof.vue';
import { artRequest, useArtBrief, type ArtKind } from '@/composables/useArtBrief';

const limits = { sceneName:200, sceneIntro:1600, sceneConception:1600, nodeText:1000 };
type SceneField = keyof typeof limits;
const props = defineProps<{
  project?: string | null;
  kinds: readonly [ArtKind, ...ArtKind[]];
  prompt?: string;
  pictures?: ScenePicture[];
  branchUncertain?: boolean;
  scene?: Partial<Record<SceneField,string>> & { nearbyDialogue?:string[] };
  characterIds?: string[];
  references?: PresentationReferenceDescriptor[];
}>();
const { t } = useI18n();
const prepare = useArtBrief();
const draft = ref('');
const selection = ref(props.kinds[0]);
const kind = computed(() => props.kinds.includes(selection.value) ? selection.value : props.kinds[0]);
const description = computed(() => (props.prompt ?? draft.value).trim());
const textOnly = ref(false);
const ids = computed(() => ['character_sprite', 'scene_illustration'].includes(kind.value) ? props.characterIds : []);
const choices = computed(() => (props.pictures ?? []).filter(picture =>
  (picture.role !== 'character' || kind.value === 'scene_illustration') &&
  !props.references?.some(ref => ref.assetId === picture.assetId)));
const picked = ref<string[]>([]);
const picker = ref<HTMLDetailsElement>();
function revisit(id:string) {
  const panel = picker.value;
  if (!panel) return;
  panel.open = true;
  const button = Array.from(panel.querySelectorAll<HTMLButtonElement>('button[data-picture]'))
    .find(item => item.dataset.picture === id);
  button?.focus();
}
const orderedPictures = computed(() => picked.value.flatMap(id => {
  const match = choices.value.find(item => item.assetId === id);
  return match ? [{ assetId:id, role:match.role }] : [];
}));
function togglePicture(id:string) {
  picked.value = picked.value.includes(id) ? picked.value.filter(key => key !== id) : [...picked.value,id];
}
watch([kind, textOnly, () => JSON.stringify(choices.value)], () => { picked.value = []; }, {flush:'sync'});
const available = computed(() => (Object.keys(limits) as SceneField[]).filter(key => props.scene?.[key]?.trim()));
const selected = ref<SceneField[]>([]);
const nearby = ref<string[]>([]);
const contextLines = ref<number[]>([]);
const opening = (text:string,limit:number) => text.slice(0,limit).replace(/[\uD800-\uDBFF]$/, '');
const drafts = ref<Partial<Record<SceneField,string>>>({});
// 切换作品或叙事节点后，不沿用上一次的原文授权。
watch([() => props.project, () => props.scene], () => {
  picked.value = [];
  selected.value = [];
  contextLines.value = [];
  nearby.value = props.scene?.nearbyDialogue?.slice(-8).map(line => opening(line,500)) ?? [];
  drafts.value = {};
  for (const key of available.value) {
    drafts.value[key] = opening(props.scene?.[key] ?? '', limits[key]);
  }
}, { immediate:true, deep:true, flush:'sync' });
const job = computed(() => {
  const request = artRequest(kind.value, description.value, ids.value, [...(props.references ?? []), ...orderedPictures.value], textOnly.value);
  for (const key of selected.value) {
    const text = drafts.value[key]?.trim();
    if (text) request[key] = text;
  }
  const lines = nearby.value.filter((line,index) => contextLines.value.includes(index) && line.trim());
  if (lines.length) request.nearbyDialogue = lines;
  return request;
});
const standalone = ref(false);
const brief = computed(() => prepare(standalone.value ? null : props.project || '', job.value));
const { expanded, copied, manual, selectText, copy } = useBriefCopy(brief);
watch(() => props.project, () => {
  draft.value = '';
  textOnly.value = false;
  selection.value = props.kinds[0];
  expanded.value = false;
});
</script>

<style scoped>
.scope { display:block; margin-top:.55em; overflow-wrap:anywhere; }
.independent { display:flex; align-items:center; gap:.55em; cursor:pointer; padding-block:.35em; color:var(--spark-text); }
.independent input { accent-color:var(--spark-revision-mark); }
.pictures { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,125px),1fr)); gap:.5em; }
.pictures button { display:grid; grid-template-rows:5.5em 1fr; gap:.25em; position:relative; padding:.35em;
  border:1px solid transparent; border-radius:.5em; text-align:start; min-width:0; overflow-wrap:anywhere; }
.pictures img { width:100%; height:100%; object-fit:contain; }
.pictures button:focus-visible { outline:2px solid var(--spark-revision-mark); outline-offset:2px; }
.pictures button:hover,.pictures button[aria-pressed=true] { background:var(--spark-revision-wash); }
.pictures button[aria-pressed=true] { border-color:var(--spark-revision-mark); }
.pictures b { position:absolute; top:.25em; right:.25em; background:var(--spark-revision-paper);
  min-width:1.7em; text-align:center; border-radius:50%; }
.excerpts { padding:.45em 0; border-block:1px solid var(--spark-revision-rule); }
.excerpts .sample { overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
.excerpts small { display:block; margin:.3em 0; }
.excerpts label { display:flex; align-items:center; gap:.55em; cursor:pointer; color:var(--spark-text); padding:.3em 0; }
.excerpts input { accent-color:var(--spark-revision-mark); }
.art-note { min-width:0; margin-block:8px; color:var(--spark-text-muted); line-height:1.65; font-size:14px; }
.art-note[open] { padding:8px 12px; background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
summary, button { cursor:pointer; color:var(--spark-revision-mark); font:inherit; }
summary svg, button svg { display:inline; vertical-align:middle; margin-inline-end:5px; }
button:disabled { opacity:.5; cursor:default; }
.buttons { display:flex; gap:14px; flex-wrap:wrap; }
button { padding:6px 0; }
p { margin-block:6px; }
textarea,select { font:inherit; color:var(--spark-text); border:1px solid var(--spark-revision-rule); border-radius:6px;
  background:var(--spark-revision-paper); padding:6px; max-width:100%; margin-top:6px; }
textarea { width:100%; box-sizing:border-box; resize:vertical; }
</style>
