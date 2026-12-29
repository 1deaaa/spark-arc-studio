<template>
  <details class="outcomes">
    <summary>{{ t('outcome.title') }}</summary>
    <p>{{ t('outcome.hint') }}</p>
    <div class="actions">
      <button type="button" :disabled="busy" @click="run(false)">{{ t('outcome.run') }}</button>
      <button v-if="saved" type="button" :disabled="busy || !matches" @click="run(true)">
        {{ t('outcome.compare') }}
      </button>
    </div>
    <small v-if="saved">{{ t('outcome.baseline',{revision:saved.revision.slice(0,10)}) }}
      <button type="button" :disabled="busy" @click="forget">{{ t('routeKnowledge.remove') }}</button>
    </small>
    <p v-if="saved && !matches">{{ t('outcome.mismatch') }}</p>
    <p v-if="busy" role="status">{{ t('excerpt.loading') }}</p>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <section v-if="result" aria-live="polite">
      <strong>{{ t('outcome.'+result.state) }}</strong>
      <div v-if="trials.length || result.trial" class="comparison">
        <small v-if="trials.length">{{ t('outcome.temporary') }} · {{ trials.map(row=>label(row.base.trial!)).join(' → ') }}</small>
        <button v-if="result.trial" type="button" :disabled="busy" @click="tryOpening">
          {{ label(result.trial) }} ↗
        </button>
        <button v-if="trials.length" type="button" :disabled="busy" @click="undo">{{ t('outcome.undo') }}</button>
      </div>
      <p v-if="result.limited">{{ t('outcome.limited') }}</p>
      <div v-if="compared && saved" class="comparison">
        <template v-if="change">
          <button type="button" @click="emit('seek',change.step)">
            {{ t('outcome.first',{step:change.step+1}) }} ↗
          </button>
          <div>{{ t('outcome.old') }} · {{ describe(change.left) }}</div>
          <div>{{ t('outcome.now') }} · {{ describe(change.right) }}</div>
          <small v-if="change.args">{{ t('outcome.args') }}</small>
        </template>
        <p v-else-if="!result.limited">{{ t('outcome.match') }}</p>
      </div>
      <p v-if="!result.entries.length">{{ t('outcome.none') }}</p>
      <ol v-else>
        <li v-for="(entry,i) in result.entries" :key="i">
          <button type="button" @click="emit('seek',entry.step)">
            <span>#{{ entry.step+1 }}</span> {{ describe(entry) }}
          </button>
        </li>
      </ol>
      <details v-if="brief" class="task">
        <summary>{{ t('outcome.delegate') }}</summary>
        <small>{{ t('outcome.disclosure') }}</small>
        <textarea readonly :value="brief" rows="6" :aria-label="t('handoffDesk.preview')" @focus="selectText"/>
        <button type="button" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'handoffDesk.copy') }}</button>
        <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
      </details>
      <small v-if="!saved && !result.limited">{{ t('outcome.local') }}</small>
      <button v-if="!saved && !result.limited" type="button" :disabled="busy" @click="remember">{{ t('outcome.save') }}</button>
    </section>
  </details>
</template>

<script setup lang="ts">
import {computed,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {useSceneStore} from '../stores/sceneStore';
import {buildCreativeCacheKey,clearCreativeCache,loadCreativeCache,saveCreativeCache} from '@/utils/creativeLocalCache';
import {inspectReplay,replayTrace,type ReplayStep} from '@/services/arcReplay';
import {requestReplay,sandboxInputs,adjustCount,type KnowledgePage,type RouteOutcome} from '@/services/routeKnowledge';

type RecordPoint={
  revision:string; steps:ReplayStep[]; trace:string; sandbox:ReturnType<typeof sandboxInputs>;
  state:'line'|'end'|'pause'; entries:RouteOutcome[]; limited:boolean;
};
const props=defineProps<{
  identity:{key:string;projectName:string;filePath:string};revision:string;steps:ReplayStep[];
  values:string;events:string;played:string;
}>();
const emit=defineEmits<{seek:[at:number]}>();
const store=useSceneStore();
const {t}=useI18n();
const key=buildCreativeCacheKey('route-outcomes',encodeURIComponent(props.identity.key));
const stored=loadCreativeCache<RecordPoint>(key);
const saved=shallowRef(stored && typeof stored.revision==='string' && Array.isArray(stored.entries) &&
  stored.entries.every(row=>row && Number.isSafeInteger(row.step)) && stored.sandbox ? stored : null);
type Trial=NonNullable<KnowledgePage['trial']>;
type Run=RecordPoint & {trial?:Trial|null};
const result=shallowRef<Run|null>(null);
const trials=shallowRef<{base:Run;compared:boolean}[]>([]);
const compared=ref(false);
const busy=ref(false);
const error=ref('');
let request:AbortController|undefined;

const route=computed(()=>{
  const scenes=store.scriptData;
  if(!Array.isArray(scenes)) return null;
  const walk=inspectReplay(scenes,props.steps);
  return walk && {trace:replayTrace(scenes,walk),length:walk.history.length,state:walk.position.kind};
});
const matches=computed(()=>saved.value && route.value && saved.value.trace===route.value.trace &&
  JSON.stringify(saved.value.steps)===JSON.stringify(props.steps));
const change=computed(()=>{
  if(!saved.value || !result.value || !compared.value) return null;
  const a=saved.value.entries,b=result.value.entries;
  for(let i=0;i<Math.max(a.length,b.length);i++){
    const l=a[i],r=b[i];
    if(!r && result.value.limited) return null;
    if(l && r && l.step===r.step && l.kind===r.kind && l.key===r.key &&
      l.before===r.before && l.after===r.after && l.arguments_digest===r.arguments_digest) continue;
    const step=Math.min(l?.step??Infinity,r?.step??Infinity);
    return {step,left:l?.step===step?l:null,right:r?.step===step?r:null,
      args:l?.step===r?.step && l?.kind==='action' && r?.kind==='action' && l.key===r.key};
  }
  return null;
});
const brief=computed(()=>{
  const run=result.value;
  if(!run) return '';
  const target=change.value?.step ?? run.entries.find(row=>row.kind==='pause')?.step
    ?? run.entries.find(row=>row.kind==='action')?.step;
  if(target==null) return '';
  const {projectName,filePath}=props.identity;
  const recording={format:'sparkarc.route.v1',revision:run.revision,steps:run.steps,
    track_outcomes:true,sandbox:run.sandbox};
  return [t('outcome.task',{step:target+1}),JSON.stringify({
    project:projectName,path:filePath,step:target,recording,
    previous:change.value?{revision:saved.value?.revision,entry:change.value.left}:undefined,
    observed:run.entries.filter(row=>row.step===target),
  },null,2)].join('\n\n');
});
const {copy,copied,manual,selectText}=useBriefCopy(brief);
function describe(row:RouteOutcome|null){
  if(!row) return t('outcome.absent');
  if(row.kind==='variable') return row.key+' · '+(row.before??t('sandbox.unset'))+' → '+(row.after??t('sandbox.unset'));
  if(row.kind==='pause') return t('sandbox.'+row.after)+' '+row.key;
  return t('outcome.'+row.kind)+' · '+row.key;
}
function label(trial:Trial){
  return trial.count!=null ? t('outcome.tryCount',{name:trial.key,count:trial.count}) :
    t('outcome.tryEvent',{name:trial.key,index:(trial.insert_at??0)+1});
}
function tryOpening(){
  const base=result.value;
  if(!base?.trial || busy.value) return;
  const {count,key,insert_at}=base.trial;
  const input={...base.sandbox};
  if(count!=null){
    const values=adjustCount(JSON.stringify(input.variables),key,count);
    if(!values){error.value='stageBag.invalid';return;}
    input.variables=JSON.parse(values);
  }else if(insert_at!=null && Number.isInteger(insert_at) && insert_at>=0 && insert_at<=input.events.length){
    input.events=[...input.events];
    input.events.splice(insert_at,0,key);
  }else return;
  void run(false,input);
}
function undo(){
  const last=trials.value.at(-1);
  if(!last || busy.value) return;
  result.value=last.base;
  compared.value=last.compared;
  trials.value=trials.value.slice(0,-1);
  error.value='';
}
function reset(){
  request?.abort();
  busy.value=false;
  result.value=null;
  trials.value=[];
  error.value='';
  compared.value=false;
}
watch(()=>[props.revision,props.steps,props.values,props.events,props.played],reset,{flush:'sync'});
onBeforeUnmount(reset);
function forget(){
  reset();
  clearCreativeCache(key);
  saved.value=null;
}
function remember(){
  if(!result.value || result.value.limited || saved.value) return;
  if(saveCreativeCache(key,result.value)) saved.value=result.value;
  else error.value='fogHarbor.unavailable';
}
async function run(compare:boolean,trial?:RecordPoint['sandbox']){
  if(!trial) reset();
  error.value='';
  const path=route.value;
  if(!path || (compare && !matches.value)) return;
  const current=request=new AbortController();
  busy.value=true;
  try {
    const sandbox=trial ?? (compare?saved.value!.sandbox:sandboxInputs(props.values,props.events,props.played));
    const steps=[...props.steps];
    const report=await requestReplay(props.identity.projectName,props.identity.filePath,{
      format:'sparkarc.route.v1',revision:props.revision,steps,sandbox,track_outcomes:true,
    },0,1,current.signal);
    if(current.signal.aborted) return;
    const log=report.outcomes;
    if(!log || report.revision!==props.revision || report.state==='invalid' || report.state==='stale' ||
        (!report.pause && report.state!==path.state) ||
        log.entries.some(row=>!Number.isInteger(row.step) || row.step<0 || row.step>=path.length)){
      error.value='routeKnowledge.mismatch';
      return;
    }
    if(trial && result.value) trials.value=[...trials.value,{base:result.value,compared:compared.value}];
    result.value={revision:props.revision,steps,trace:path.trace,sandbox,...log,trial:report.trial,state:report.pause?'pause':report.state};
    compared.value=compare;
  } catch {
    if(!current.signal.aborted) error.value='sandbox.error';
  } finally {
    if(!current.signal.aborted) busy.value=false;
  }
}
</script>

<style scoped>
.outcomes {overflow-wrap:anywhere;line-height:1.65}
summary,button {cursor:pointer;color:var(--spark-revision-mark);font:inherit;text-align:start;padding:6px 0}
button:disabled {opacity:.55;cursor:default}
p,small {display:block;margin-block:.35rem;color:var(--spark-text-muted)}
.task textarea {display:block;width:100%;resize:vertical;font:inherit;color:inherit;background:var(--spark-revision-paper);padding:.5em;}
.actions {display:flex;flex-wrap:wrap;gap:.25rem 1em}
.comparison button {margin-inline-end:.9em}
.comparison {padding:.55em .8em;border-inline-start:2px solid var(--spark-revision-mark);
  background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
ol {list-style:none;max-height:29dvh;overflow:auto;overscroll-behavior:contain;padding:0;margin:.5em 0}
li {border-bottom:1px dashed var(--spark-revision-rule)}
li span {display:inline-block;min-width:3.2em;font-variant-numeric:tabular-nums;color:var(--spark-text-muted)}
</style>
