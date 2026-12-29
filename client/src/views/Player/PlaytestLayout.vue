<template>
  <dialog ref="modal" :aria-label="t('imageTrial.format')" @close="emit('close')">
    <header>
      <strong>{{ t('imageTrial.format') }}</strong>
      <button type="button" @click="modal?.close()">{{ t('playtest.close') }}</button>
    </header>
    <TrialViewport :format="layout.format" :scale="layout.scale" :speaker="speaker" :text="text"
      :art="art" @broken="failed.add($event)" />
    <p>{{ t('playtest.layoutHint') }}</p>
  </dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { useI18n } from 'vue-i18n';
import type { PlaytestLayout } from '@/services/playtestCard';
import type { FrameFocus } from '@/services/presentationService';
import { framePosition } from '@/utils/playerPresentation';
import TrialViewport from '@/components/dlg-editor/TrialViewport.vue';

const props=defineProps<{
  layout:PlaytestLayout; text:string; speaker:string; background:string; focus?:FrameFocus;
  actor:{url:string;position:string}|null;
}>();
const emit=defineEmits<{close:[]}>();
const {t}=useI18n();
const modal=ref<HTMLDialogElement>();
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
header { display:flex; align-items:center; justify-content:space-between; margin-bottom:.6em; }
button { cursor:pointer; font:inherit; color:var(--spark-revision-mark); padding:.45em .7em; background:var(--action-paper);
  border:1px solid var(--action-edge); border-radius:6px; }
p { font-size:.9em; color:var(--spark-text-muted); }
</style>
