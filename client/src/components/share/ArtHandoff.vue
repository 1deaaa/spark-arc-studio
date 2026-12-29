<template>
  <details v-if="project" class="art-note">
    <summary><Palette :size="15" />{{ t('handoffDesk.art') }} · {{ t('handoffDesk.title') }}</summary>
    <select v-if="kinds.length > 1" v-model="selection" :aria-label="t('handoffDesk.artType')">
      <option v-for="key in kinds" :key="key" :value="key">{{ t('handoffDesk.kinds.' + key) }}</option>
    </select>
    <p>{{ t('handoffDesk.artLead') }}</p>
    <textarea v-if="prompt === undefined" v-model="draft" maxlength="4000" rows="2"
      :placeholder="t('handoffDesk.ask')" :aria-label="t('handoffDesk.ask')" />
    <details v-if="available.length" class="excerpts">
      <summary>{{ t('handoffDesk.scene.select') }} · {{ selected.length }}</summary>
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
    </details>
    <div class="buttons">
      <button type="button" :disabled="!description" @click="copy"><Copy :size="14" />
        {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
      </button>
      <button type="button" :aria-expanded="expanded" @click="expanded = !expanded">{{ t('handoffDesk.preview') }}</button>
    </div>
    <textarea v-if="expanded" rows="7" readonly :value="brief" @focus="selectText" :aria-label="t('handoffDesk.preview')" />
    <ArtProof v-if="description" v-model:text-only="textOnly" :project="project" :jobs="[job]" />
    <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Copy, Palette } from '@lucide/vue';
import type { PresentationReferenceDescriptor } from '@/services/presentationService';
import { useBriefCopy } from '@/composables/useBriefCopy';
import ArtProof from './ArtProof.vue';
import { artRequest, useArtBrief, type ArtKind } from '@/composables/useArtBrief';

const limits = { sceneName:200, sceneIntro:1600, sceneConception:1600, nodeText:1000 };
type SceneField = keyof typeof limits;
const props = defineProps<{
  project?: string | null;
  kinds: readonly [ArtKind, ...ArtKind[]];
  prompt?: string;
  scene?: Partial<Record<SceneField,string>>;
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
const available = computed(() => (Object.keys(limits) as SceneField[]).filter(key => props.scene?.[key]?.trim()));
const selected = ref<SceneField[]>([]);
const drafts = ref<Partial<Record<SceneField,string>>>({});
// 切换作品或叙事节点后，不沿用上一次的原文授权。
watch([() => props.project, () => props.scene], () => {
  selected.value = [];
  drafts.value = {};
  for (const key of available.value) {
    drafts.value[key] = (props.scene?.[key] ?? '').slice(0, limits[key]).replace(/[\uD800-\uDBFF]$/, '');
  }
}, { immediate:true, deep:true, flush:'sync' });
const job = computed(() => {
  const request = artRequest(kind.value, description.value, ids.value, props.references, textOnly.value);
  for (const key of selected.value) {
    const text = drafts.value[key]?.trim();
    if (text) request[key] = text;
  }
  return request;
});
const brief = computed(() => prepare(props.project || '', job.value));
const { expanded, copied, manual, selectText, copy } = useBriefCopy(brief);
watch(() => props.project, () => {
  draft.value = '';
  textOnly.value = false;
  selection.value = props.kinds[0];
  expanded.value = false;
});
</script>

<style scoped>
.excerpts { padding:.45em 0; border-block:1px solid var(--spark-revision-rule); }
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
