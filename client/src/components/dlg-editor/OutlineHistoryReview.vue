<template>
  <dialog ref="panel" :aria-label="t('components.outlineEditor.compare')" @cancel.prevent="close">
    <header>
      <strong>{{ t('components.outlineEditor.compare') }} · {{ title }}</strong>
      <button type="button" :disabled="busy" @click="close">{{ t('common.cancel') }}</button>
    </header>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <template v-if="source">
      <p>{{ t('components.outlineEditor.archiveHelp') }}</p>
      <p v-if="source.markup===markup">{{ t('components.outlineEditor.identical') }}</p>
      <template v-else>
        <p>{{ t('components.outlineEditor.samePosition',{n:changes.length}) }}</p>
        <section class="pair" v-if="heading.some(Boolean)">
          <div v-for="(text,i) of heading" :key="i"><small>{{ t(labels[i]) }}</small>{{ text || '—' }}</div>
        </section>
        <details v-for="change in changes" :key="change.index" :open="changes.length===1">
          <summary>{{ change.index+1 }} · {{ change.titles }}</summary>
          <section class="pair">
            <div v-for="(text,i) in change.texts" :key="i">
              <small>{{ t(labels[i]) }}</small>{{ text || '—' }}
            </div>
          </section>
        </details>
        <details>
          <summary>{{ t('components.outlineEditor.raw') }}</summary>
          <section class="pair">
            <div v-for="(text,i) in [source.markup,markup]" :key="i">
              <small>{{ t(labels[i]) }}</small>{{ text }}
            </div>
          </section>
        </details>
          <button v-if="!error" class="apply" type="button" :disabled="busy" @click="restore">{{ t('components.outlineEditor.applyHistory') }}</button>
      </template>
    </template>
    <p v-else-if="!error" role="status">{{ t('components.agentFlowBlueprint.loading') }}</p>
  </dialog>
</template>
<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref,shallowRef} from 'vue';
import {useI18n} from 'vue-i18n';
import type {OutlineData} from '@/services/aiContracts';
import {getOutlineSource,restoreOutlineFromHistory} from '@/services/storyService';
import {parseOutlineMarkup,outlineSceneMetadata} from '@/utils/markupSerializer';

const props=defineProps<{project:string;id:number;markup:string;title:string;prepare:()=>Promise<boolean>|boolean}>();
const emit=defineEmits<{close:[];restored:[value:OutlineData]}>();
const {t}=useI18n();
const labels=['components.outlineEditor.now','components.outlineEditor.then'];
const panel=ref<HTMLDialogElement>();
const busy=ref(false);
const error=ref('');
const source=shallowRef<Awaited<ReturnType<typeof getOutlineSource>>>();
const versions=computed(()=>[source.value?.markup??'',props.markup].map(parseOutlineMarkup));
function different(fields:(string|undefined)[][]) {
  return fields.map((row,i)=>row.filter((value,j)=>value && value!==fields[1-i][j]).join('\n'));
}
const heading=computed(()=>different(versions.value.map(v=>[v.title,v.mainTheme,v.summary])));
const changes=computed(()=>{
  const rows=versions.value.map(item=>item.nodes);
  const result:{index:number;titles:string;texts:string[]}[]=[];
  for (let index=0;index<Math.max(...rows.map(list=>list.length));index++) {
    const groups=rows.map(list=>list[index]);
    const titles=groups.map(group=>group?.title);
    const texts=different(groups.map(group=>[group?.title,group?.description]));
    const count=Math.max(...groups.map(group=>group?.children.length??0));
    for (let n=0;n<count;n++) {
      const scenes=groups.map(group=>group?.children[n]);
      const fields=different(scenes.map(scene=>scene
        ? [scene.title,scene.description,scene.key_dialogues?.join('\n'),outlineSceneMetadata(scene).join(' · ')]
        : []));
      if (!fields.some(Boolean)) continue;
      for (const i of [0,1]) {
        const title=scenes[i]?.title;
        const sameTitle=title && title===scenes[1-i]?.title;
        texts[i]=[texts[i],(n+1)+' · '+(sameTitle?title+'\n':'')+(fields[i]||'—')].filter(Boolean).join('\n\n');
      }
    }
    if (texts.some(Boolean)) result.push({index,titles:[...new Set(titles.filter(Boolean))].join(' → '),texts});
  }
  return result;
});
let disposed=false;
onBeforeUnmount(()=>{disposed=true;panel.value?.close();});
function close() {if (!busy.value) emit('close');}
onMounted(async()=>{
  panel.value?.showModal();
  try {
    if (!props.markup.trim()) throw new Error('empty');
    if (!await props.prepare()) {error.value='components.outlineEditor.guard';return;}
    if (disposed) return;
    const saved=await getOutlineSource(props.project);
    if (!saved.revision) throw new Error('revision');
    source.value=saved;
  } catch {error.value='components.outlineEditor.historyUnavailable';}
});
async function restore() {
  if (!source.value || busy.value || error.value) return;
  busy.value=true;
  try {
    if (!await props.prepare()) {error.value='components.outlineEditor.guard';return;}
    if (disposed) return;
    const next=await restoreOutlineFromHistory(props.project,props.id,source.value.revision);
    if (!disposed) emit('restored',next);
  } catch (e) {
    error.value=e instanceof Error && e.message==='outline_conflict'
      ? 'components.outlineEditor.historyChanged':'components.outlineEditor.historyUnavailable';
  } finally {busy.value=false;}
}
</script>
<style scoped>
dialog {margin:auto;width:min(92vw,850px);max-height:84dvh;overflow:auto;box-sizing:border-box;overscroll-behavior:contain;
  padding:0 18px 20px;border:1px solid var(--action-edge);border-radius:12px;background:var(--spark-revision-paper);
  color:var(--spark-revision-ink);font:inherit;line-height:1.7;overflow-wrap:anywhere}
dialog::backdrop {background:rgb(9 14 26 / 48%)}
header {display:flex;align-items:center;justify-content:space-between;gap:8px;position:sticky;top:0;padding:12px 0;background:var(--spark-revision-paper)}
.pair {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:10px;white-space:pre-wrap;margin:10px 0}
.pair div {padding:10px;background:linear-gradient(103deg,var(--spark-revision-wash),transparent);border-radius:4px 12px}
.pair div+div {background:linear-gradient(80deg,transparent,var(--spark-revision-wash));border-block-end:1px dashed var(--action-edge)}
.apply {margin-top:12px}
small {display:block;color:var(--action-ink)}
details {padding:10px 0;border-top:1px dashed var(--spark-revision-rule)}
summary,button {cursor:pointer;color:var(--action-ink)}
button {flex:none;padding:7px 12px;font:inherit;background:var(--action-paper);border:1px solid var(--action-edge);border-radius:7px}
</style>
