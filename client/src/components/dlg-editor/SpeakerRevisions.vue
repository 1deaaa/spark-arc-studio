<template>
  <details v-if="identity && current>=0" class="voices" @toggle="opened=($event.target as HTMLDetailsElement).open">
    <summary>{{ t('voiceEdit.title') }}</summary>
    <div v-if="opened || draft" class="desk">
      <fieldset v-show="!draft" :disabled="busy">
        <div class="modes">
          <button type="button" :aria-pressed="!polish" @click="polish=false">{{ t('voiceEdit.replace') }}</button>
          <button type="button" :aria-pressed="polish" @click="polish=true">{{ t('voiceEdit.polish') }}</button>
        </div>
        <label>{{ t('voiceEdit.who') }}
          <select v-model="speaker">
            <option value="" disabled>{{ t('voiceEdit.choose') }}</option>
            <option v-for="[name,n] in speakers" :key="name" :value="name">{{ name }} · {{ n }}</option>
          </select>
        </label>
        <label v-if="!other && scenes.length>1" class="row">
          <input v-model="all" type="checkbox"/>{{ t('voiceEdit.all') }}
        </label>
        <input v-if="polish" v-model="word" maxlength="128" :aria-label="t('voiceEdit.filter')" :placeholder="t('voiceEdit.filter')" />
        <div v-else class="pair">
          <input v-model="word" maxlength="128" :aria-label="t('voiceEdit.from')" :placeholder="t('voiceEdit.from')" />
          <ArrowRight :size="14"/>
          <input v-model="replacement" maxlength="128" :aria-label="t('terms.to')" :placeholder="t('terms.to')" />
        </div>
        <SpeakerFiles v-if="speaker && word.trim()" :project="identity.projectName" :current="identity.filePath"
          :word="word" :speaker="speaker" :target="other" :receipt="receipt" @pick="other=$event" />
        <template v-if="speaker && (polish || word.trim())">
          <small>{{ t('voiceEdit.total',{n:matches.length}) }}</small>
          <label v-for="row in shown" :key="row.key" class="row quote">
            <input type="checkbox" v-model="selected" :value="row.key"
              :disabled="!row.valid || (selected.length>=32 && !selected.includes(row.key))"/>
            <span>
              <small>{{ row.line.scene_index+1 }} · {{ row.line.scene }} · {{ row.line.ordinal+1 }}　{{ row.line.choices.join(' → ') }}</small>
              <span>{{ row.line.search }}</span>
              <ins v-if="row.valid && !polish">{{ row.line.replacement }}</ins>
              <small v-if="!row.valid && (ready || polish)">{{ t('voiceEdit.manual') }}</small>
            </span>
          </label>
          <button type="button" v-if="matches.length>limit" @click="limit+=24">{{ t('terms.show') }}</button>
        </template>
      </fieldset>
      <small v-if="!draft">{{ t(polish?'voiceEdit.pick':'voiceEdit.hint') }}</small>
      <b v-if="draft?.file">{{ t('voiceEdit.target',{ name:draft.file.name }) }}</b>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <button type="button" v-if="receipt" @click="openReview">{{ t('reviewDesk.title') }}</button>
      <SpeakerPolish v-else-if="draft" :project="identity.projectName" :draft="draft" :busy="busy"
        @review="submit" @back="leavePolish"/>
      <button type="button" v-else-if="selected.length" class="action" :disabled="busy" @click="submit()">
        {{ t(polish?'voiceEdit.prepare':'revealStudy.send',{count:selected.length}) }}
      </button>
    </div>
  </details>
  <component v-if="Review && identity" :is="Review" :key="identity.key" ref="review" :project="identity.projectName" dialog-only/>
</template>
<script setup lang="ts">
import {computed,defineAsyncComponent,nextTick,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {ArrowRight} from '@lucide/vue';
import {useSceneStore} from '../stores/sceneStore';
import SpeakerFiles, { type SpeakerFile } from './SpeakerFiles.vue';
import {formatSpeakerMarker,type ArcScene,type ArcDialogueNode} from '@/services/arcParser';
import {proposeSpeakerEdits,type SpeakerLine} from '@/services/changes';
import {newRequestId} from '@/utils/requestId';
import {validDialogue,readingPassages,type PolishDraft,type ReadingLine} from '@/services/speakerPolish';

const SpeakerPolish=defineAsyncComponent(()=>import('./SpeakerPolish.vue'));
const polish=ref(false);
// 润色可以跨越折叠和多次回复。送审目标必须随委托固化，不能回退到当前打开的同文剧本。
const draft=shallowRef<PolishDraft & {
  passages:ReturnType<typeof readingPassages>;
  file?:Pick<SpeakerFile,'name'|'path'|'unit_id'|'base'>;
}>();
const store=useSceneStore();
const {t}=useI18n();
const opened=ref(false);
const all=ref(false);
const other=shallowRef<SpeakerFile>();
const speaker=ref('');
const word=ref('');
const replacement=ref('');
const limit=ref(24);
const selected=ref<string[]>([]);
const error=ref('');
const busy=ref(false);
const receipt=ref('');
type ReviewPanel=(typeof import('./ChangeReview.vue'))['default'];
const Review=shallowRef<ReviewPanel>();
const review=ref<InstanceType<ReviewPanel>>();
const identity=computed(()=>store._currentStoryIdentity());
const scenes=computed(()=>Array.isArray(store.scriptData)?store.scriptData:[]);
const current=computed(()=>store.currentScene ? scenes.value.indexOf(store.currentScene) : -1);
function collectLines(source:ArcScene[],only?:number) {
  const result:ReadingLine[]=[];
  if (!opened.value && !draft.value) return result;
  source.forEach((scene,scene_index)=>{
    if (only!==undefined && only!==scene_index) return;
    let ordinal=0;
    function visit(nodes:ArcDialogueNode[],choices:string[]) {
      let startsPassage=true;
      for (const node of nodes) {
        const index=ordinal++;
        if (node.txt) result.push({startsPassage,speaker:formatSpeakerMarker(node.chr,node.speaker).slice(1,-1),
          line:{scene_index,scene:scene.scene,ordinal:index,choices,search:node.txt}});
        startsPassage=!!(node.opt?.length || node.next || !node.txt);
        for (const opt of node.opt??[]) visit(opt.dia,[...choices,opt.optn]);
      }
    }
    visit(scene.dia,[]);
  });
  return result;
}
const localLines=computed(()=>collectLines(scenes.value,all.value ? undefined : current.value));
const lines=computed(()=>other.value ? collectLines(other.value.scenes) : localLines.value);
const speakers=computed(()=>{
  const names=new Map<string,number>();
  for (const row of localLines.value) names.set(row.speaker,(names.get(row.speaker)??0)+1);
  return names;
});
const ready=computed(()=>!!replacement.value.trim() && replacement.value!==word.value);
const matches=computed(()=>{
  if ((!polish.value && !word.value.trim()) || !speaker.value) return [];
  return lines.value.filter(row=>row.speaker===speaker.value && row.line.search.includes(word.value));
});
const shown=computed(()=>{
  return matches.value.slice(0,limit.value).map(row=>{
    // 预览按字面替换，含 $ 的称呼不解释为替换模板。实际改稿仍经服务端定位和提案审批。
    const line={...row.line,replacement:!polish.value && ready.value && row.line.search.length<=4096
      ? row.line.search.replaceAll(word.value,()=>replacement.value):''};
    const valid=validDialogue(line.search) && (polish.value || ready.value && validDialogue(line.replacement));
    return {key:line.scene_index+'-'+line.ordinal,line,valid};
  });
});
let serial=0;
let requestId='';
let requestBody='';
function leavePolish() {
  draft.value=undefined;
  error.value=requestId=requestBody='';
}
function reset() {
  serial++;
  selected.value=[];
  requestId=receipt.value=error.value='';
  limit.value=24;
}
watch([()=>identity.value?.key,()=>store.currentScene],()=>{
  draft.value=undefined;
  speaker.value=word.value=replacement.value='';
  all.value=false;
  reset();
},{flush:'sync'});
watch([speaker,word,()=>identity.value?.key,()=>store.currentScene],()=>{
  other.value=undefined;
},{flush:'sync'});
watch(opened,open=>{if (!open && !draft.value) other.value=undefined;});
watch([matches,replacement,polish],()=>{if (!draft.value) reset();});
watch(selected,()=>{requestId=receipt.value=error.value='';},{flush:'sync'});
watch(speakers,names=>{
  if (!names.has(speaker.value)) speaker.value=names.size===1?[...names.keys()][0]:'';
});
onBeforeUnmount(()=>{serial++;});

async function openReview() {
  const id=receipt.value;
  try {
    Review.value??=(await import('./ChangeReview.vue')).default;
    await nextTick();
    if (id && id===receipt.value) review.value?.openProposal(id,'author');
  } catch {error.value='reviewDesk.failed';}
}
async function submit(suggestions?:SpeakerLine[]) {
  const item=identity.value;
  const chosen=suggestions??shown.value.filter(r=>r.valid && selected.value.includes(r.key)).map(r=>r.line);
  if (busy.value || !item || !chosen.length || (!suggestions && chosen.length!==selected.value.length)) return;
  const token=serial;
  error.value='';
  busy.value=true;
  try {
    if (suggestions && !draft.value) return;
    const file=suggestions ? draft.value?.file : other.value;
    const base=file?.base ?? (await store.flushStorySave() ? store.replayRevision() : '');
    if (token!==serial) return;
    if (!base) {error.value='novelSearch.unsaved';return;}
    if (polish.value && !suggestions) {
      draft.value={id:newRequestId(),base,speaker:speaker.value,lines:chosen,
        file:file && {name:file.name,path:file.path,unit_id:file.unit_id,base:file.base},
        passages:readingPassages(lines.value,chosen)};
      return;
    }
    if (suggestions && draft.value?.base!==base) {error.value='reviewDesk.stale';return;}
    const path=file?.path ?? item.filePath;
    const body=JSON.stringify([path,file?.unit_id,base,chosen]);
    if (!requestId || requestBody!==body) requestId=newRequestId();
    requestBody=body;
    const proposal=await proposeSpeakerEdits(item.projectName,{
      path,unit_id:file?.unit_id,base,speaker:draft.value?.speaker??speaker.value,lines:chosen,request_id:requestId,
    });
    if (token!==serial) return;
    receipt.value=proposal.request_id;
    if (draft.value) leavePolish();
    await openReview();
  } catch (e) {
    if (token!==serial) return;
    const code=e instanceof Error?e.message:'';
    error.value=code==='409'||code==='404'?'reviewDesk.stale':code==='400'||code==='422'?'routeReplay.invalidEdit':'reviewDesk.failed';
  } finally {busy.value=false;}
}
</script>
<style scoped>
.voices {margin-block:6px 14px;line-height:1.65;overflow-wrap:anywhere;color:var(--spark-revision-ink)}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
.desk,fieldset {display:grid;grid-template-columns:minmax(0,1fr);gap:8px}
fieldset {margin:8px 0 0;padding:0;border:0;min-width:0}
input,select,button {background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);font:inherit;
  padding:6px;min-width:0;color:inherit;border-radius:6px;max-width:100%}
select {display:block;width:100%}
.row {display:flex;align-items:baseline;gap:8px;cursor:pointer}
.quote {padding:8px 4px;border-block-end:1px dashed var(--spark-revision-rule);white-space:pre-wrap}
.quote:has(:checked) {background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.pair {display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:6px;align-items:center}
.modes {display:flex;gap:4px}
.modes button {flex:1;background:none;border-color:transparent;cursor:pointer}
.modes button[aria-pressed=true] {background:var(--action-paper);border-color:var(--action-edge);color:var(--action-ink)}
input[type=checkbox] {accent-color:var(--spark-revision-mark);flex:none}
small,ins {display:block}
small {font-size:13px;color:var(--spark-text-muted)}
ins {color:var(--spark-revision-mark);text-decoration:none}
.action {background:var(--action-paper);color:var(--action-ink);border-color:var(--action-edge)}
button:disabled {opacity:.55;cursor:default}
</style>
