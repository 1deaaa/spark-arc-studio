<template>
  <details class="witnesses" :open="comparing" @toggle="comparing=($event.target as HTMLDetailsElement).open">
    <summary>{{ t('witness.title') }} <span v-if="rows.length">· {{ rows.length }}</span></summary>
    <template v-if="comparing">
    <small>{{ t('witness.guide') }}</small>
    <label>{{ t('witness.check') }}
      <select v-model="checkpoint">
        <option value="">{{ t('witness.follow') }}</option>
        <option v-if="checkpoint && !mark" :value="checkpoint" disabled>{{ t('novelSearch.changed') }}</option>
        <option v-for="(point,i) in marks" :key="point.key" :value="point.key">{{ caption(i) }}</option>
      </select>
    </label>
    <template v-if="mark">
      <button class="quote" type="button" :disabled="disabled" @click="emit('open',mark.hit)">
        <BookOpen :size="16" aria-hidden="true" />
        <span>{{ mark.hit.before }}<mark>{{ mark.hit.matched }}</mark>{{ mark.hit.after }}</span>
      </button>
      <div class="reader" aria-live="polite">
        <strong>{{ t('witness.reader') }}</strong>
        <span>{{ t('witness.'+knowledgeAt(index,from)) }}</span>
        <ArrowRight :size="14" :aria-label="t('revealStudy.to')"/>
        <span>{{ t('witness.'+knowledgeAt(index,to)) }}</span>
      </div>
    </template>
    <WitnessCast :project="project" :witnesses="witnesses" :subject="session.identity?.subject" :disabled="disabled" @add="add" />
    <div v-for="{witness,at} in rows" :key="witness.id" class="row">
      <div class="name">
        <input v-model="witness.name" @input="witness.characterId=undefined" :aria-label="t('witness.who')" :placeholder="t('witness.who')" maxlength="64" />
        <strong v-if="mark" :data-state="knowledgeAt(index,at)">{{ t('witness.'+knowledgeAt(index,at)) }}</strong>
        <button type="button" :aria-label="t('witness.remove',{name:witness.name || witness.id})" @click="remove(witness.id)">
          <X :size="15"/>
        </button>
      </div>
      <select v-model="witness.evidence" :aria-label="t('witness.evidence')">
        <option value="">{{ t('witness.evidence') }}</option>
        <option value="before">{{ t('witness.before') }}</option>
        <option value="never">{{ t('witness.never') }}</option>
        <option v-if="witness.evidence && at===undefined" :value="witness.evidence" disabled>{{ t('novelSearch.changed') }}</option>
        <option v-for="(point,i) in marks" :key="point.key" :value="point.key">{{ caption(i) }}</option>
      </select>
      <button v-if="at!==undefined && marks[at]" type="button" class="evidence" :disabled="disabled"
        @click="emit('open',marks[at].hit)"><BookOpen :size="14"/>{{ t('witness.source') }} · {{ marks[at].hit.display_path }}</button>
      <WitnessShift v-if="at!==undefined && from!==to" :marks="marks" :from="from" :to="to" :at="at"
        :disabled="disabled" @open="emit('open',$event)" />
      <slot v-if="at!==undefined && marks[at]" name="after" :index="at" />
    </div>
    <button type="button" class="add" @click="add()"><Plus :size="16"/>{{ t('witness.add') }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, toRefs } from 'vue';
import WitnessShift from './WitnessShift.vue';
import WitnessCast from './WitnessCast.vue';
import { useI18n } from 'vue-i18n';
import { ArrowRight, BookOpen, Plus, X } from '@lucide/vue';
import type { NovelHit } from '@/services/novelSearch';
import { knowledgeAt, witnessPositions, type newStudy, type ReadingMark } from '@/services/revealStudy';

const props=defineProps<{
  project:string;
  session:ReturnType<typeof newStudy>;
  marks:ReadingMark[];
  from:number;
  to:number;
  caption:(index:number)=>string;
  disabled:boolean;
}>();
const emit=defineEmits<{open:[hit:NovelHit]}>();
const {t}=useI18n();
const {comparing,witnesses,checkpoint}=toRefs(props.session);
const rows=computed(()=>witnessPositions(props.marks,witnesses.value));
const index=computed(()=>checkpoint.value ? props.marks.findIndex(m=>m.key===checkpoint.value) : props.to);
const mark=computed(()=>props.marks[index.value]);
function add(person?:{id:string;label:string}) {
  if (person && (props.disabled || witnesses.value.some(item=>item.characterId===person.id))) return;
  witnesses.value.push({id:(witnesses.value.at(-1)?.id ?? 0)+1,name:person?.label ?? '',characterId:person?.id,evidence:''});
}
function remove(id:number) {
  witnesses.value=witnesses.value.filter(item=>item.id!==id);
}
</script>

<style scoped>
.witnesses {margin:10px 0;padding-block:9px;border-block:1px solid var(--spark-revision-rule)}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
small {display:block;line-height:1.7;margin:8px 0;color:var(--spark-text-muted)}
label {display:grid;gap:4px}
select,input {font:inherit;box-sizing:border-box;width:100%;min-width:0;color:inherit;border-radius:7px;
  padding:7px 8px;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule)}
button,.reader,.name {display:flex;align-items:center;gap:6px}
button {background:transparent;border:none;font:inherit;text-align:start;padding:6px 4px}
button svg,.name strong {flex:none}
.quote {width:100%;color:inherit;font-size:.94em;overflow-wrap:anywhere;line-height:1.8;padding:12px 4px}
mark {color:var(--spark-revision-mark);background:var(--spark-revision-wash)}
.reader {flex-wrap:wrap;font-size:.94em;padding:10px 9px;background:linear-gradient(100deg,var(--spark-revision-wash),transparent)}
.reader strong {margin-inline-end:auto}
.row {display:grid;gap:6px;border-bottom:1px dashed var(--spark-revision-rule);padding-block:9px}
.name {display:grid;grid-template-columns:minmax(0,1fr) auto auto}
.name strong {font-size:.85em;max-width:14ch;overflow-wrap:anywhere}
.name [data-state=learns] {color:var(--spark-revision-mark);background:var(--spark-revision-wash)}
.evidence,.add {font-size:.92em;overflow-wrap:anywhere}
button:enabled:hover {background:var(--spark-revision-wash)}
</style>
