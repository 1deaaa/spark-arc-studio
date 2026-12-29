<template>
  <section class="shots">
    <header>
      <b>{{ t('reviewDesk.shotCount',{count:rows.length}) }}</b>
      <button v-if="conditional" type="button" :aria-pressed="onlyBranches" @click="onlyBranches=!onlyBranches">
        {{ t('reviewDesk.onlyBranches',{count:conditional}) }}
      </button>
    </header>
    <ol>
      <li v-for="shot in rows.slice(0,limit)" :key="shot.line">
        <small>{{ t('reviewDesk.sceneLine',{scene:shot.scene,line:shot.line}) }}
          <span v-if="shot.choices.length"> · {{ shot.choices.join(' › ') }}</span>
        </small>
        <p><b v-if="shot.speaker">{{ shot.speaker }}</b> {{ shot.quote }}</p>
        <em v-if="shot.conditional">{{ t('imageUse.sometimes') }}</em>
        <small v-for="source in shot.sources.filter(line=>line!==shot.line)" :key="source">
          {{ t('imageUse.origins',{lines:source}) }}
          <span v-if="images.sources[source]?.length"> · {{ images.sources[source].join(' › ') }}</span>
        </small>
      </li>
    </ol>
    <button v-if="rows.length>limit" type="button" @click="limit+=12">{{ t('novelSearch.more') }}</button>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import type { ImageComparison } from '@/services/changes';

const props=defineProps<{images:ImageComparison}>();
const { t }=useI18n();
const onlyBranches=ref(false);
const limit=ref(12);
const branches=computed(()=>props.images.shots.filter(shot=>shot.conditional));
const conditional=computed(()=>branches.value.length);
const rows=computed(()=>onlyBranches.value ? branches.value : props.images.shots);
watch(()=>props.images,()=>{ onlyBranches.value=false; limit.value=12; });
</script>

<style scoped>
.shots { margin-block:1em; overflow-wrap:anywhere; }
header { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:.4rem; }
ol { list-style:none; margin:.5em 0; padding:0; }
li { padding:.65em .8em; border-inline-start:1px solid var(--spark-revision-rule); background:linear-gradient(105deg,var(--spark-revision-wash),transparent 75%); }
li+li { margin-top:.4em; }
p { margin:.2em 0; line-height:1.7; white-space:pre-wrap; }
small { display:block; color:var(--spark-text-muted); }
button,em { color:var(--spark-revision-mark); font-style:normal; font-size:.9em; }
button { cursor:pointer; padding:.4rem; }
button[aria-pressed=true] { text-decoration:underline; text-underline-offset:.3em; }
</style>
