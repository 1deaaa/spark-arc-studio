<template>
  <ui-button size="small" secondary :disabled="!project" @click="start">{{ t('sampleCopy.open') }}</ui-button>
  <ui-modal v-model:show="visible" :mask-closable="!busy" :close-on-esc="!busy">
    <ui-card class="sample-sheet" role="dialog" aria-modal="true" :title="t('sampleCopy.open') + ' · ' + project">
      <p>{{ t(mode === 'novel' ? 'sampleCopy.novel' : 'sampleCopy.script') }}</p>
      <p v-if="preview">{{ preview.display_path }} · {{ preview.revision }} · CC0-1.0</p>
      <p v-if="notice" role="status">{{ t(`sampleCopy.${notice}`) }}</p>
      <WorkspaceCheck :key="project" :project="project" />
      <template #footer>
        <ui-space justify="end">
          <ui-button :disabled="busy" @click="visible = false">{{ t('manuscript.close') }}</ui-button>
          <ui-button v-if="!preview && !committed" :loading="busy" @click="start">{{ t('reviewDesk.refresh') }}</ui-button>
          <ui-button v-else-if="!notice" type="primary" :loading="busy" @click="submit">{{ t('sampleCopy.create') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import WorkspaceCheck from './WorkspaceCheck.vue';
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal, UiSpace } from '@/components/controls';
import { useFileStore } from '@/components/stores/fileStore';
import { useSceneStore } from '@/components/stores/sceneStore';
import { requestSample, sampleError, type SamplePreview } from '@/services/sample';

const props = defineProps<{ project: string; mode: string }>();
const { t } = useI18n();
const preview = ref<SamplePreview>();
const visible = ref(false);
const busy = ref(false);
const committed = ref(false);
const notice = ref('');
let generation = 0;

watch(() => [props.project, props.mode], () => {
  generation++;
  visible.value = busy.value = false;
  preview.value = undefined;
});

function start() {
  if (busy.value) return;
  visible.value = true;
  committed.value = false;
  preview.value = undefined;
  void run();
}

function submit() {
  if (!busy.value && preview.value && !notice.value) void run(preview.value.approval);
}

async function run(approval?: string) {
  const id = ++generation;
  const { project, mode } = props;
  busy.value = true;
  notice.value = '';
  try {
    const result = await requestSample(project, mode, approval);
    if (generation !== id) return;
    preview.value = result;
    if (!approval) {
      notice.value = result.duplicate ? 'duplicate' : result.writable ? '' : 'access';
      return;
    }
    committed.value = true;
    const files = useFileStore();
    const scene = useSceneStore();
    await files.loadFileTree(project, mode);
    if (generation !== id) return;
    // 已有稿件保持当前编辑位置，避免自动切换触发草稿保存。
    if (scene.currentFilePath) {
      notice.value = 'done';
      return;
    }
    await files.setCurrentFile(project, result.display_path);
    if (generation !== id) return;
    if (scene.currentFilePath === result.display_path) visible.value = false;
    else notice.value = 'refresh';
  } catch (cause) {
    if (generation !== id) return;
    preview.value = undefined;
    notice.value = committed.value ? 'refresh' : sampleError(cause);
  } finally {
    if (generation === id) busy.value = false;
  }
}
</script>

<style scoped>
.sample-sheet { width: min(94vw, 520px); max-height: 90dvh; overflow: auto; overflow-wrap: anywhere; }
</style>
