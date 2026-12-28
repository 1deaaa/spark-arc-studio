<template>
  <UiButton v-if="groups.length" size="small" :disabled="disabled" @click="open">
    {{ t('wording.open',{n:groups.length}) }}
  </UiButton>
  <UiModal v-model:show="visible" :mask-closable="false">
    <UiCard v-if="group" class="reading" role="dialog" aria-modal="true" :title="t('wording.title')" closable @close="visible=false">
      <header>
        <strong>{{ name(group.options[0].item) }}</strong>
        <small>{{ t('reviewDesk.location',group.location) }}</small>
        <span v-if="groups.length>1">{{ position+1 }} / {{ groups.length }}</span>
      </header>
      <p class="hint">{{ t(cross?'wording.cross':'wording.scope') }}</p>
      <section class="original">
        <small>{{ t('reviewDesk.baseline') }}</small>
        <p v-if="context?.previous">{{ context.previous }}</p>
        <p>{{ context?.left }}<mark>{{ group.search }}</mark>{{ context?.right }}</p>
        <p v-if="context?.next">{{ context.next }}</p>
      </section>
      <p v-if="stale" role="alert">{{ t('reviewDesk.changedSince') }}</p>
      <p v-if="failed" role="alert">{{ t('reviewDesk.compareFailed') }}</p>
      <div class="leaves" :key="position">
        <button v-for="(option,i) in options" :key="option.item.request_id" type="button"
          :aria-pressed="picked===i" :disabled="pending" @click="picked=i">
          <b>{{ String.fromCharCode(65+i) }}</b>
          <small v-if="revealed">{{ label(option.item.source) }} · {{ option.item.request_id }}</small>
          <p>{{ context?.left }}<strong>{{ option.replacement }}</strong>{{ context?.right }}</p>
        </button>
      </div>
      <template v-if="revealed && choice">
        <small v-if="choice.item.proposal.edits.length>1">{{ t('wording.partial') }}</small>
        <small v-if="replaceCount && !stale">{{ t('wording.replace',{n:replaceCount}) }}</small>
      </template>
      <footer>
        <button v-if="groups.length>1" type="button" :disabled="!position || pending" @click="position--">{{ t('blindRead.back') }}</button>
        <button v-if="!revealed" type="button" @click="revealed=true">{{ t('blindRead.reveal') }}</button>
        <button v-else type="button" class="choose" :disabled="!choice || disabled || pending" @click="choose">
          {{ t(stale ? 'blindRead.inspect' : 'wording.select') }}
        </button>
        <button v-if="position+1<groups.length" type="button" :disabled="pending" @click="position++">{{ t('blindRead.next') }}</button>
        <button v-else type="button" @click="visible=false">{{ t('blindRead.close') }}</button>
      </footer>
    </UiCard>
  </UiModal>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {UiButton,UiCard,UiModal} from '@/components/controls';
import {compareChange,type ChangeItem,type Comparison} from '@/services/changes';
import {wordingGroups,type WordingOption,type Selection} from '@/services/reviewSelection';

const props=defineProps<{
  project:string; cross:boolean; items:ChangeItem[]; disabled:boolean; selection:Selection; chosen:ChangeItem[];
  name:(item:ChangeItem)=>string; label:(source:ChangeItem['source'])=>string;
}>();
const emit=defineEmits<{choose:[option:WordingOption,data:Comparison]}>();
const {t}=useI18n();
const visible=ref(false);
const groups=computed(()=>wordingGroups(props.items));
const position=ref(0);
const group=computed(()=>groups.value[position.value]);
const picked=ref(-1);
const revealed=ref(false);
const pending=ref(false);
const failed=ref(false);
const stale=ref(false);
const options=computed(()=>{
  const rows=group.value?.options.slice() ?? [];
  for (let i=rows.length-1;i>0;i--) {
    const j=Math.floor(Math.random()*(i+1));
    [rows[i],rows[j]]=[rows[j],rows[i]];
  }
  return rows;
});
const choice=computed(()=>options.value[picked.value]);
const replaceCount=computed(()=>props.chosen.reduce((n,item)=>{
  if (item.proposal.path!==choice.value?.item.proposal.path) return n;
  return n+props.selection[item.request_id].filter(i=>item!==choice.value.item || i!==choice.value.index).length;
},0));
const context=ref<{previous:string;left:string;right:string;next:string}>();
function open() {
  position.value=0;
  visible.value=true;
}
watch([groups,()=>props.project],()=>{visible.value=false;});
let controller:AbortController|undefined;
watch([visible,group],([show,row],_,cleanup)=>{
  context.value=undefined;
  picked.value=-1;
  pending.value=failed.value=stale.value=revealed.value=false;
  if (!show || !row) return;
  const owner=new AbortController();
  controller=owner;
  cleanup(()=>owner.abort());
  void check(row.options[0],false);
},{flush:'sync'});

async function check(option:WordingOption,select:boolean) {
  const signal=controller?.signal;
  if (!signal || signal.aborted || pending.value) return;
  failed.value=false;
  pending.value=true;
  try {
    const {item,index}=option;
    const data=await compareChange(props.project,item,[index],signal);
    if (signal.aborted) return;
    if (data.status!=='pending' || data.selected?.length!==1 || data.selected[0]!==index ||
        !data.revision || !data.impact) throw new Error('selection');
    stale.value=data.stale || data.revision!==item.proposal.base;
    const {location,search}=group.value;
    const lines=data.original.split('\n');
    const points=Array.from(lines[location.line-1] ?? '');
    const start=location.column-1;
    const end=start+Array.from(search).length;
    if (points.slice(start,end).join('')!==search) throw new Error('location');
    // 长章可能整段都在一行。只截取展示上下文，位置验证仍然使用原文码点。
    const previous=Array.from(lines[location.line-2] ?? '');
    const next=Array.from(lines[location.line] ?? '');
    context.value={
      previous:(previous.length>96?'…':'')+previous.slice(-96).join(''),
      next:next.slice(0,96).join('')+(next.length>96?'…':''),
      left:(start>80?'…':'')+points.slice(Math.max(0,start-80),start).join(''),
      right:points.slice(end,end+80).join('')+(points.length>end+80?'…':''),
    };
    if (select && !props.disabled) {
      visible.value=false;
      emit('choose',option,data);
    }
  } catch {
    if (!signal.aborted) failed.value=true;
  } finally {
    if (!signal.aborted) pending.value=false;
  }
}
function choose() {
  if (choice.value && !props.disabled && revealed.value) void check(choice.value,true);
}
</script>

<style scoped>
.reading {width:min(92vw,760px);max-height:88dvh;overflow:auto;overflow-wrap:anywhere}
header,footer {display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:space-between}
small,.hint {display:block;color:var(--spark-text-muted);font-size:14px;line-height:1.6}
.original {border-inline-start:2px solid var(--spark-revision-mark);padding-inline:14px;max-height:21dvh;overflow:auto}
.original p {color:var(--spark-text-muted)}
p {margin:6px 0;white-space:pre-wrap;line-height:1.85}
mark {background:var(--spark-revision-wash);color:var(--spark-revision-mark)}
.leaves {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,245px),1fr));gap:12px;margin-block:15px}
button {cursor:pointer;color:inherit;background:none;border:1px solid transparent;border-radius:8px;padding:8px;font:inherit;overflow-wrap:anywhere}
.leaves button {text-align:start;align-content:start;padding:12px;border-color:var(--spark-revision-rule)}
button:disabled {opacity:.55;cursor:default}
button[aria-pressed=true],.choose {border-color:var(--spark-revision-mark);background:linear-gradient(112deg,var(--spark-revision-wash),transparent)}
button:enabled:hover {background-color:var(--spark-revision-wash)}
b,strong,.choose {color:var(--spark-revision-mark)}
b {display:inline-block;min-width:2em;font:italic 1.2em Georgia,serif}
.leaves button[aria-pressed=true] b::after {content:'';display:block;width:100%;height:4px;background:currentColor;
  clip-path:polygon(0 57%,20% 19%,57% 10%,100% 64%,61% 50%,41% 74%,3% 100%);transform-origin:left;animation:ink .24s ease-out}
@keyframes ink {from {transform:scaleX(.12);opacity:.3}}
@media(prefers-reduced-motion:reduce){.leaves button[aria-pressed=true] b::after{animation:none}}
footer {position:sticky;bottom:0;background:var(--spark-revision-paper);padding-block:8px}
</style>
