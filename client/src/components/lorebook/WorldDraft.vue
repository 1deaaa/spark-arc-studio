<template>
  <button class="trial" type="button" :disabled="!base || !section.body.trim()" @click="open">
    <PenLine :size="15"/>{{ t('worldTrial.open') }}
  </button>
  <SettingTrial ref="trial" :project="project" :base="base"/>
</template>

<script setup lang="ts">
import {ref} from 'vue';
import {useI18n} from 'vue-i18n';
import {PenLine} from '@lucide/vue';
import type {WorldviewSection} from '@/utils/worldviewMarkdown';
import SettingTrial from '../dlg-editor/SettingTrial.vue';

const props=defineProps<{project:string;section:WorldviewSection;source:string;base:string}>();
const {t}=useI18n();
const trial=ref<InstanceType<typeof SettingTrial>>();
function open(){
  const {section,source}=props;
  const start=source.indexOf(section.body,section.bodyStartOffset);
  if (start<0 || start+section.body.length>section.endOffset) return;
  trial.value?.open(section.title,section.body,{offset:Array.from(source.slice(0,start)).length});
}
</script>

<style scoped>
.trial {flex:none;display:inline-flex;align-items:center;gap:5px;background:transparent;border:0;border-radius:6px;font:inherit;font-size:14px;padding:8px;cursor:pointer;color:var(--spark-revision-mark)}
.trial:disabled {opacity:.55;cursor:default}
.trial:enabled:hover {background:var(--spark-revision-wash)}
</style>
