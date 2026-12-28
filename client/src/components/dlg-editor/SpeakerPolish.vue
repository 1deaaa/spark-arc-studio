<template>
  <section class="polish">
    <small>{{ t('voiceEdit.scope',{n:draft.lines.length}) }} · {{ draft.base.slice(0,8) }}</small>
    <label>{{ t('voiceEdit.goal') }}
      <textarea v-model="goal" maxlength="600" rows="2" :disabled="answers.some(Boolean) || busy" :placeholder="t('voiceEdit.example')"/>
    </label>
    <details :open="expanded" @toggle="expanded=($event.target as HTMLDetailsElement).open">
      <summary>{{ t('handoffDesk.preview') }}</summary>
      <textarea rows="5" readonly :value="brief" :aria-label="t('handoffDesk.preview')" @focus="selectText"/>
    </details>
    <div class="actions">
      <button v-if="agent" type="button" :disabled="busy" @click="native">{{ t('firstReader.prepare',{name:agent.name}) }}</button>
      <button type="button" :disabled="busy" @click="copy">{{ t('voiceEdit.external') }}</button>
    </div>
    <small v-if="agent">{{ t('firstReader.cost') }}</small>
    <p v-if="status" role="status">{{ t(status) }}</p>
    <p v-if="copied || manual" role="status">{{ t(copied?'voiceEdit.copied':'voiceEdit.copyManual') }}</p>
    <button v-if="latest" type="button" :disabled="busy" @click="takeReply">{{ t('voiceEdit.take') }}</button>
    <template v-for="(_,i) in answers" :key="i">
      <div v-if="suggestions[i]?.length && editing!==i" class="actions">
        <small>{{ t('voiceEdit.ready',{n:suggestions[i]?.length}) }}</small>
        <button type="button" :disabled="busy" @click="editing=i">{{ t('voiceEdit.change') }}</button>
      </div>
      <label v-else>{{ t(i?'voiceEdit.second':'voiceEdit.reply') }}
        <textarea v-model="answers[i]" :disabled="busy" rows="3" maxlength="180000" spellcheck="false"/>
        <small v-if="!suggestions[i]" role="alert">{{ t('voiceEdit.invalid') }}</small>
      </label>
    </template>
    <button v-if="answers.length===1 && suggestions[0]?.length" type="button" :disabled="busy"
      @click="answers.push('')">{{ t('voiceEdit.compare') }}</button>
    <small v-if="rows.length">{{ t('voiceEdit.why') }}</small>
    <div v-for="{n,line,options} in rows" :key="n" class="comparison">
        <small>{{ n }} · {{ line.scene }}　{{ line.choices.join(' → ') }}</small>
        <label class="suggestion">
          <input type="radio" v-model="picked[n]" :name="group+n" :value="undefined" :disabled="busy"/>
          <span><small>{{ t('voiceEdit.original') }}</small>{{ line.search }}</span>
        </label>
        <label v-for="option in options" :key="option.replacement" class="suggestion">
          <input type="radio" v-model="picked[n]" :name="group+n" :value="option.replacement" :disabled="busy"/>
          <ins>{{ option.replacement }}</ins>
        </label>
    </div>
    <details v-if="chosen.length" class="reading">
      <summary>{{ t('voiceEdit.read') }}</summary>
      <small>{{ t('voiceEdit.readHint') }}</small>
      <label><input type="checkbox" v-model="original"/> {{ t('voiceEdit.before') }}</label>
      <section v-for="(passage,index) in draft.passages" :key="index">
        <p v-for="(cue,i) in passage" :key="i">
          <small>{{ cue.speaker }}</small>
          <ins v-if="!original && cue.n && picked[cue.n]">{{ picked[cue.n] }}</ins>
          <span v-else>{{ cue.text }}</span>
        </p>
      </section>
    </details>
    <div class="actions">
      <button type="button" :disabled="busy" @click="emit('back')">{{ t('revealStudy.back') }}</button>
      <button v-if="chosen.length" type="button" :disabled="busy" @click="emit('review',chosen)">
        {{ t('revealStudy.send',{count:chosen.length}) }}
      </button>
    </div>
  </section>
</template>
<script setup lang="ts">
import {computed,ref,watch,useId} from 'vue';
import {useI18n} from 'vue-i18n';
import {useChatStore} from '../stores/chatStore';
import {useAgentRegistry} from '@/composables/useAgentRegistry';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {polishBrief,polishSuggestions,type PolishDraft,type readingPassages} from '@/services/speakerPolish';
import type {SpeakerLine} from '@/services/changes';
import bus from '@/eventBus';
import {newRequestId} from '@/utils/requestId';

const props=defineProps<{project:string;draft:PolishDraft & {passages:ReturnType<typeof readingPassages>};busy:boolean}>();
const original=ref(false);
const emit=defineEmits<{review:[lines:SpeakerLine[]];back:[]}>();
const {t}=useI18n();
const chat=useChatStore();
const {registry,load}=useAgentRegistry();
void load();
const agent=computed(()=>registry.value.find(row=>row.key===chat.currentAgentId && row.visibleInChat!==false));
const goal=ref('');
const group=useId()+'-';
const answers=ref(['']);
const editing=ref(-1);
const status=ref('');
const picked=ref<Record<number,string|undefined>>({});
const batch=ref(props.draft.id);
watch(()=>goal.value.trim(),()=>{batch.value=newRequestId();},{flush:'sync'});
const draftForReply=computed(()=>({...props.draft,id:batch.value}));
const brief=computed(()=>polishBrief(draftForReply.value,t('voiceEdit.instruction'),goal.value.trim()));
const {expanded,copied,manual,selectText,copy}=useBriefCopy(brief);
watch(brief,()=>{status.value='';});
const suggestions=computed(()=>answers.value.map(answer=>{
  if (!answer.trim()) return [];
  try {return polishSuggestions(draftForReply.value,answer);} catch {return null;}
}));
// 只读当前会话末尾紧挨本次委托的正文，不扫描历史、推理或工具记录。
const latest=computed(()=>{
  if (!answers.value.includes('') || chat.activeProjectName!==props.project ||
      chat.loading || chat.sending || chat.lastError || chat.runningAgentIds.has(chat.currentAgentId)) return '';
  const request=chat.history.at(-2);
  const reply=chat.history.at(-1);
  if (request?.role!=='user' || request.content!==brief.value || reply?.role!=='assistant' ||
      typeof reply.content!=='string' || answers.value.includes(reply.content)) return '';
  return reply.content;
});
function takeReply() {
  const raw=latest.value;
  const slot=answers.value.indexOf('');
  if (!raw || slot<0) return;
  try {polishSuggestions(draftForReply.value,raw);}
  catch {status.value='voiceEdit.noMatch';return;}
  answers.value[slot]=raw;
  status.value='';
}
const rows=computed(()=>props.draft.lines.flatMap((line,index)=>{
  const n=index+1;
  const choices=new Map<string,SpeakerLine>();
  for (const reply of suggestions.value) {
    const option=reply?.find(item=>item.n===n)?.line;
    if (option) choices.set(option.replacement,option);
  }
  return choices.size?[{n,line,options:[...choices.values()]}]:[];
}));
watch(rows,items=>{
  for (const n of Object.keys(picked.value).map(Number)) {
    if (!items.find(row=>row.n===n)?.options.some(item=>item.replacement===picked.value[n]))
      delete picked.value[n];
  }
});
const chosen=computed(()=>rows.value.flatMap(({n,options})=>options.filter(item=>item.replacement===picked.value[n])));
function native() {
  if (!agent.value) return;
  status.value='voiceEdit.occupied';
  bus.emit('prepare-chat-draft',{project:props.project,agent:agent.value.key,text:brief.value,
    accept:()=>{status.value='voiceEdit.prepared';}});
}
</script>
<style scoped>
.polish {display:grid;gap:9px;grid-template-columns:minmax(0,1fr);padding-block:10px;border-top:1px dashed var(--spark-revision-rule)}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
button,textarea {font:inherit;border-radius:7px;border:1px solid var(--spark-revision-rule);padding:7px;background:var(--action-paper)}
textarea {display:block;width:100%;box-sizing:border-box;color:inherit;background:var(--spark-revision-paper);resize:vertical}
.actions {display:flex;gap:6px;flex-wrap:wrap}
small {display:block;color:var(--spark-text-muted);font-size:13px}
p {margin:0}
.suggestion {display:flex;align-items:baseline;gap:8px;cursor:pointer;white-space:pre-wrap}
.suggestion:has(:checked) {background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.reading section,.comparison {border-top:1px dashed var(--spark-revision-rule);padding-top:8px}
.reading section {margin-top:8px;display:grid;gap:8px;white-space:pre-wrap}
.suggestion {padding:6px;border-radius:6px}
ins {display:block;text-decoration:none}
ins {color:var(--spark-revision-mark)}
</style>
