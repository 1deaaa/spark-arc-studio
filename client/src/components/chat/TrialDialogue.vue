<template>
  <details class="lookup" @toggle="toggle">
    <summary>{{ t('findLine.title') }}</summary>
    <div v-if="opened">
      <input type="search" v-model="word" :placeholder="t('findLine.hint')" :aria-label="t('findLine.title')" maxlength="128" />
      <small v-if="query && !matches.length">{{ t('findLine.absent') }}</small>
      <section v-for="{at,line} in matches.slice(0,limit)" :key="at">
        <button type="button" :disabled="disabled" :aria-expanded="selected===at" @click="lookup(at)">
          <small>{{ displayScene(line.scene) }} · {{ line.speaker }} · {{ trial.package.source_map.locations[at].line }}</small>
          <span>{{ line.text }}</span>
        </button>
        <div v-if="selected===at" class="paths">
          <small role="status" v-if="loading">{{ t('findLine.checking') }}</small>
          <button type="button" v-else-if="failed" :disabled="disabled" @click="lookup(at,true)">{{ t('common.retry') }}</button>
          <template v-else-if="result">
            <small role="status">{{ t(result.points.length?'findLine.arrivals':'findLine.none',{n:result.points.length}) }}</small>
            <button v-if="brief" type="button" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'findLine.copy') }}</button>
            <textarea v-if="manual" readonly :aria-label="t('findLine.copy')" rows="5" :value="brief" @focus="selectText" />
            <small v-if="result.invalid">{{ t('findLine.invalid',{n:result.invalid}) }}</small>
            <button type="button" v-for="point in result.points" :key="point.route" :disabled="disabled" @click="emit('jump',point)">
              <span><Play :size="13"/> {{ label(point) }}</span>
              <small>{{ t('findLine.step',{n:point.step+1}) }} · {{ point.route }}</small>
            </button>
          </template>
        </div>
      </section>
      <button v-if="matches.length>limit" type="button" @click="limit+=8">{{ t('novelSearch.more') }}</button>
    </div>
  </details>
</template>

<script setup lang="ts">
import {computed,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import {Play} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {gameBaseline} from '@/services/gameReport';
import {findArrivals,type GameTrial,type ReaderFocus,type ReviewRoute} from '@/services/gameTrial';

const props=defineProps<{
  trial:Pick<GameTrial,'package'>; source:string; intent:string; routes:ReviewRoute[]; disabled:boolean;
  displayScene:(name:string)=>string|undefined;
}>();
const emit=defineEmits<{jump:[point:ReaderFocus]}>();
const {t}=useI18n();
const opened=ref(false);
const word=ref('');
const query=computed(()=>word.value.trim().toLowerCase());
const matches=computed(()=>query.value ? props.trial.package.lines.map((line,at)=>({line,at}))
  .filter(({line})=>[line.text,line.speaker,line.scene,props.displayScene(line.scene)]
    .some(value=>value?.toLowerCase().includes(query.value)))
  .sort((a,b)=>props.trial.package.source_map.locations[a.at].line-props.trial.package.source_map.locations[b.at].line) : []);
const selected=ref<number>();
const limit=ref(8);
const loading=ref(false);
const failed=ref(false);
const result=shallowRef<Awaited<ReturnType<typeof findArrivals>>>();
const baseline=ref('');
const brief=computed(()=>selected.value===undefined || !baseline.value ? '' : t('findLine.request',{
  line:props.trial.package.source_map.locations[selected.value].line, baseline:baseline.value,
}));
const {copy,copied,manual,selectText}=useBriefCopy(brief);
let controller:AbortController|undefined;

function label(point:ReaderFocus) {
  const route=props.routes.find(item=>item.id===point.route);
  return route?.choices.slice(0,point.choices).join(' → ') || t('findLine.direct');
}

function reset() {
  controller?.abort();
  baseline.value='';
  selected.value=undefined;
  result.value=undefined;
  loading.value=failed.value=false;
}

function toggle(event:Event) {
  opened.value=(event.currentTarget as HTMLDetailsElement).open;
  if (!opened.value) reset();
}
watch([query,()=>props.source,()=>props.routes,()=>props.intent],()=>{ reset(); limit.value=8; });
onBeforeUnmount(reset);

async function lookup(at:number,retry=false) {
  const close=selected.value===at && !retry;
  reset();
  if (close) return;
  selected.value=at;
  loading.value=true;
  const {signal}=controller=new AbortController();
  try {
    const found=await findArrivals(props.source,props.routes,at,props.trial.package.lines[at].scene,signal);
    if (signal.aborted) return;
    result.value=found;
    loading.value=false;
    // 本地摘要不可用时仍可试走，不生成缺少版本约束的定位单。
    const version=await gameBaseline(props.source,props.routes,props.intent).catch(()=>'');
    if (!signal.aborted) baseline.value=version;
  } catch {
    if (!signal.aborted) failed.value=true;
  } finally {
    if (!signal.aborted) loading.value=false;
  }
}
</script>

<style scoped>
.lookup { line-height:1.65; min-width:0; }
summary,button { cursor:pointer; }
textarea { width:100%; font:inherit; background:transparent; color:inherit; }
input { width:100%; margin:.55em 0; border:0; border-bottom:1px solid var(--spark-revision-rule); background:transparent; padding:.4em; font:inherit; color:inherit; }
button { display:grid; width:100%; gap:.15em; text-align:start; font:inherit; color:inherit; background:none; border:0; padding:.55em; overflow-wrap:anywhere; }
button:hover,button[aria-expanded=true] { background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
button:disabled { opacity:.6; cursor:default; }
small { display:block; color:var(--spark-revision-mark); }
.paths { margin:.25em 0 .8em .7em; padding-inline-start:.8em; border-inline-start:1px dashed var(--spark-revision-rule); }
svg { display:inline; vertical-align:middle; }
</style>
