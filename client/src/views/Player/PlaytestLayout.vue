<template>
  <dialog ref="modal" :aria-label="t('imageTrial.format')" @close="emit('close')">
    <header>
      <strong>{{ t('imageTrial.format') }}</strong>
      <button type="button" @click="modal?.close()">{{ t('playtest.close') }}</button>
    </header>
    <p>{{ t('playtest.localSample',{format:t('imageTrial.'+local.format),scale:local.scale}) }}</p>
    <div class="controls" v-if="alternatives.length>1">
      <button v-for="item in alternatives" :key="item.key" type="button" :aria-pressed="item.key===comparison.key"
        @click="mode=item.key;side=1">{{ t('playtest.'+item.key) }}</button>
    </div>
    <div class="controls narrow">
      <button v-for="(item,index) in frames" :key="item.key" type="button" :aria-pressed="side===index"
        @click="side=index">{{ t('playtest.'+item.key) }}</button>
    </div>
    <div class="frames">
      <div v-for="(item,index) in frames" :key="item.key" :class="{inactive:index!==side}">
        <strong>{{ t('playtest.'+item.key) }} · {{ t('imageTrial.'+item.layout.format) }} {{ item.layout.scale }}%</strong>
        <TrialViewport :format="item.layout.format" :scale="item.layout.scale" :speaker="speaker" :text="text"
          :art="art" @broken="failed.add($event)" />
      </div>
    </div>
    <p>{{ t('playtest.layoutHint') }}</p>
  </dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { useI18n } from 'vue-i18n';
import { readingLayout, layoutAlternatives, type PlaytestLayout } from '@/services/playtestCard';
import type { FrameFocus } from '@/services/presentationService';
import { framePosition } from '@/utils/playerPresentation';
import TrialViewport from '@/components/dlg-editor/TrialViewport.vue';

const props=defineProps<{
  layout:PlaytestLayout; localScale:number; text:string; speaker:string; background:string; focus?:FrameFocus;
  actor:{url:string;position:string}|null;
}>();
const emit=defineEmits<{close:[]}>();
const {t}=useI18n();
const modal=ref<HTMLDialogElement>();
const local=readingLayout(props.localScale);
const side=ref(0);
const mode=ref('local');
const alternatives=computed(()=>layoutAlternatives(props.layout,local));
const comparison=computed(()=>alternatives.value.find(item=>item.key===mode.value) ?? alternatives.value[0]);
const frames=computed(()=>[{key:'readerSample',layout:props.layout},comparison.value]);
const failed=ref(new Set<string>());
const art=computed(()=>({
  background:failed.value.has(props.background)?'':props.background,
  position:framePosition(props.focus),focus:props.focus,
  sprite:props.actor && !failed.value.has(props.actor.url) ? props.actor.url : '',
  actorPosition:props.actor?.position ?? 'center',
  missing:failed.value.size ? t('playtest.layoutMissing') : '',
}));
onMounted(()=>modal.value?.showModal());
</script>

<style scoped>
dialog { box-sizing:border-box; width:min(96vw,1024px); max-height:92dvh; overflow:auto; margin:auto;
  padding:clamp(12px,2vw,24px); font:16px/1.65 var(--spark-font); color:var(--spark-text);
  background:var(--spark-revision-paper); border:1px solid var(--spark-revision-rule); border-radius:8px 20px 10px 16px; }
dialog::backdrop { background:color-mix(in srgb,var(--spark-stage-bg) 75%,transparent); }
.frames { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1em; }
.frames strong { display:block; margin-block:.6em; font-weight:500; }
.controls { display:flex; flex-wrap:wrap; gap:6px; }
.controls button { background:transparent; border-color:transparent; }
.controls [aria-pressed=true] { background:var(--action-paper); border-color:var(--action-edge); }
.narrow { display:none; }
@media(max-width:760px) {
  .frames { grid-template-columns:minmax(0,1fr); }
  .narrow { display:flex; border-top:1px dashed var(--spark-revision-rule); padding-top:.4em; margin-top:.4em; }
  .inactive { display:none; }
}
header { display:flex; align-items:center; justify-content:space-between; margin-bottom:.6em; }
button { cursor:pointer; font:inherit; color:var(--spark-revision-mark); padding:.45em .7em; background:var(--action-paper);
  border:1px solid var(--action-edge); border-radius:6px; }
p { font-size:.9em; color:var(--spark-text-muted); }
</style>
