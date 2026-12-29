<template>
  <details :open="expanded" @toggle="toggle">
    <summary><slot>{{ t('imageUse.scripts') }}</slot></summary>
    <small>{{ t('imageUse.explicit') }}</small>
    <div v-if="rows.length" class="counts">
      <span>{{ t('imageUse.loadedShots',{count:rows.length}) }}</span>
      <button v-if="attention.length && !planning" type="button" :aria-pressed="onlyAttention" @click="onlyAttention=!onlyAttention">
        {{ t('imageUse.checkShots',{count:attention.length}) }}
      </button>
    </div>
    <div v-if="canPlan" class="preview">
      <button type="button" :aria-pressed="planning" @click="togglePlan">{{ t('imageUse.plan') }}</button>
      <template v-if="planning">
        <small>{{ t('imageUse.planHint') }}</small>
        <small v-if="cursor || skipped.size || uncertain" role="status">{{ t('imageUse.incomplete') }}</small>
        <p aria-live="polite">{{ t('imageUse.countPlan',counts) }}</p>
        <button v-if="selected.size" type="button" :aria-pressed="onlyChanged" @click="onlyChanged=!onlyChanged">
          {{ t('imageUse.showAffected') }}
        </button>
        <button v-if="selected.size" type="button" @click="clear">{{ t('imageUse.resetPlan') }}</button>
        <small v-if="selected.size && cursor">{{ t('imageUse.finishScan') }}</small>
        <ImageDraft v-if="!cursor" :key="JSON.stringify([project,asset])" :project="project" :asset="asset" :groups="groups" />
      </template>
    </div>
    <article v-for="{row,effect} in displayed" :key="JSON.stringify([row.path,row.revision,row.line])" :data-effect="effect">
      <small>{{ row.display_path }} · {{ t('gameExport.arcLine',{n:row.line}) }}</small>
      <div class="route">
        <b>{{ row.scene }}</b>
        <span v-for="(choice, depth) in row.choices" :key="depth">› {{ choice }}</span>
      </div>
      <p v-if="row.quote"><b v-if="row.speaker">{{ row.speaker }}</b>{{ row.quote }}</p>
      <small class="binding">
        <span>{{ t('imageUse.' + (row.kind === 'explicit' || !row.kind ? 'visible' : row.kind)) }}</span>
        <em v-if="row.visibility && row.visibility !== 'shown'">{{ t('imageUse.' + row.visibility) }}</em>
      </small>
      <template v-if="planning">
        <label v-if="selectable(row)">
          <input type="checkbox" :checked="selected.has(key(row,row.line))" @change="toggleSource(row)"/>
          {{ t('imageUse.tryHere') }}
        </label>
        <small v-else-if="row.origins?.length">{{ t('imageUse.origins',{lines:row.origins.join(' · ')}) }}</small>
        <strong v-if="effect">{{ t('imageUse.'+effect) }}</strong>
        <button v-if="effect && effect!=='unknown' && row.kind==='inherited'" type="button" @click="exclude(row)">
          {{ t('imageUse.exclude') }}
        </button>
      </template>
    </article>
    <details v-if="skipped.size">
      <summary>{{ t('imageUse.skipped',{count:skipped.size}) }}</summary>
      <small v-for="path in skipped" :key="path">{{ path }}</small>
    </details>
    <p v-if="!cursor && !rows.length && !skipped.size">{{ t('imageUse.empty') }}</p>
    <small v-if="failed" role="alert">{{ t('imageUse.scriptError') }}</small>
    <button v-if="cursor" type="button" :disabled="busy" @click="load">
      {{ t(busy ? 'excerpt.loading' : failed ? 'common.retry' : 'novelSearch.more') }}
    </button>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { findImageReferences, type ImageReferencePage } from '@/services/sceneReferences';
import type { ImageDraftGroup } from '@/services/changes';
import ImageDraft from './ImageDraft.vue';

const props = defineProps<{ project:string; asset:string; expanded?:boolean }>();
const { t } = useI18n();
const rows = shallowRef<ImageReferencePage['items']>([]);
const onlyAttention = ref(false);
const attention = computed(() => rows.value.filter(row => row.visibility && row.visibility !== 'shown'));
type Shot=ImageReferencePage['items'][number];
const planning=ref(false);
const onlyChanged=ref(false);
const selected=ref(new Set<string>());
const key=(row:Shot,line:number)=>JSON.stringify([row.path,row.revision,line]);
const selectable=(row:Shot)=>row.kind==='explicit' && row.origins?.includes(row.line);
const canPlan=computed(()=>rows.value.some(selectable));
const uncertain=computed(()=>rows.value.some(row=>row.origins===null));
function clear(){
  onlyChanged.value=false;
  selected.value.clear();
}
function togglePlan(){
  planning.value=!planning.value;
  onlyAttention.value=false;
  clear();
}
function toggleSource(row:Shot){
  const id=key(row,row.line);
  if (!selected.value.delete(id)) selected.value.add(id);
  if (!selected.value.size) onlyChanged.value=false;
}
function exclude(row:Shot){
  for (const line of row.origins ?? []) selected.value.delete(key(row,line));
  if (!selected.value.size) onlyChanged.value=false;
}
function impact(row:Shot){
  if (!planning.value || !selected.value.size) return;
  if (row.origins===null) return 'unknown';
  const chosen=(line:number)=>selected.value.has(key(row,line));
  if (!row.origins?.some(chosen)) return;
  if (!row.shown_origins?.some(chosen)) return 'behind';
  return row.visibility==='shown' && row.origins.every(chosen) ? 'always' : 'sometimes';
}
const preview=computed(()=>rows.value.map(row=>({row,effect:impact(row)})));
const groups=computed(()=>{
  const files=new Map<string,ImageDraftGroup>();
  if (!selected.value.size) return [];
  const seen=new Set<string>();
  const incomplete=new Set<string>();
  for (const row of rows.value) {
    if (row.shown_origins===null) incomplete.add(row.path);
    for (const source of row.shown_origins ?? []) seen.add(key(row,source));
  }
  for (const row of rows.value) {
    if (!selectable(row) || !selected.value.has(key(row,row.line))) continue;
    const group=files.get(row.path) ?? {path:row.path,base:row.revision,title:row.display_path,
      lines:[] as number[],unseen:false,uncertain:incomplete.has(row.path)};
    group.lines.push(row.line);
    group.unseen ||= !seen.has(key(row,row.line));
    files.set(row.path,group);
  }
  return [...files.values()];
});
const counts=computed(()=>{
  const total={selected:selected.value.size,always:0,sometimes:0,behind:0};
  for (const {effect} of preview.value) if (effect && effect!=='unknown') total[effect]++;
  return total;
});
const displayed=computed(()=>preview.value.filter(({row,effect})=>
  (!onlyAttention.value || (row.visibility && row.visibility!=='shown')) && (!onlyChanged.value || effect)));
const skipped = ref(new Set<string>());
const cursor = ref<string|null>('0:0');
const busy = ref(false);
const failed = ref(false);
const controller = new AbortController();
onMounted(() => { if (props.expanded) void load(); });
onBeforeUnmount(() => controller.abort());
function toggle(event:Event) {
  if ((event.target as HTMLDetailsElement).open && cursor.value === '0:0') void load();
}
async function load() {
  if (!cursor.value || busy.value) return;
  const { signal } = controller;
  busy.value = true;
  failed.value = false;
  try {
    const page = await findImageReferences(props.project, props.asset, cursor.value, signal);
    if (signal.aborted) return;
    // 翻页之间若同一稿件已更新，旧页的指令行不可套用到新版本。
    const versions=new Map(rows.value.map(row=>[row.path,row.revision]));
    for (const row of page.items) {
      if (versions.has(row.path) && versions.get(row.path)!==row.revision) skipped.value.add(row.path);
    }
    for (const path of page.skipped) skipped.value.add(path);
    if (skipped.value.size) {
      for (const row of rows.value) if (skipped.value.has(row.path)) selected.value.delete(key(row,row.line));
      if (!selected.value.size) onlyChanged.value=false;
    }
    rows.value=rows.value.concat(page.items).filter(row=>!skipped.value.has(row.path));
    cursor.value = page.next_cursor;
  } catch {
    if (!signal.aborted) failed.value = true;
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
details { margin-block:.75em; line-height:1.65; overflow-wrap:anywhere; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); padding:.42em 0; }
small { display:block; color:var(--spark-text-muted); }
article { margin-top:.5em; padding:.45em .8em; background:linear-gradient(100deg,var(--spark-revision-wash),transparent); }
.preview {margin-block:.6em;padding-block:.25em;border-block:1px dashed var(--spark-revision-rule)}
.preview button,article button {margin-inline-end:1em}
.preview [aria-pressed=true] {text-decoration:underline;text-underline-offset:4px}
article label {display:flex;align-items:center;gap:6px;cursor:pointer}
article input {accent-color:var(--spark-revision-mark)}
article strong {display:block;font-weight:500;color:var(--spark-revision-mark)}
article[data-effect] {border-inline-start:2px solid var(--spark-revision-mark)}
article[data-effect=sometimes],article[data-effect=behind] {border-inline-start-style:dashed}
.counts,.route,.binding { display:flex; align-items:baseline; flex-wrap:wrap; gap:4px 10px; }
.counts { justify-content:space-between; font-size:.9em; margin-top:.6em; }
.counts button[aria-pressed=true] { text-decoration:underline; text-underline-offset:4px; }
.route { margin-top:.25em; color:var(--spark-revision-mark); }
p { margin:.22em 0; }
.binding em { font-style:normal; color:var(--spark-revision-cut); }
b { margin-inline-end:.55em; font-weight:500; }
</style>
