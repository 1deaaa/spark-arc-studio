<template>
  <details class="pocket">
    <summary>{{ t('portableWriting.more') }}</summary>
    <p>{{ t('portableWriting.explain') }}</p>
    <div>
      <button :disabled="!ready" @click="take(false)"><BookOpen :size="15"/>{{ t('portableWriting.take') }}</button>
      <button @click="take(true)"><FilePlus2 :size="15"/>{{ t('portableWriting.blank') }}</button>
    </div>
    <small v-if="failed" role="alert">{{ t('ideaStage.badFile') }}</small>
  </details>
</template>
<script setup lang="ts">
import {ref} from 'vue';
import {useI18n} from 'vue-i18n';
import {BookOpen,FilePlus2} from '@lucide/vue';
import {ideaFormat,ideaMaxBytes,parseIdeaFile} from '@/services/ideaFile';
import type {IdeaContent} from '@/services/ideaDrafts';
import {returnFormat} from '@/services/pocketReturn';
import {offlineDocument} from '@/services/offlineDocument';
import {downloadBlob} from '@/utils/downloadBlob';
import template from '@/services/pocketWriting.html?raw';

const props = defineProps<{ content:IdeaContent; ready:boolean }>();
const {t,locale} = useI18n();
const failed = ref(false);
function take(blank:boolean) {
  failed.value = false;
  try {
    const file = blank ? {
      format:ideaFormat,scene:t('excerpt.scene'),seed:'',novel:'',dialogue:null,speaker:'',intent:'',fork:false,
      branches:[{label:'',outcome:''},{label:'',outcome:''}],
    } : {format:ideaFormat,...parseIdeaFile({format:ideaFormat,...props.content}).content};
    if (new Blob([JSON.stringify(file,null,2)]).size > ideaMaxBytes) throw new Error('size');
    const words = {
      name:t('portableWriting.more'), seedLabel:t('ideaStage.seed'),novelLabel:t('ideaStage.opening'),
      compare:t('returnDraft.save'),original:t('returnDraft.private'),privacy:t('portableWriting.privacy'),save:t('ideaStage.exportFile'),only:t('portableWriting.only'),
      empty:t('portableWriting.empty'),done:t('portableWriting.done'),large:t('ideaStage.badFile'),
      suggest:t('portableWriting.suggest'),write:t('portableWriting.write'),
    };
    const color=getComputedStyle(document.body).getPropertyValue('--seed-primary').trim();
    const body=offlineDocument(template,{file,returnFormat:blank?null:returnFormat,locale:locale.value,color,words,max:ideaMaxBytes});
    downloadBlob(new Blob([body],{type:'text/html;charset=utf-8'}),blank?'SparkArc.blank.html':'SparkArc.private.html');
  } catch { failed.value = true; }
}
</script>
<style scoped>
.pocket { font-size:14px; color:var(--spark-revision-mark); }
summary { cursor:pointer; padding-block:5px; }
p { margin:4px 0 10px; }
div,button { display:flex; align-items:center; flex-wrap:wrap; gap:6px; }
button { padding:7px 10px; cursor:pointer; font:inherit; color:inherit; background:var(--action-paper);
  border:1px solid var(--spark-revision-rule); border-radius:6px; }
button:disabled { opacity:.5; cursor:default; }
</style>
