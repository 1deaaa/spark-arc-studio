<template>
  <div class="chapter">
    <button v-if="!preview" :disabled="busy || !text.trim()" @click="submit()">
      <BookOpen :size="15" />{{ t('openingChapter.preview') }}
    </button>
    <div v-else>
      <small>{{ project }} / {{ preview.folder }}</small>
      <strong>{{ preview.chapters[0]?.title }}</strong>
      <template v-if="!preview.committed && !preview.duplicate">
        <p>{{ t('openingChapter.hint') }}</p>
        <button :disabled="busy" @click="submit(preview.approval)">{{ t('manuscript.import') }}</button>
        <button :disabled="busy" @click="preview = undefined">{{ t('manuscript.close') }}</button>
      </template>
    </div>
    <p role="status">{{ busy ? t('ideaShelf.busy') : message && t(message) }}</p>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { BookOpen } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { manuscriptRequest, type ManuscriptPreview } from '@/services/manuscript';

const props = defineProps<{ project: string; text: string }>();
const emit = defineEmits<{ committed: [project: string] }>();
const { t } = useI18n();
const preview = shallowRef<ManuscriptPreview>();
const busy = ref(false);
const message = ref('');
let active = true;
onBeforeUnmount(() => { active = false; });
watch(() => [props.text, props.project], () => {
  preview.value = undefined;
  message.value = '';
});

async function submit(approval?: string) {
  if (busy.value) return;
  const { project, text } = props;
  busy.value = true;
  message.value = '';
  try {
    const result = await manuscriptRequest(project, new File([text], 'opening.txt'),
      { encoding: 'utf-8', starts: [1] }, approval);
    if (!active || project !== props.project) return;
    if (result.committed) emit('committed', project);
    if (text !== props.text) {
      if (result.committed) message.value = 'openingChapter.older';
      return;
    }
    preview.value = result;
    if (result.committed) message.value = 'manuscript.done';
    else if (result.duplicate) message.value = 'manuscript.duplicate';
  } catch (error) {
    preview.value = undefined;
    message.value = error instanceof Error && error.message === '409'
      ? 'openingChapter.stale' : 'openingChapter.failed';
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.chapter { border-top: 1px solid var(--spark-revision-rule); padding-top: 12px; overflow-wrap: anywhere; }
button { display: inline-flex; align-items: center; gap: 6px; padding: 7px 10px; cursor: pointer;
  border-radius: var(--spark-radius-sm); background: var(--spark-revision-wash); color: inherit;
  border: 1px solid var(--spark-revision-rule); margin-inline-end: 8px; font: inherit; }
button:disabled { opacity: .5; cursor: default; }
button:enabled:hover, button:focus-visible { outline: 1px solid var(--spark-revision-mark); }
strong { display: block; font-size: 16px; }
p { margin: 6px 0; font-size: 13px; }
p:empty { margin: 0; }
</style>
