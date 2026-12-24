<template>
  <div>
    <ui-button size="small" :loading="busy" @click="load('0:0')">{{ t('sceneRename.scan') }}</ui-button>
    <p v-if="error" role="alert">{{ t('sceneRename.failed') }}</p>
    <template v-if="page">
      <p role="status">{{ t('sceneRename.scope', { count: page.scanned }) }}</p>
      <ul>
        <li v-for="item in page.items" :key="item.path + ':' + item.line">
          <strong :title="item.path">{{ item.display_path }} · {{ item.line }}</strong>
          <span v-if="item.kind === 'jump'"> · {{ item.source_scene }} → {{ scene }}</span>
          <span v-else> · # {{ scene }}</span>
          <div v-if="item.local_titles !== 1">{{ t('sceneRename.matches', { count: item.local_titles }) }}</div>
        </li>
      </ul>
      <p v-if="page.skipped.length">{{ t('sceneRename.skipped') }} · {{ page.skipped.join(' · ') }}</p>
      <ui-button v-if="page.next_cursor" size="small" :disabled="busy" @click="load(page.next_cursor)">
        {{ t('sceneRename.next') }}
      </ui-button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { UiButton } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { sceneReferences, type ReferencePage } from '@/services/sceneReferences';

const props = defineProps<{ project: string; scene: string }>();
const { t } = useI18n();
const page = ref<ReferencePage>();
const busy = ref(false);
const error = ref(false);
let generation = 0;
watch(() => [props.project, props.scene], () => {
  generation++;
  page.value = undefined;
  busy.value = error.value = false;
});

async function load(cursor: string) {
  if (busy.value) return;
  const id = ++generation;
  busy.value = true;
  error.value = false;
  if (cursor === '0:0') page.value = undefined;
  try {
    const result = await sceneReferences(props.project, props.scene, cursor);
    if (generation === id) page.value = result;
  } catch {
    if (generation === id) error.value = true;
  } finally {
    if (generation === id) busy.value = false;
  }
}
</script>

<style scoped>
ul { max-height: 24dvh; overflow: auto; padding-inline-start: 20px; }
li { margin: 8px 0; }
</style>
