<template>
  <n-button secondary size="small" :disabled="!project" @click="visible = true">{{ t('manuscript.open') }}</n-button>
  <n-modal v-model:show="visible" :mask-closable="!busy" :close-on-esc="!busy">
    <n-card class="sheet" role="dialog" aria-modal="true" :title="t('manuscript.open') + ' · ' + project">
      <fieldset :disabled="busy">
        <input type="file" accept=".txt,.md" :aria-label="t('manuscript.open')" @change="selectFile">
        <label>{{ t('manuscript.encoding') }}
          <select v-model="encoding" @change="starts = order = ''; invalidate()">
            <option value="auto">{{ t('manuscript.auto') }}</option>
            <option v-for="item in encodings" :key="item">{{ item }}</option>
          </select>
        </label>
        <label>{{ t('manuscript.starts') }}
          <input v-model="starts" :placeholder="t('manuscript.auto')" @input="order = ''; invalidate()">
        </label>
        <label>{{ t('manuscript.order') }}
          <input v-model="order" :placeholder="t('manuscript.auto')" @input="invalidate">
        </label>
      </fieldset>
      <p v-if="message" role="status">{{ message }}</p>
      <template v-if="preview">
        <p>{{ preview.encoding }} · {{ preview.folder }} · {{ t('manuscript.count', { count: preview.chapters.length }) }}</p>
        <div class="chapters">
          <details v-for="chapter in preview.chapters" :key="chapter.start">
            <summary>{{ chapter.start }}–{{ chapter.end }} · {{ chapter.title }}</summary>
            <pre>{{ chapter.preview }}</pre>
          </details>
        </div>
      </template>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="busy" @click="visible = false">{{ t('manuscript.close') }}</n-button>
          <n-button :disabled="!file || busy" @click="run(false)">{{ t('manuscript.preview') }}</n-button>
          <n-button type="primary" :disabled="busy || !preview?.approval || preview.duplicate || preview.committed"
            @click="run(true)">{{ t('manuscript.import') }}</n-button>
        </n-space>
      </template>
    </n-card>
  </n-modal>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NCard, NModal, NSpace } from 'naive-ui';
import { manuscriptRequest, type ManuscriptPreview } from '@/services/manuscript';
import { useFileStore } from '@/components/stores/fileStore';

const props = defineProps<{ project: string }>();
const { t } = useI18n();
const encodings = ['utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be', 'gb18030', 'big5'];
const visible = ref(false);
const busy = ref(false);
const file = ref<File>();
const preview = ref<ManuscriptPreview>();
const encoding = ref('auto');
const starts = ref('');
const order = ref('');
const message = ref('');

function invalidate() {
  preview.value = undefined;
  message.value = '';
}
function reset() {
  file.value = undefined;
  starts.value = order.value = '';
  encoding.value = 'auto';
  invalidate();
}
watch(() => props.project, () => { visible.value = false; reset(); });
watch(visible, open => { if (!open) reset(); });

function selectFile(event: Event) {
  reset();
  file.value = (event.target as HTMLInputElement).files?.[0];
}
function numbers(value: string) {
  return value.trim() ? value.split(/[,，]/).map(Number) : undefined;
}
async function run(commit: boolean) {
  const project = props.project;
  const source = file.value;
  const approval = commit ? preview.value?.approval : undefined;
  if (!source || busy.value || (commit && !approval)) return;
  busy.value = true;
  invalidate();
  try {
    const result = await manuscriptRequest(project, source,
      { encoding: encoding.value, starts: numbers(starts.value), order: numbers(order.value) }, approval);
    if (project !== props.project || source !== file.value) return;
    preview.value = result;
    const rows = result.chapters.map(c => c.start);
    order.value = rows.join(',');
    starts.value = rows.sort((a, b) => a - b).join(',');
    if (result.committed) {
      message.value = t('manuscript.done');
      await useFileStore().loadFileTree(project, 'novel');
    } else if (result.duplicate) message.value = t('manuscript.duplicate');
  } catch {
    if (project === props.project && source === file.value) {
      message.value = preview.value?.committed ? t('manuscript.refresh') : t('manuscript.failed');
    }
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.sheet { width: min(94vw, 680px); max-height: 92dvh; overflow: auto; }
fieldset { display: grid; gap: 12px; padding: 0; border: 0; min-width: 0; }
label { display: grid; gap: 4px; }
input, select { color: inherit; background: transparent; border: 1px solid #8888; padding: 8px; border-radius: 6px; min-width: 0; }
select { color-scheme: light dark; }
.chapters { max-height: 30dvh; overflow: auto; }
summary { cursor: pointer; padding-block: 6px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; }
</style>
