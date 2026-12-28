<template>
  <details @toggle="toggle">
    <summary><slot>{{ t('imageUse.scripts') }}</slot></summary>
    <small>{{ t('imageUse.explicit') }}</small>
    <article v-for="(row,i) in rows" :key="i">
      <small>{{ t(row.kind === 'automatic' ? 'imageUse.automatic' : 'imageUse.visible') }} · {{ row.display_path }} · {{ t('gameExport.arcLine',{n:row.line}) }}</small>
      <b>{{ row.scene }}</b> {{ row.quote }}
    </article>
    <details v-if="skipped.size">
      <summary>{{ t('imageUse.skipped',{count:skipped.size}) }}</summary>
      <small v-for="path in skipped" :key="path">{{ path }}</small>
    </details>
    <p v-if="!cursor && !rows.length && !skipped.size">{{ t('imageUse.empty') }}</p>
    <small v-if="failed" role="alert">{{ t('imageUse.scriptError') }}</small>
    <button v-if="cursor" type="button" :disabled="busy" @click="load">
      {{ t(busy ? 'excerpt.loading' : failed ? 'common.retry' : 'novelSearch.more') }}
    </button>
  </details>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { findImageReferences, type ImageReferencePage } from '@/services/sceneReferences';
const props = defineProps<{ project:string; asset:string }>();
const { t } = useI18n();
const rows = shallowRef<ImageReferencePage['items']>([]);
const skipped = ref(new Set<string>());
const cursor = ref<string|null>('0:0');
const busy = ref(false);
const failed = ref(false);
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());
function toggle(event:Event) {
  if ((event.target as HTMLDetailsElement).open && cursor.value === '0:0') void load();
}
async function load() {
  if (!cursor.value || busy.value) return;
  const { signal } = controller;
  busy.value = true;
  failed.value = false;
  try {
    const page = await findImageReferences(props.project, props.asset, cursor.value, signal);
    if (signal.aborted) return;
    rows.value = rows.value.concat(page.items);
    for (const path of page.skipped) skipped.value.add(path);
    cursor.value = page.next_cursor;
  } catch {
    if (!signal.aborted) failed.value = true;
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
details { margin-block:.75em; line-height:1.65; overflow-wrap:anywhere; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); padding:.42em 0; }
small { display:block; color:var(--spark-text-muted); }
article { margin-top:.5em; padding:.45em .8em; background:linear-gradient(100deg,var(--spark-revision-wash),transparent); }
b { margin-inline-end:.55em; font-weight:500; }
</style>
