<template>
  <div class="post">
    <button type="button" :disabled="disabled" @click="open(false)">
      <Mail :size="16" />{{ t('playedLetter.send') }}
    </button>
    <button v-if="revisiting" type="button" :disabled="disabled" @click="open(true)">
      <CornerUpLeft :size="15" />{{ t('playedLetter.resume') }}
    </button>
    <Teleport to="body">
      <dialog ref="room" :aria-label="t('playedLetter.send')" @close="visible=false">
        <header>
          <strong>{{ t('playedLetter.send') }}</strong>
          <button type="button" @click="room?.close()">{{ t('walkIn.back') }}<X :size="16"/></button>
        </header>
        <div v-if="opened" class="page">
          <div class="range">
            <label>
              {{ t('playedLetter.from') }}
              <select v-model.number="first">
                <option v-for="(line,i) in starts" :value="i" :key="i">{{ i+1 }} · {{ line }}</option>
              </select>
            </label>
            <small>{{ t('playedLetter.note') }}</small>
            <blockquote v-if="passage">{{ passage.copy.lines.at(-1) }}</blockquote>
            <small v-else role="alert">{{ t('playedLetter.empty') }}</small>
          </div>
          <ReadingLetter :active="visible && !!passage" :passage="passage?.copy" :project="project || undefined"
            @line="seek" @locate="seek" />
        </div>
      </dialog>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, onDeactivated, ref, watch } from 'vue';
import { CornerUpLeft, Mail, X } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { playedPassage, visitText } from '@/services/decisionReading';
import type { GameTrial, TrialPath } from '@/services/gameTrial';

const ReadingLetter=defineAsyncComponent(()=>import('../dlg-editor/ReadingLetter.vue'));
const props=defineProps<{trial:GameTrial;path:TrialPath;index:number;project?:string|null;disabled:boolean}>();
const emit=defineEmits<{seek:[index:number]}>();
const {t}=useI18n();
const room=ref<HTMLDialogElement>();
const visible=ref(false);
const opened=ref(false);
const revisiting=ref(false);
const first=ref(0);
const through=ref<number|null>(null);
const starts=computed(()=>props.trial.visits.slice(0,(through.value ?? -1)+1)
  .map((_,i)=>visitText(props.trial,i).slice(0,46) || t('playedLetter.silent')));
const passage=computed(()=>through.value===null ? null : playedPassage(props.trial,props.path,first.value,through.value));

function open(resume:boolean) {
  if (props.disabled) return;
  if (!resume) {
    revisiting.value=false;
    through.value=props.index;
    if (first.value>props.index) first.value=0;
  }
  opened.value=true;
  visible.value=true;
  room.value?.showModal();
}

function seek(line:number) {
  const at=passage.value?.offsets[line];
  if (at===undefined || props.disabled) return;
  revisiting.value=true;
  if (room.value?.open) room.value.close();
  emit('seek',at);
}

// 重新演算后线路可以不同，不能拿旧信的段号去定位新路线。
watch(()=>props.project,()=>{opened.value=false;});
watch([()=>props.trial,()=>props.project],()=>{
  if (room.value?.open) room.value.close();
  through.value=null;
  first.value=0;
  revisiting.value=false;
});
onDeactivated(()=>{if (room.value?.open) room.value.close();});
</script>

<style scoped>
.post {display:flex;align-items:center;flex-wrap:wrap;gap:4px 12px;margin-block:6px 12px}
button {display:inline-flex;align-items:center;gap:7px;min-height:38px;padding:4px 8px;border:none;border-radius:6px;
  background:transparent;color:var(--spark-revision-mark);cursor:pointer;font:inherit}
button:disabled {opacity:.55;cursor:default}
button:enabled:hover {background:var(--spark-revision-wash)}
dialog {width:min(96vw,680px);max-height:91dvh;overflow:auto;padding:0;overscroll-behavior:contain;
  background:var(--spark-revision-paper);color:var(--spark-text);border:1px solid var(--spark-revision-rule);border-radius:14px;
  line-height:1.65;overflow-wrap:anywhere}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 26%,transparent)}
header {display:flex;position:sticky;top:0;z-index:2;justify-content:space-between;align-items:center;gap:10px;
  padding:8px 16px;background:var(--spark-revision-paper);border-bottom:1px solid var(--spark-revision-rule)}
.page {padding:clamp(12px,3vw,24px)}
.range {display:grid;gap:8px;grid-template-columns:minmax(0,1fr);background:radial-gradient(ellipse at 2% 0,var(--spark-revision-wash),transparent 76%);
  padding:12px 14px;margin-bottom:14px}
label {display:grid;gap:5px;min-width:0}
select {width:100%;min-width:0;text-overflow:ellipsis;padding:6px 8px;background:var(--spark-revision-paper);border-radius:6px;
  color:inherit;border:1px solid var(--spark-revision-rule);font:inherit}
small {color:var(--spark-text-muted);font-size:14px}
blockquote {margin:0;padding-inline-start:12px;border-inline-start:2px solid var(--spark-revision-mark);display:-webkit-box;
  -webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
</style>
