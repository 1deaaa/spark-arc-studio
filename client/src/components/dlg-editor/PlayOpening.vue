<template>
  <section class="opening">
    <button class="launch" type="button" :disabled="!draft" @click="play()">
      <Play :size="16"/>{{ t('walkIn.play') }}
    </button>
    <small v-if="held" role="status">{{ t('walkIn.held',{name:held.scene}) }}
      <button type="button" @click="held=undefined">{{ t('walkIn.clear') }}</button>
    </small>
    <details v-if="profiles && (hasInputs || held)" ref="inputs">
      <summary><Backpack :size="16"/> {{ t('walkIn.load') }} · {{ label }}</summary>
      <div class="options" v-if="hasInputs">
        <button v-for="(option,i) in options" type="button" :key="i"
          :aria-pressed="mode===i" @click="mode=i">{{ option.label }}</button>
      </div>
      <p v-if="held && !shares">{{ t('walkIn.unrelated') }}</p>
      <div v-for="(value,key) in initial" :key="key">
        {{ profiles.quests.includes(String(key)) ? questName(String(key))+' · '+(questStates[value] ? t('quest.'+questStates[value]) : value) : key+' × '+value }}
      </div>
      <small>{{ t('walkIn.scope') }}</small>
      <QuestComparison :preview-only="previewOnly" v-if="draft && profiles.quests.length" :draft="draft" :branches="branches"
        :initial="initial" :quests="profiles.quests" @play="(stock, index) => launch(stock, t('questTrial.custom'), index)"
        @revise="emit('revise',$event)" />
      <OpeningComparison :preview-only="previewOnly" v-if="hasInputs && draft" :draft="draft" :options="options" :quests="profiles.quests"
        :mode="mode" @play="play" @revise="emit('revise',$event)" />
    </details>
    <small>{{ t('walkIn.local') }}</small>
    <Teleport to="body">
      <dialog ref="room" :aria-label="t('walkIn.play')" @close="session=undefined">
        <header>
          <span>{{ t('walkIn.play') }} · {{ session?.label }}</span>
          <button type="button" @click="room?.close()">{{ t('walkIn.back') }}<X :size="15"/></button>
        </header>
        <GameTrialDesk :project="project" v-if="session" :draft="session.draft" :opening="session.opening" :focus-route="session.focus" @carry="remember"/>
      </dialog>
    </Teleport>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Backpack,Play,X} from '@lucide/vue';
import type {CompiledExcerpt,StageBranch} from '@/services/excerptScene';
import {openingProfiles,type Stock,type OpeningSession} from '@/services/playOpening';
import {questStates,questName} from '@/services/questRules';
import type {ReviewDraft, ReviewRoute} from '@/services/gameTrial';
import QuestComparison from './QuestComparison.vue';
import OpeningComparison from './OpeningComparison.vue';
import GameTrialDesk from '../chat/GameTrialDesk.vue';

const props=defineProps<{previewOnly?:boolean;draft?:CompiledExcerpt|null; branches:StageBranch[];project?:string|null}>();
const emit=defineEmits<{revise:[index:number]}>();
const {t}=useI18n();
const mode=ref(0);
const room=ref<HTMLDialogElement>();
const inputs=ref<HTMLDetailsElement>();
const held=shallowRef<{scene:string;stock:Stock}>();
const session=shallowRef<{draft:ReviewDraft;opening:OpeningSession;label:string;focus?:ReviewRoute}>();
const profiles=computed(()=>props.draft ? openingProfiles(props.draft,props.branches,held.value?.stock) : undefined);
const hasInputs=computed(()=>profiles.value?.presets.some(item=>Object.keys(item.initial).length));
const shares=computed(()=>Object.keys(profiles.value?.carried ?? {}).length>0);
const options=computed(()=>{
  const {presets,carried}=profiles.value ?? {presets:[],carried:{}};
  const choices=presets.map(preset=>({
    label:presets.length===1 ? t('walkIn.example') : t('differentStart.forChoice',{name:preset.name}),
    initial:preset.initial,
  }));
  if (!presets.some(item=>!Object.keys(item.initial).length)) choices.push({label:t('walkIn.empty'),initial:{}});
  if (shares.value) choices.push({label:t('walkIn.carry'),initial:carried});
  return choices;
});
const label=computed(()=>options.value[mode.value]?.label);
const initial=computed(()=>options.value[mode.value]?.initial ?? {});
watch(()=>props.project,()=>{
  held.value=undefined;
  session.value=undefined;
  mode.value=0;
  if (room.value?.open) room.value.close();
});
watch(()=>props.draft?.arc,()=>{mode.value=0;});
watch(shares,available=>{if (!available && mode.value>=options.value.length) mode.value=0;});
function play(index=mode.value) {
  mode.value=index;
  launch(initial.value, label.value);
}
function launch(stock:Stock, title:string, branch?:number) {
  if (!props.draft || !profiles.value) return;
  const {titles,quests}=profiles.value;
  const route = branch === undefined ? undefined : props.draft.routes[branch];
  if (branch !== undefined && !route) return;
  // 只复现试算时选过的路，不把验收预设中的到场信号带进来。
  const focus = route && {
    id:'trial-'+route.id, choices:route.choices,
    initial:Object.entries(stock).map(([key,value]) => ({key,value})),
  };
  session.value={
    focus,
    draft:{source:props.draft.arc,intent:'',routes:props.draft.handoffRoutes},
    label:title,
    opening:{initial:{...stock},titles,quests},
  };
  room.value?.showModal();
}
function remember(stock:Stock) {
  held.value={scene:props.draft?.scenes[0].scene ?? '',stock:{...stock}};
  room.value?.close();
  if (inputs.value) inputs.value.open=true;
}
</script>

<style scoped>
.opening {display:grid;gap:6px;justify-items:start;padding-block:8px;overflow-wrap:anywhere}
details {width:100%;min-width:0}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
button {display:inline-flex;align-items:center;gap:7px;font:inherit;background:none;border:0;padding:6px 10px;border-radius:7px}
button.launch,button:hover,button[aria-pressed=true] {background:linear-gradient(110deg,var(--spark-revision-wash),transparent);outline:1px solid var(--spark-revision-rule)}
summary svg {vertical-align:middle}
.options {display:flex;flex-wrap:wrap;gap:8px;margin:9px 0}
small {display:block;font-size:14px;color:var(--spark-text-muted);line-height:1.6}
dialog {padding:0;width:min(96vw,990px);max-height:92dvh;background:var(--spark-revision-paper);color:var(--spark-text);border:1px solid var(--spark-revision-rule);border-radius:14px;font:inherit}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 24%,transparent)}
header {position:sticky;top:0;z-index:2;display:flex;align-items:center;justify-content:space-between;padding:10px 14px;border-bottom:1px solid var(--spark-revision-rule);background:var(--spark-revision-paper)}
header span {overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
header button {flex:none}
</style>
