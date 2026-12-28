<template>
  <iframe v-if="page" :srcdoc="page" :title="t('letter.name')" sandbox="allow-scripts allow-downloads" referrerpolicy="no-referrer"/>
  <p v-else role="status">{{ t(failed ? 'mailLink.gone':'excerpt.loading') }}</p>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { useI18n } from 'vue-i18n';
import { publicLetter } from '@/services/readingLinks';
import { checkedCopy } from '@/services/readingBatch';
import { letterKeys, printLetter } from '@/services/readingLetter';

const { t, locale } = useI18n();
const route = useRoute();
const page = ref('');
const failed = ref(false);
const id = computed(()=>String(route.params.linkId));
watch(id, async (key,_,cleanup) => {
  const controller = new AbortController();
  cleanup(()=>controller.abort());
  page.value = '';
  failed.value = false;
  try {
    const result = await publicLetter(key,controller.signal);
    if (controller.signal.aborted) return;
    const words = Object.fromEntries(letterKeys.map(k=>[k,t('letter.'+k)])) as Record<typeof letterKeys[number],string>;
    page.value = printLetter(checkedCopy(result.passage),result.version,{
      locale:locale.value, title:result.title, color:result.color, question:result.question, words,
    });
  } catch { if (!controller.signal.aborted) failed.value=true; }
},{immediate:true});
</script>
<style scoped>
iframe { position:fixed; inset:0; border:0; width:100%; height:100dvh; }
p { margin:auto; padding:12vh 22px; text-align:center; color:var(--spark-text); }
</style>
