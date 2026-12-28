<template>
  <section class="satchel">
    <strong v-if="inventory.length"><Backpack :size="17"/>{{ t('stageBag.title') }}</strong>
    <small v-if="inventory.length">{{ t('stageBag.hint') }}</small>
    <div v-for="row in inventory" :key="row.name" class="supply">
      <label>
        <span>{{ row.name }}</span>
        <input type="number" inputmode="numeric" min="-2147483648" max="2147483647" step="1"
          :aria-label="row.name+' · '+t('stageBag.bag')" :disabled="row.full" :placeholder="t('sandbox.unset')"
          :value="row.count ?? ''" @change="updateCount($event,row.name,row.count)" />
      </label>
      <button type="button" :disabled="row.full" :aria-pressed="row.count===0" @click="set(row.name,0)">{{ t('stageBag.zero') }}</button>
      <button type="button" :disabled="row.full" :aria-pressed="row.count===row.amount" @click="set(row.name,row.amount)">× {{ row.amount }}</button>
      <button type="button" :aria-label="row.name+' · '+t('sandbox.unset')" :disabled="row.count==null"
        @click="set(row.name,null)"><X :size="14"/></button>
    </div>
    <small v-if="inventory.some(row=>row.full)">{{ t('stageBag.tooMany') }}</small>
    <details v-if="bag && Object.keys(bag).length<32">
      <summary>{{ t('stageBag.newItem') }}</summary>
      <div class="signals">
        <input type="text" v-model="custom" :placeholder="t('stageBag.name')" :aria-label="t('stageBag.name')" maxlength="128"/>
        <button type="button" v-for="count in [0,1]" :key="count" :disabled="!custom.trim() || Object.hasOwn(bag,custom.trim())"
          @click="add(count)">× {{ count }}</button>
      </div>
    </details>
    <template v-if="hints.events.length || queued.length">
      <strong><Footprints :size="16"/>{{ t('stageBag.event') }}</strong>
      <div v-if="queued.length" class="queue">
        <span>{{ queued.join(' → ') }}</span>
        <button type="button" @click="events=queued.slice(0,-1).join('\n')"><Undo2 :size="15"/>{{ t('stageBag.undo') }}</button>
      </div>
      <div class="signals">
        <button v-for="name in hints.events" type="button" :key="name"
          :disabled="queued.length>=128 || events.length+name.length+1>16512"
          @click="events=[...queued,name].join('\n')"><Plus :size="14"/>{{ name }}</button>
      </div>
    </template>
    <small v-if="!bag || refused" role="alert">{{ t('stageBag.invalid') }}</small>
    <small v-else-if="hints.extra || played.trim() || Object.values(bag).some(v=>typeof v!=='number')">
      {{ t('stageBag.advanced') }}
    </small>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Backpack, Footprints, Plus, Undo2, X } from '@lucide/vue';
import { readBeats } from '@/services/sceneBeats';
import { adjustCount, openingBag, sandboxInputs } from '@/services/routeKnowledge';
import type { ArcScene } from '@/services/arcParser';

const props=defineProps<{scenes:ArcScene[];played:string;current?:number}>();
const values=defineModel<string>('values',{required:true});
const events=defineModel<string>('events',{required:true});
const {t}=useI18n();
const refused=ref(false);
const custom=ref('');
function add(count:number) {
  const name=custom.value.trim();
  if (name && bag.value && !Object.hasOwn(bag.value,name) && set(name,count)) custom.value='';
}
watch(values,()=>{refused.value=false;});
const bag=computed(()=>openingBag(values.value));
const queued=computed(()=>sandboxInputs('',events.value,'').events);
const hints=computed(()=>{
  const amounts=new Map<string,number>();
  const signals=new Set<string>();
  let extra=false;
  const selected=props.scenes[props.current ?? -1];
  for (const scene of selected ? [selected,...props.scenes.filter(item=>item!==selected)] : props.scenes) {
    const {rows,complex}=readBeats(scene);
    if (complex.length) extra=true;
    for (const {kind,name,amount} of rows) {
      if (typeof name!=='string' || !name || name!==name.trim() || [...name].length>128 || /[\n\r]/.test(name)) {
        extra=true;
        continue;
      }
      if (kind==='event') signals.add(name);
      else if (kind==='once') extra=true;
      else if (kind==='need' && amount>0 && amount<=2147483647) {
        if (!amounts.has(name)) amounts.set(name,amount);
      } else if (kind==='need') extra=true;
    }
  }
  return {amounts,events:[...signals],extra};
});
const inventory=computed(()=>{
  const stock=bag.value;
  if (!stock) return [];
  const keys=Object.keys(stock);
  return [...new Set([...hints.value.amounts.keys(),...keys])].flatMap(name=>{
    const count=Object.hasOwn(stock,name)?stock[name]:undefined;
    if (count!==undefined && typeof count!=='number') return [];
    return [{name,count,amount:hints.value.amounts.get(name)??1,full:keys.length>=32 && count===undefined}];
  });
});
function set(name:string,count:number|null) {
  const next=adjustCount(values.value,name,count);
  refused.value=next===null;
  if (next!==null) values.value=next;
  return !refused.value;
}
function updateCount(event:Event,name:string,previous?:number) {
  const field=event.target as HTMLInputElement;
  if (!field.validity.valid || !set(name,field.value==='' ? null : field.valueAsNumber)) {
    field.value=previous==null ? '' : String(previous);
    refused.value=true;
  }
}
</script>

<style scoped>
.satchel {display:grid;max-block-size:20em;overflow:auto;padding:2px;gap:6px;line-height:1.55;overflow-wrap:anywhere}
strong,button,.signals,.queue {display:flex;align-items:center;gap:5px}
strong {margin-top:5px}
summary {cursor:pointer;color:var(--spark-revision-mark);font-size:.94em}
.signals input {flex:1;max-width:100%}
small {display:block;color:var(--spark-text-muted)}
.supply {display:grid;grid-template-columns:minmax(0,1fr) auto auto auto;gap:4px;align-items:center}
.supply label {display:grid;grid-template-columns:minmax(0,1fr) minmax(4.5em,38%);align-items:center;gap:4px}
input,button {font:inherit;color:var(--spark-revision-mark);border:1px solid var(--spark-revision-rule);border-radius:6px;
  background:transparent;padding:5px;min-width:0}
button {cursor:pointer;min-height:32px;justify-content:center}
button:disabled {opacity:.52;cursor:default}
button[aria-pressed=true],button:enabled:hover,.queue {background:linear-gradient(106deg,var(--spark-revision-wash),transparent)}
.signals,.queue {flex-wrap:wrap}
.queue {padding:5px 8px}
.queue button {border:none;font-size:.9em}
</style>
