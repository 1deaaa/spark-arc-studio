<template>
  <details @toggle="toggle">
    <summary>{{ t('clueMail.title') }} · {{ selected.length }} / 6</summary>
    <small>{{ t('clueMail.hint') }}</small>
    <p v-if="loading">{{ t('excerpt.loading') }}</p>
    <p v-else-if="error" role="alert">{{ t('clueMail.stale') }}</p>
    <p v-else-if="!evidence.length">{{ t('clueMail.empty') }}</p>
    <label v-for="(hit,i) in evidence" :key="i">
      <input type="checkbox" :checked="selected.includes(hit)" @change="pick(hit, $event)"
        :disabled="loading || (!selected.includes(hit) && (selected.length >= 6 || !passageReference(hit)))"/>
      <span><small>{{ hit.display_path }} · {{ hit.line }}</small>{{ hit.matched }}</span>
    </label>
    <button v-if="selected.length" @click="selected=[]">{{ t('clueMail.clear') }}</button>
  </details>
</template>
<script setup lang="ts">
import { computed, onBeforeUnmount, shallowRef, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { useFileStore } from '../stores/fileStore';
import { readNotes, passageReference, resolveNovelHit, type NovelHit, type NovelNote } from '@/services/novelSearch';
import { novelContinuity } from '@/utils/novelContinuity';

const props = defineProps<{ project:string; chapter:string }>();
const emit = defineEmits<{ change:[lines:string[]] }>();
const { t } = useI18n();
const files = useFileStore();
const { flatOptions } = useStoryFileOptions(() => '');
const notes = shallowRef<NovelNote[]>([]);
const selected = shallowRef<NovelHit[]>([]);
const error = ref(false);
const loading = ref(false);
const evidence = computed(() => novelContinuity(notes.value.filter(n => n.kind !== 'comment'),
  flatOptions.value.map(option => option.value),props.chapter,files.pathsByUnit).evidence);
let controller: AbortController | undefined;
let revision = 0;
watch(evidence, () => { selected.value = []; revision++; });
watch(selected, hits => emit('change', hits.map(hit => hit.matched)), {flush:'sync'});
async function toggle(e:Event) {
  if (!(e.target as HTMLDetailsElement).open || controller) return;
  controller = new AbortController();
  loading.value = true;
  try {
    notes.value = await readNotes(props.project,controller.signal);
  } catch { error.value = true; controller = undefined; }
  finally { loading.value = false; }
}
async function pick(hit:NovelHit, event:Event) {
  const box = event.target as HTMLInputElement;
  if (!box.checked) {
    selected.value = selected.value.filter(item => item !== hit);
    return;
  }
  box.checked = false;
  const ticket = revision;
  loading.value = true;
  error.value = false;
  try {
    if (!passageReference(hit) || !await resolveNovelHit(props.project,hit)) throw new Error('stale');
    if (ticket === revision) selected.value = evidence.value.filter(h => selected.value.includes(h) || h === hit);
  } catch { error.value = true; }
  finally { loading.value = false; }
}
onBeforeUnmount(() => { controller?.abort(); revision++; });
</script>
<style scoped>
summary,button { color:var(--spark-revision-mark); cursor:pointer; }
label { display:flex; align-items:baseline; gap:8px; margin-block:8px; }
small { color:var(--spark-text-muted); display:block; }
button { background:transparent; border:none; font:inherit; }
</style>
