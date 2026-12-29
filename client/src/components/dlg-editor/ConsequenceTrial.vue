<template>
  <div class="test">
    <small>{{ t(eventOnly ? 'consequence.waitHint' : change.quest ? 'quest.testHint' : 'inventoryTrial.info') }}</small>
    <button :disabled="!draft || pending" @click="run"><component :is="eventOnly ? Clock3 : Backpack" :size="16"/>
      {{ t(pending ? 'excerpt.loading' : rows.length ? 'inventoryTrial.again' : eventOnly ? 'consequence.testWait' : change.quest ? 'quest.test' : 'inventoryTrial.test') }}
    </button>
    <p v-if="failed" role="alert">{{ t('inventoryTrial.failed') }}</p>
    <div v-if="rows.length" role="status">
      <small v-if="change.quest">{{ t('questExample.results',{n:rows.length}) }}</small>
      <section v-for="row in rows" :key="row.id">
        <component :is="row.stop === 'blocked' ? LockKeyhole : row.stop === 'event' ? Clock3 : Footprints" :size="16" />
        <div>
          <b v-if="row.block">{{ t('quest.blocked',{name:row.block.name,state:t('quest.'+row.block.state)}) }}</b>
          <b v-else>{{ t(row.stop === 'blocked' ? 'inventoryTrial.before' : row.stop === 'event' ?
            'quest.waiting' : 'inventoryTrial.after', { item:change.cost, event:row.key }) }}</b>
          <button v-if="row === firstBlocked" class="line" @click="emit('revise')">
            <span>{{ row.text }}</span><PenLine :size="15" />{{ t('inventoryTrial.revise') }}
          </button>
          <p v-else-if="!row.stop || row.text !== firstBlocked?.text">{{ row.text }}</p>
          <small>{{ t(row.stop ? 'inventoryTrial.halt' : 'inventoryTrial.complete') }}
            <template v-if="!row.stop && change.reward.trim()"> · {{ t('questExample.rewardCount',{item:change.reward.trim()}) }}</template>
            <template v-for="entry in row.stock" :key="entry.name"> · {{ entry.name }} × {{ entry.count }}</template>
            <template v-if="row.state"> · {{ t('quest.'+row.state) }}</template>
          </small>
        </div>
      </section>
      <small>{{ t('inventoryTrial.scope') }}</small>
    </div>
  </div>
</template>
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Backpack, Clock3, Footprints, LockKeyhole, PenLine } from '@lucide/vue';
import { questBlock, questKey, questStates } from '@/services/questRules';
import type { CompiledExcerpt, Consequence } from '@/services/excerptScene';
import { playCases, trialPath } from '@/services/gameTrial';

const emit = defineEmits<{ revise:[] }>();
const props = defineProps<{ draft?:CompiledExcerpt|null; index:number; change:Consequence; eventOnly?:boolean }>();
const { t } = useI18n();
type Result = { id:string; stop?:string; key:string; text:string; stock:{name:string;count:number}[]; block?:ReturnType<typeof questBlock>; state?:string };
const rows = ref<Result[]>([]);
const firstBlocked = computed(()=>rows.value.find(row=>row.stop==='blocked' || row.stop==='event'));
const pending = ref(false);
const failed = ref(false);
let controller:AbortController | undefined;
function clear() {
  controller?.abort();
  rows.value = [];
  pending.value = failed.value = false;
}
watch(() => props.draft,clear,{flush:'sync'});
onBeforeUnmount(clear);
async function run() {
  const draft = props.draft;
  const success = draft?.routes[props.index];
  const { quest,cost } = props.change;
  if (!draft || !success || pending.value) return;
  clear();
  controller = new AbortController();
  const {signal} = controller;
  pending.value = true;
  try {
    const tests = draft.handoffRoutes.filter(r => 'stop' in r && r.choices[0] === success.choices[0]);
    const cases = quest ? [success,...tests] : [...tests,success];
    const paths = cases.map(trialPath);
    const outcomes = await playCases(draft.arc,paths,signal);
    if (outcomes.length!==cases.length) throw new Error('missing_results');
    const results = cases.map((route,i) => {
      const path = paths[i];
      const result = outcomes[i];
      const stop = 'stop' in route ? route.stop : undefined;
      const expected = route.counters ?? [];
      if (!result.text || result.actions !== route.actions.length || result.status !== (stop ?? 'end') ||
          ('stop_scene' in route && result.pending_scene !== route.stop_scene) ||
          result.text !== route.ending ||
          expected.length !== Object.keys(result.counters).length || expected.some(c => result.counters[c.key] !== c.value)) {
        throw new Error('unexpected_result');
      }
      const block = quest && stop==='blocked' ? questBlock(quest,path.initial) : undefined;
      if (stop==='blocked' && result.key !== (block?.key ?? cost.trim())) throw new Error('wrong_condition');
      if (stop==='event' && result.key !== props.change.event.trim()) throw new Error('wrong_event');
      const stock=[...new Set([cost.trim(),props.change.reward.trim()])]
        .filter(name=>name && Object.hasOwn(result.counters,name))
        .map(name=>({name,count:result.counters[name]}));
      return { id:route.id, stop, key:result.key, text:result.text, stock, block,
        state:quest ? questStates[result.counters[questKey(quest.name)]] : undefined };
    });
    if (!signal.aborted) rows.value = results;
  } catch {
    if (!signal.aborted) failed.value = true;
  } finally {
    if (!signal.aborted) pending.value = false;
  }
}
</script>
<style scoped>
.test { display:grid; gap:7px; line-height:1.6; color:var(--spark-revision-mark); }
button { display:flex; align-items:center; gap:8px; width:fit-content; font:inherit; color:var(--action-ink);
  padding:7px 12px; border:1px solid var(--action-edge); border-radius:6px; background:var(--action-paper); cursor:pointer; }
.line { display:block; text-align:left; padding:0; margin:4px 0; background:none; border:none; font-size:.88em; }
.line span { display:block; font-size:1.12em; color:var(--spark-text); }
.line svg { vertical-align:middle; margin-inline-end:5px; }
button:disabled { opacity:.6; cursor:default; }
section { display:grid; grid-template-columns:auto minmax(0,1fr); gap:10px; padding:10px 0; border-top:1px dashed var(--spark-revision-rule); }
section svg { margin-top:4px; }
p { margin:4px 0; white-space:pre-wrap; color:var(--spark-text); }
small { color:var(--spark-text-muted); }
[role=alert] { color:var(--spark-revision-cut); }
@media(prefers-reduced-motion:no-preference) {
  section { animation:appear .25s ease both; }
  section:nth-child(2) { animation-delay:.06s; }
  section:nth-child(3) { animation-delay:.12s; }
  @keyframes appear { from { opacity:0; transform:translateY(3px); } }
}
</style>
