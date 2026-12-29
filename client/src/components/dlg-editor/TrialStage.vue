<template>
  <div class="trial-stage">
    <div class="controls formats" role="group" :aria-label="t('imageTrial.format')">
      <button v-for="choice in formats" :key="choice" type="button" :aria-pressed="format===choice"
        @click="format=choice">
        <component :is="icons[choice]" :size="15" aria-hidden="true" />
        {{ t('imageTrial.'+choice) }}
      </button>
    </div>
    <div class="options" v-if="format!=='read' || captions">
      <label v-if="format!=='read'">{{ t('playerReading.size') }}
        <select v-model.number="scale">
          <option v-for="size in sizes" :key="size" :value="size">{{ size }}%</option>
        </select>
      </label>
      <label v-if="captions">
        <input type="checkbox" v-model="subtitles" />{{ t('recording.translation') }}
      </label>
    </div>
    <ExcerptStage :scenes="scenes" :payload="payload"
      :captions="subtitles ? captions : undefined" :still="{route,index,format,scale,replacement}"/>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpen, Monitor, Smartphone } from '@lucide/vue';
import { sizes } from '@/composables/useReadingOptions';
import type { ArcScene } from '@/services/arcParser';
import type { PresentationPayload } from '@/services/presentationService';
import type { Captions } from '@/services/recordingSheet';
import ExcerptStage from './ExcerptStage.vue';

defineProps<{
  scenes:ArcScene[]; payload?:PresentationPayload; captions?:Captions;
  route:number; index:number; replacement?:{ quote:string; text:string };
}>();
const { t } = useI18n();
const formats = ['read','wide','portrait'] as const;
const scale = ref(100);
const subtitles = ref(true);
const icons = {read:BookOpen,wide:Monitor,portrait:Smartphone};
const format = ref<typeof formats[number]>('read');
</script>

<style scoped>
.controls {display:flex;align-items:center;gap:5px;flex-wrap:wrap;margin-block:6px}
button {background:transparent;color:inherit;border:0;font:inherit;display:inline-flex;gap:4px;align-items:center;
  border-radius:6px;min-height:34px;cursor:pointer;overflow-wrap:anywhere}
button[aria-pressed=true],button:enabled:hover {background:linear-gradient(105deg,var(--spark-revision-wash),transparent);color:var(--spark-revision-mark)}
.formats { justify-content:center; font-size:14px; }
.formats button { flex:1 1 auto; justify-content:center; padding-inline:4px; }
.options {display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:.5em 1em;margin-block:.6em;font-size:14px}
.options label {display:flex;align-items:center;gap:.45em;cursor:pointer}
.options select {background:var(--spark-revision-paper);color:inherit;border:1px solid var(--spark-revision-rule);
  font:inherit;border-radius:6px;padding:4px 8px;min-height:32px}
.options input {accent-color:var(--spark-revision-mark);width:17px;height:17px}
.trial-stage :deep(.stage) {min-height:0;padding-block:6px}
.trial-stage :deep(.art) {height:clamp(112px,18dvh,190px);margin-block:4px}
.trial-stage :deep(.dialogue) {padding-block:6px}
</style>
